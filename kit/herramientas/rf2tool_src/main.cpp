// rf2tool: herramienta de línea de órdenes para desempaquetar, reconstruir y
// parchear la ROM de Rune Factory 2 (y en general ROMs NTR de Nintendo DS).
#include <cctype>
#include <cstdio>
#include <functional>
#include <map>
#include <set>
#include <sstream>

#ifdef _WIN32
#include <windows.h>
#endif

#include "arm9_image.h"
#include "elf32.h"
#include "names.h"
#include "nds_rom.h"
#include "patcher.h"

using namespace rf2;

namespace {

void usage() {
    std::puts(
        "rf2tool - herramientas para la reconstrucción de Rune Factory 2 (NDS)\n"
        "\n"
        "uso:\n"
        "  rf2tool info      <rom.nds>                      muestra cabecera, ARM9, autoload y overlays\n"
        "  rf2tool unpack    <rom.nds> <dir>                vuelca la ROM a un directorio editable\n"
        "  rf2tool pack      <dir> <salida.nds>             reconstruye la ROM desde el directorio\n"
        "  rf2tool roundtrip <rom.nds>                      verifica que leer+reconstruir da la misma ROM\n"
        "  rf2tool patch     <rom.nds|dir> <modulo.elf> <salida.nds>\n"
        "                                                   inyecta el código C++ compilado y sus ganchos\n"
        "  rf2tool hooks     <modulo.elf>                   lista los ganchos de un módulo\n"
        "  rf2tool checkhooks <modulo.elf> <dir_simbolos>   verifica dirección y nombre de cada gancho\n"
        "  rf2tool verify    <original.nds> <parcheada.nds> <modulo.elf>\n"
        "                                                   comprueba que solo cambió lo que añade el módulo\n"
        "  rf2tool gensyms   <simbolos.csv> <salida.ld> [prefijo]\n"
        "                                                   genera el script de símbolos del juego\n");
}

NdsRom loadRomOrDir(const std::string& p) {
    if (fileExists(p + "/layout.txt")) return NdsRom::loadFromDir(p);
    return NdsRom::load(p);
}

int cmdInfo(const std::string& path) {
    const NdsRom rom = loadRomOrDir(path);
    std::printf("Título:        %s (%s)\n", rom.gameTitle().c_str(), rom.gameCode().c_str());
    std::printf("Tamaño imagen: %s\n", hex(rom.imageSize).c_str());
    std::printf("ARM9: ram %s entrada %s tamaño %s\n", hex(rom.arm9Ram()).c_str(), hex(rom.arm9Entry()).c_str(),
                hex(static_cast<u32>(rom.arm9.size())).c_str());
    std::printf("ARM7: ram %s tamaño %s\n", hex(rom.arm7Ram()).c_str(), hex(static_cast<u32>(rom.arm7.size())).c_str());
    const Arm9Image a9(rom.arm9, rom.arm9Ram(), rom.arm9Footer);
    std::printf("Parámetros de módulo en %s: autoload datos %s tabla %s-%s bss %s-%s sdk %s\n",
                hex(rom.arm9Ram() + a9.paramsOffset()).c_str(), hex(a9.autoloadStart()).c_str(),
                hex(a9.autoloadListStart()).c_str(), hex(a9.autoloadListEnd()).c_str(),
                hex(a9.staticBssStart()).c_str(), hex(a9.staticBssEnd()).c_str(), hex(a9.sdkVersion()).c_str());
    for (const auto& b : a9.autoloads())
        std::printf("  autoload -> %s tamaño %s bss %s\n", hex(b.dest).c_str(), hex(b.size).c_str(),
                    hex(b.bssSize).c_str());
    std::printf("Overlays ARM9:\n");
    for (const auto& e : rom.overlays9())
        std::printf("  ov%02u ram %s tamaño %s bss %s sinit %s-%s fichero %u%s\n", e.id, hex(e.ramAddr).c_str(),
                    hex(e.ramSize).c_str(), hex(e.bssSize).c_str(), hex(e.sinitStart).c_str(),
                    hex(e.sinitEnd).c_str(), e.fileId, e.compressed() ? " (BLZ)" : "");
    std::size_t named = 0;
    for (const auto& p : rom.paths) named += !p.empty();
    std::printf("Ficheros: %zu (%zu con nombre)\n", rom.files.size(), named);
    return 0;
}

int cmdRoundtrip(const std::string& path) {
    const Bytes orig = readFile(path);
    const NdsRom rom = NdsRom::fromImage(orig);
    const Bytes rebuilt = rom.build();
    if (rebuilt == orig) {
        std::puts("OK: la ROM reconstruida es idéntica a la original");
        return 0;
    }
    std::size_t first = 0;
    while (first < orig.size() && first < rebuilt.size() && orig[first] == rebuilt[first]) ++first;
    std::printf("DIFERENTE: tamaño %zu vs %zu, primera diferencia en %s\n", orig.size(), rebuilt.size(),
                hex(static_cast<u32>(first)).c_str());
    return 1;
}

int cmdHooks(const std::string& elfPath) {
    const Elf32 elf = Elf32::load(elfPath);
    for (const auto& h : readHooks(elf)) {
        const std::string where = h.overlay == kHookArm9 ? "arm9" : "ov" + std::to_string(h.overlay);
        std::printf("%-5s %s -> %s %s\n", where.c_str(), hex(h.target).c_str(), hex(h.replacement).c_str(),
                    h.replacementName.c_str());
    }
    return 0;
}

// Recupera los nombres de función de los prólogos de perfilado del ARM9 y de cada
// overlay y los escribe como CSV (mismo formato que symbols/*.csv).
int cmdScanNames(const std::string& romPath, const std::string& outDir) {
    const NdsRom rom = loadRomOrDir(romPath);
    const u32 base = rom.arm9Ram();
    const auto armString = [&](u32 a) { return readCString(rom.arm9, base, a); };
    makeDirs(outDir);

    const auto writeCsv = [&](const std::string& file, const std::string& title,
                              const std::vector<NamedFunction>& fns) {
        std::ostringstream o;
        o << "# " << title << "\n# address,name,origin\n";
        std::map<std::string, int> count;
        for (const auto& f : fns) ++count[f.name];
        for (const auto& f : fns) {
            std::string n = f.name;
            if (count[n] > 1) n += "_" + hex(f.addr).substr(2);  // nombres repetidos: sufijo con la dirección
            o << hex(f.addr) << "," << n << ",prologue\n";
        }
        const std::string s = o.str();
        writeFile(outDir + "/" + file, Bytes(s.begin(), s.end()));
        std::printf("%-24s %5zu funciones\n", file.c_str(), fns.size());
    };

    writeCsv("arm9_prologue.csv", "ARM9: nombres leídos de los prólogos de perfilado",
             scanPrologueNames(rom.arm9, base, armString));
    for (const auto& e : rom.overlays9()) {
        const Bytes& ov = rom.files.at(e.fileId);
        // La cadena puede estar en el propio overlay o en el ARM9.
        const auto ovString = [&](u32 a) {
            const std::string s = readCString(ov, e.ramAddr, a);
            return s.empty() ? armString(a) : s;
        };
        const auto fns = scanPrologueNames(ov, e.ramAddr, ovString);
        if (fns.empty()) continue;
        char file[32];
        std::snprintf(file, sizeof file, "ov%02u_prologue.csv", e.id);
        writeCsv(file, "Overlay " + std::to_string(e.id) + ": nombres leídos de los prólogos de perfilado", fns);
    }
    return 0;
}

int cmdVerify(const std::string& origPath, const std::string& patchedPath, const std::string& elfPath) {
    const NdsRom orig = loadRomOrDir(origPath);
    const NdsRom patched = loadRomOrDir(patchedPath);
    const auto problems = verifyPatchedRom(orig, patched, Elf32::load(elfPath));
    for (const auto& p : problems) std::printf("PROBLEMA: %s\n", p.c_str());
    if (problems.empty()) std::puts("OK: la ROM parcheada contiene exactamente el módulo y sus ganchos");
    return problems.empty() ? 0 : 1;
}

// Opciones de depuración de `patch`: --no-hooks | --only a,b,c | --skip a,b,c
std::function<bool(const HookRecord&)> hookFilter(const std::vector<std::string>& opts) {
    if (opts.empty()) return nullptr;
    if (opts.size() == 1 && opts[0] == "--no-hooks") return [](const HookRecord&) { return false; };
    if (opts.size() == 2 && (opts[0] == "--only" || opts[0] == "--skip")) {
        std::set<std::string> names;
        for (const auto& n : split(opts[1], ',')) names.insert(trim(n));
        const bool only = opts[0] == "--only";
        return [names, only](const HookRecord& h) { return names.count(h.replacementName) == (only ? 1u : 0u); };
    }
    fail("opciones de patch no válidas (usa --no-hooks, --only a,b o --skip a,b)");
}

int cmdPatch(const std::string& in, const std::string& elfPath, const std::string& out,
             const std::vector<std::string>& opts) {
    NdsRom rom = loadRomOrDir(in);
    const Elf32 elf = Elf32::load(elfPath);
    const PatchReport r = applyModule(rom, elf, hookFilter(opts));
    rom.save(out);
    std::printf("Módulo en %s: %s bytes de código/datos + %s de bss\n", hex(r.codeBase).c_str(),
                hex(r.payloadSize).c_str(), hex(r.bssSize).c_str());
    std::printf("ArenaHi: %s -> %s\n", hex(r.oldArenaHi).c_str(), hex(r.newArenaHi).c_str());
    std::printf("%zu ganchos instalados\n", r.hooks.size());
    for (const auto& h : r.hooks) {
        const std::string where = h.overlay == kHookArm9 ? "arm9" : "ov" + std::to_string(h.overlay);
        std::printf("  %-5s %s -> %s %s\n", where.c_str(), hex(h.target).c_str(), hex(h.replacement).c_str(),
                    h.replacementName.c_str());
    }
    for (const auto& w : r.warnings) std::printf("AVISO: %s\n", w.c_str());
    std::printf("ROM escrita en %s\n", out.c_str());
    return 0;
}


struct SymbolEntry {
    u32 addr;
    std::string name;
};

// Lee un CSV de símbolos "dirección,nombre[,origen]" (líneas '#' = comentario).
std::vector<SymbolEntry> readSymbolCsv(const std::string& csvPath) {
    const Bytes raw = readFile(csvPath);
    std::istringstream in(std::string(raw.begin(), raw.end()));
    std::vector<SymbolEntry> out;
    std::string line;
    int lineNo = 0;
    while (std::getline(in, line)) {
        ++lineNo;
        line = trim(line);
        if (line.empty() || line[0] == '#') continue;
        const auto f = split(line, ',');
        if (f.size() < 2) fail(csvPath + ":" + std::to_string(lineNo) + ": se esperaban 'dirección,nombre'");
        out.push_back({parseU32(f[0]), trim(f[1])});
        if (!isIdentifier(out.back().name))
            fail(csvPath + ":" + std::to_string(lineNo) + ": nombre inválido '" + out.back().name + "'");
    }
    return out;
}

int cmdGenSyms(const std::string& csvPath, const std::string& outPath, const std::string& prefix) {
    std::ostringstream out;
    out << "/* Generado por rf2tool gensyms a partir de " << csvPath << ". No editar. */\n";
    out << "/* PROVIDE: si el módulo C++ define una función con el mismo nombre, se usa la del módulo. */\n";
    std::set<std::string> names;
    int n = 0;
    for (const auto& e : readSymbolCsv(csvPath)) {
        const std::string name = prefix + e.name;
        if (!names.insert(name).second) fail(csvPath + ": nombre duplicado " + name);
        out << "PROVIDE(" << name << " = " << hex(e.addr) << ");\n";
        ++n;
    }
    const std::string s = out.str();
    writeFile(outPath, Bytes(s.begin(), s.end()));
    std::printf("%d símbolos escritos en %s\n", n, outPath.c_str());
    return 0;
}

// Comprueba que cada gancho reemplaza a la función original con el mismo nombre:
// evita que una dirección mal copiada enganche la función equivocada.
int cmdCheckHooks(const std::string& elfPath, const std::string& symDir) {
    const Elf32 elf = Elf32::load(elfPath);
    const ModuleLayout lay = checkModuleLayout(elf);
    std::printf("Módulo: %s-%s (bss hasta %s), %s bytes libres bajo ArenaHi %s\n", hex(lay.loadStart).c_str(),
                hex(lay.loadEnd).c_str(), hex(lay.bssEnd).c_str(), hex(lay.arenaTop - lay.bssEnd).c_str(),
                hex(lay.arenaTop).c_str());
    const auto hooks = readHooks(elf);
    int errors = 0;
    std::map<u32, std::map<u32, std::string>> tables;  // overlay -> dirección -> nombre esperado
    for (const auto& h : hooks) {
        if (!tables.count(h.overlay)) {
            char file[64];
            std::string prefix;
            if (h.overlay == kHookArm9) {
                std::snprintf(file, sizeof file, "arm9_functions.csv");
            } else {
                std::snprintf(file, sizeof file, "ov%02u_functions.csv", h.overlay);
                char p[16];
                std::snprintf(p, sizeof p, "ov%02u_", h.overlay);
                prefix = p;
            }
            auto& t = tables[h.overlay];
            for (const auto& e : readSymbolCsv(symDir + "/" + file)) t[e.addr] = prefix + e.name;
        }
        const auto& t = tables[h.overlay];
        const auto it = t.find(h.target);
        if (it == t.end()) {
            std::printf("ERROR: %s no es el inicio de ninguna función conocida (reemplazo %s)\n",
                        hex(h.target).c_str(), h.replacementName.c_str());
            ++errors;
        } else if (it->second != h.replacementName) {
            std::printf("ERROR: %s es %s pero se reemplaza con %s\n", hex(h.target).c_str(), it->second.c_str(),
                        h.replacementName.c_str());
            ++errors;
        }
    }
    std::printf("%zu ganchos comprobados, %d errores\n", hooks.size(), errors);
    return errors ? 1 : 0;
}

}  // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
    SetConsoleOutputCP(CP_UTF8);  // mensajes en español con acentos
