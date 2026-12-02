// Inyección de un módulo de código (ELF ARM enlazado con game/linker/rf2_module.ld)
// en una ROM: el código se añade como bloque autoload del ARM9 al final de la arena
// principal, se baja ArenaHi para que el heap del juego no lo pise y se escribe un
// salto `b` al principio de cada función original reemplazada.
#pragma once

#include <functional>
#include <string>
#include <vector>

#include "elf32.h"
#include "nds_rom.h"

namespace rf2 {

constexpr u32 kHookArm9 = 0xFFFFFFFF;  // valor de `overlay` para funciones del ARM9

struct HookRecord {
    u32 target = 0;       // dirección de la función original
    u32 replacement = 0;  // dirección de la nueva implementación
    u32 overlay = kHookArm9;
    u32 flags = 0;
    std::string replacementName;  // resuelto desde la tabla de símbolos (informativo)
    u32 originalWord = 0;         // instrucción original sobrescrita (informativo)
};

struct PatchReport {
    u32 codeBase = 0;
    u32 payloadSize = 0;
    u32 bssSize = 0;
    u32 oldArenaHi = 0;
    u32 newArenaHi = 0;
    std::vector<HookRecord> hooks;
    std::vector<std::string> warnings;
};

struct ModuleLayout {
    u32 loadStart = 0, loadEnd = 0, bssEnd = 0, arenaTop = 0;
};

// Valida la disposición del módulo (símbolos de carga, alineación, que quepa bajo el
// ArenaHi original, sin constructores globales) y la devuelve; lanza si no es válida.
ModuleLayout checkModuleLayout(const Elf32& elf);

// Lee la tabla .rf2.hooks del módulo.
std::vector<HookRecord> readHooks(const Elf32& elf);

// Aplica el módulo a la ROM (modifica `rom`). `filter` (opcional) decide qué ganchos se
// instalan; sirve para depurar instalando solo un subconjunto.
PatchReport applyModule(NdsRom& rom, const Elf32& elf,
                        const std::function<bool(const HookRecord&)>& filter = nullptr);

// Codifica `b dest` situado en `src` (modo ARM, condición AL).
u32 encodeArmBranch(u32 src, u32 dest);

// Comprueba que `patched` es exactamente `original` + el módulo: solo cambian los
// parámetros de módulo, el literal de ArenaHi y la primera instrucción de cada
// función enganchada; el nuevo bloque autoload coincide con el módulo; el resto de la
// ROM (ARM7, ficheros, overlays no enganchados) es idéntico. Devuelve los problemas.
std::vector<std::string> verifyPatchedRom(const NdsRom& original, const NdsRom& patched, const Elf32& elf);

}  // namespace rf2
