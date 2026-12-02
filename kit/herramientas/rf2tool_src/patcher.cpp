#include "patcher.h"

#include <algorithm>
#include <map>

#include "arm9_image.h"
#include "blz.h"

namespace rf2 {

namespace {

constexpr u32 kSecureAreaEnd = 0x02004000;  // los primeros 16 KiB del ARM9 llevan CRC propio
constexpr u32 kProfilerPrologue = 0xE92D4001;  // push {r0, lr}: primera instrucción de las funciones del juego

u32 requireSymbol(const Elf32& elf, const char* name) {
    u32 v = 0;
    if (!elf.symbol(name, v))
        fail(std::string("el módulo no define el símbolo ") + name + " (¿se enlazó con rf2_module.ld?)");
    return v;
}

std::string symbolAt(const Elf32& elf, u32 addr) {
    for (const auto& s : elf.symbols())
        if ((s.info & 0xF) == 2 /*STT_FUNC*/ && (s.value & ~1u) == addr) return s.name;
    return {};
}

}  // namespace

u32 encodeArmBranch(u32 src, u32 dest) {
    if ((src | dest) & 3) fail("salto ARM a/desde dirección no alineada: " + hex(src) + " -> " + hex(dest));
    const s32 delta = static_cast<s32>(dest - (src + 8));
    if (delta < -(1 << 25) || delta >= (1 << 25)) fail("salto fuera de rango: " + hex(src) + " -> " + hex(dest));
    return 0xEA000000u | ((static_cast<u32>(delta) >> 2) & 0x00FFFFFFu);
}

std::vector<HookRecord> readHooks(const Elf32& elf) {
    std::vector<HookRecord> out;
    const ElfSection* sec = elf.section(".rf2.hooks");
    if (!sec) return out;
    if (sec->data.size() % 16) fail(".rf2.hooks con tamaño no múltiplo de 16");
    for (std::size_t o = 0; o < sec->data.size(); o += 16) {
        HookRecord h;
        h.target = rd32(sec->data, o);
        h.replacement = rd32(sec->data, o + 4);
        h.overlay = rd32(sec->data, o + 8);
        h.flags = rd32(sec->data, o + 12);
        if (h.replacement & 1) fail("el reemplazo de " + hex(h.target) + " es Thumb; compila el módulo en modo ARM");
        h.replacementName = symbolAt(elf, h.replacement);
        out.push_back(h);
    }
    // Un mismo destino no puede engancharse dos veces.
    std::map<std::pair<u32, u32>, int> seen;
    for (const auto& h : out)
        if (++seen[{h.overlay, h.target}] > 1) fail("función enganchada dos veces: " + hex(h.target));
    return out;
}

struct ModuleImage {
    u32 loadStart = 0, loadEnd = 0, bssEnd = 0;
    u32 arenaHiLit = 0;  // dirección del literal de ArenaHi en el ARM9
    u32 arenaTop = 0;    // ArenaHi original contra el que se enlazó el módulo
    Bytes payload;  // [loadStart, loadEnd)
};

// Extrae del ELF la imagen que se copiará a RAM y valida su disposición.
static ModuleImage readModuleImage(const Elf32& elf) {
    if (elf.machine() != 40) fail("el módulo no es ARM (e_machine != 40)");
    ModuleImage m;
    m.loadStart = requireSymbol(elf, "__rf2_load_start");
    m.loadEnd = requireSymbol(elf, "__rf2_load_end");
    const u32 bssStart = requireSymbol(elf, "__rf2_bss_start");
    m.bssEnd = requireSymbol(elf, "__rf2_bss_end");
    m.arenaHiLit = requireSymbol(elf, "__rf2_arenahi_literal");
    m.arenaTop = requireSymbol(elf, "__rf2_arena_top");
    if (!(m.loadStart <= m.loadEnd && m.loadEnd <= bssStart && bssStart <= m.bssEnd))
        fail("símbolos de carga del módulo incoherentes");
    if ((m.loadStart | m.loadEnd | bssStart | m.bssEnd) & 3) fail("límites del módulo no alineados a 4");
    if (m.loadStart & 31) fail("el inicio del módulo no está alineado a 32 bytes");
    if (m.bssEnd > m.arenaTop) fail("el módulo sobrepasa el final de la arena (" + hex(m.arenaTop) + ")");

    // Los constructores estáticos no se ejecutarían: se prohíben.
    for (const char* n : {".init_array", ".ctors", ".preinit_array"}) {
        const ElfSection* s = elf.section(n);
        if (s && s->size) fail(std::string("el módulo tiene ") + n + ": no se admiten objetos globales con constructor");
    }

    m.payload.assign(m.loadEnd - m.loadStart, 0);
    for (const auto& s : elf.sections()) {
        if (!s.alloc() || s.size == 0 || s.name == ".rf2.hooks") continue;  // los ganchos no se copian
        const u32 a = s.addr, e = s.addr + s.size;
        if (s.nobits()) {
            if (a < bssStart || e > m.bssEnd) fail("sección NOBITS fuera del bss del módulo: " + s.name);
            continue;
        }
        if (a < m.loadStart || e > m.loadEnd) fail("sección fuera del rango de carga del módulo: " + s.name);
        std::copy(s.data.begin(), s.data.end(), m.payload.begin() + (a - m.loadStart));
    }
    return m;
}

ModuleLayout checkModuleLayout(const Elf32& elf) {
    const ModuleImage m = readModuleImage(elf);
    return {m.loadStart, m.loadEnd, m.bssEnd, m.arenaTop};
}

PatchReport applyModule(NdsRom& rom, const Elf32& elf, const std::function<bool(const HookRecord&)>& filter) {
    PatchReport rep;
    const ModuleImage mod = readModuleImage(elf);
    const u32 loadStart = mod.loadStart, loadEnd = mod.loadEnd, bssEnd = mod.bssEnd;
    const Bytes& payload = mod.payload;
    // El hueco entre el final de los datos y el bss se rellena con ceros como parte del bss.
    const u32 bssSize = bssEnd - loadEnd;

    Arm9Image arm9(rom.arm9, rom.arm9Ram(), rom.arm9Footer);
    rep.codeBase = loadStart;
    rep.payloadSize = static_cast<u32>(payload.size());
    rep.bssSize = bssSize;
    // 1) El módulo ocupa el final de la arena principal: [loadStart, bssEnd) <= ArenaHi.
    rep.oldArenaHi = arm9.read32(mod.arenaHiLit);
    if (rep.oldArenaHi != mod.arenaTop)
        fail("el módulo está enlazado para ArenaHi = " + hex(mod.arenaTop) + " pero la ROM tiene " +
             hex(rep.oldArenaHi) + " (¿ROM ya parcheada o versión distinta?)");
    rep.newArenaHi = loadStart;

    // 2) Bloque autoload + nuevo ArenaHi (el heap principal termina donde empieza el módulo).
    arm9.addAutoload(loadStart, payload, bssSize);
    arm9.write32(mod.arenaHiLit, rep.newArenaHi);

    // 3) Ganchos.
    rep.hooks = readHooks(elf);
    if (filter) rep.hooks.erase(std::remove_if(rep.hooks.begin(), rep.hooks.end(),
                                               [&](const HookRecord& h) { return !filter(h); }),
                                rep.hooks.end());
    std::map<u32, Bytes> overlayFiles;  // id de overlay -> binario modificado
    auto ovs = rom.overlays9();
    for (auto& h : rep.hooks) {
        if (h.replacement < loadStart || h.replacement >= loadEnd)
            fail("el reemplazo de " + hex(h.target) + " no está dentro del módulo");
        const u32 insn = encodeArmBranch(h.target, h.replacement);
        if (h.overlay == kHookArm9) {
            if (h.target >= rom.arm9Ram() && h.target < kSecureAreaEnd)
                fail("no se puede enganchar " + hex(h.target) + ": está en el área segura del ARM9 (< 0x02004000)");
            h.originalWord = arm9.read32(h.target);
            arm9.write32(h.target, insn);
        } else {
            auto it = std::find_if(ovs.begin(), ovs.end(), [&](const OverlayEntry& e) { return e.id == h.overlay; });
            if (it == ovs.end()) fail("overlay inexistente: " + std::to_string(h.overlay));
            if (!overlayFiles.count(it->id)) {
                Bytes data = rom.files.at(it->fileId);
                if (it->compressed()) {
                    data = blzDecompress(data);
                    it->flags &= ~(0xFFFFFFu | (1u << 24));  // se guarda sin comprimir
                }
                overlayFiles[it->id] = std::move(data);
            }
            Bytes& data = overlayFiles[it->id];
            if (h.target < it->ramAddr || h.target + 4 > it->ramAddr + data.size())
                fail("gancho " + hex(h.target) + " fuera del overlay " + std::to_string(it->id));
            const u32 off = h.target - it->ramAddr;
            h.originalWord = rd32(data, off);
            wr32(data, off, insn);
        }
        if (h.originalWord != kProfilerPrologue)
            rep.warnings.push_back("la instrucción original en " + hex(h.target) + " (" + hex(h.originalWord) +
                                   ") no es el prólogo habitual de función; comprueba la dirección");
    }
    for (const auto& kv : overlayFiles) {
        const u32 id = kv.first;
        auto it = std::find_if(ovs.begin(), ovs.end(), [id](const OverlayEntry& e) { return e.id == id; });
        rom.files.at(it->fileId) = kv.second;
    }
    rom.setOverlays9(ovs);
    rom.arm9 = arm9.data();
    return rep;
}


std::vector<std::string> verifyPatchedRom(const NdsRom& original, const NdsRom& patched, const Elf32& elf) {
    std::vector<std::string> problems;
    const auto problem = [&](const std::string& p) { problems.push_back(p); };
    const ModuleImage mod = readModuleImage(elf);
    const auto hooks = readHooks(elf);

    const Arm9Image a(original.arm9, original.arm9Ram(), original.arm9Footer);
    const Arm9Image b(patched.arm9, patched.arm9Ram(), patched.arm9Footer);

    // Palabras que deben cambiar: parámetros de módulo, ArenaHi y la primera
    // instrucción de cada función enganchada del ARM9 (estático o bloques autoload).
    std::map<u32, u32> expected;  // dirección -> palabra esperada
    expected[a.ramBase() + a.paramsOffset()] = b.autoloadListStart();
    expected[a.ramBase() + a.paramsOffset() + 4] = b.autoloadListEnd();
    expected[mod.arenaHiLit] = mod.loadStart;
    for (const auto& h : hooks)
        if (h.overlay == kHookArm9) expected[h.target] = encodeArmBranch(h.target, h.replacement);
    std::size_t checked = 0;
    // Compara palabra a palabra un rango de RAM respaldado por datos en ambos binarios.
    const auto compareRange = [&](u32 addr, u32 size, u32 offA, u32 offB) {
        for (u32 i = 0; i + 4 <= size; i += 4) {
            const u32 wa = rd32(a.data(), offA + i), wb = rd32(b.data(), offB + i);
            const auto it = expected.find(addr + i);
            if (it != expected.end()) {
                ++checked;
                if (wb != it->second) problem("valor inesperado en " + hex(addr + i) + ": " + hex(wb));
            } else if (wa != wb) {
                problem("cambio no esperado en " + hex(addr + i));
            }
        }
    };

    // 1) Región estática.
    if (b.autoloadStart() != a.autoloadStart()) problem("cambió el inicio de los datos autoload");
    compareRange(a.ramBase(), a.autoloadStart() - a.ramBase(), 0, 0);

    // 2) Bloques autoload: los originales (salvo ganchos) y uno nuevo con el módulo.
    if (b.autoloads().size() != a.autoloads().size() + 1) {
        problem("se esperaba exactamente un bloque autoload nuevo");
    } else {
        for (std::size_t i = 0; i < a.autoloads().size(); ++i) {
            const auto& x = a.autoloads()[i];
            const auto& y = b.autoloads()[i];
            if (x.dest != y.dest || x.size != y.size || x.bssSize != y.bssSize)
                problem("la cabecera del bloque autoload " + std::to_string(i) + " ha cambiado");
            else
                compareRange(x.dest, x.size, x.fileOffset, y.fileOffset);
        }
        const auto& n = b.autoloads().back();
        if (n.dest != mod.loadStart || n.bssSize != mod.bssEnd - mod.loadEnd ||
            slice(b.data(), n.fileOffset, n.size) != mod.payload)
            problem("el bloque autoload nuevo no coincide con el módulo");
    }
    if (checked != expected.size())
        problem("hay ganchos o parámetros fuera de las zonas con datos del ARM9 (" + std::to_string(checked) + " de " +
                std::to_string(expected.size()) + " comprobados)");

    // 3) Resto de la ROM.
    if (original.arm7 != patched.arm7) problem("el ARM7 ha cambiado");
    if (original.fnt != patched.fnt) problem("la FNT ha cambiado");
    if (original.files.size() != patched.files.size()) problem("cambió el número de ficheros");
    std::map<u32, u32> fileToOverlay;
    for (const auto& e : original.overlays9()) fileToOverlay[e.fileId] = e.id;
    for (std::size_t i = 0; i < original.files.size() && i < patched.files.size(); ++i) {
        if (original.files[i] == patched.files[i]) continue;
        const auto ov = fileToOverlay.find(static_cast<u32>(i));
        const bool hooked = ov != fileToOverlay.end() &&
                            std::any_of(hooks.begin(), hooks.end(), [&](const HookRecord& h) { return h.overlay == ov->second; });
        if (!hooked) problem("el fichero " + std::to_string(i) + " ha cambiado");
    }
    return problems;
}

}  // namespace rf2