#endif
    std::vector<std::string> a(argv + 1, argv + argc);
    try {
        if (a.size() == 2 && a[0] == "info") return cmdInfo(a[1]);
        if (a.size() == 3 && a[0] == "unpack") {
            NdsRom::load(a[1]).saveToDir(a[2]);
            std::printf("ROM volcada en %s\n", a[2].c_str());
            return 0;
        }
        if (a.size() == 3 && a[0] == "pack") {
            NdsRom::loadFromDir(a[1]).save(a[2]);
            std::printf("ROM escrita en %s\n", a[2].c_str());
            return 0;
        }
        if (a.size() == 2 && a[0] == "roundtrip") return cmdRoundtrip(a[1]);
        if (a.size() >= 4 && a[0] == "patch") return cmdPatch(a[1], a[2], a[3], {a.begin() + 4, a.end()});
        if (a.size() == 2 && a[0] == "hooks") return cmdHooks(a[1]);
        if (a.size() == 3 && a[0] == "scannames") return cmdScanNames(a[1], a[2]);
        if (a.size() == 4 && a[0] == "verify") return cmdVerify(a[1], a[2], a[3]);
        if (a.size() == 3 && a[0] == "checkhooks") return cmdCheckHooks(a[1], a[2]);
        if ((a.size() == 3 || a.size() == 4) && a[0] == "gensyms") return cmdGenSyms(a[1], a[2], a.size() == 4 ? a[3] : "");
        usage();
        return a.empty() ? 0 : 2;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "error: %s\n", e.what());
        return 1;
    }
}
