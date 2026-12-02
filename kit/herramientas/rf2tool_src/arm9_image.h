// Modelo del binario ARM9 de Nitro: parámetros de módulo, bloques autoload y
// correspondencia dirección de RAM <-> offset en el binario.
//
// Disposición del binario ARM9 (tras la carga en RAM a partir de `ramBase`):
//
//   [ramBase, autoloadStart)                  código y datos estáticos
//   [autoloadStart, autoloadListStart)        datos de los bloques autoload, consecutivos
//   [autoloadListStart, autoloadListEnd)      tabla autoload: {destino, tamaño, bss} x N
//
// El crt0 copia cada bloque a su destino (ITCM, DTCM, ...), limpia su bss y
// después pone a cero el bss estático, que reutiliza el espacio de los datos autoload.
#pragma once

#include <vector>

#include "util.h"

namespace rf2 {

struct AutoloadBlock {
    u32 dest = 0;
    u32 size = 0;
    u32 bssSize = 0;
    u32 fileOffset = 0;  // offset de sus datos dentro del binario ARM9
};

class Arm9Image {
public:
    // `bin` es el binario ARM9 de la ROM; `footer` el pie de 12 bytes (puede estar vacío).
    Arm9Image(Bytes bin, u32 ramBase, const Bytes& footer);

    const Bytes& data() const { return bin_; }
    u32 ramBase() const { return ramBase_; }
    u32 paramsOffset() const { return paramsOff_; }

    u32 autoloadListStart() const { return param(0); }
    u32 autoloadListEnd() const { return param(1); }
    u32 autoloadStart() const { return param(2); }
    u32 staticBssStart() const { return param(3); }
    u32 staticBssEnd() const { return param(4); }
    u32 compressedEnd() const { return param(5); }
    u32 sdkVersion() const { return param(6); }

    const std::vector<AutoloadBlock>& autoloads() const { return autoloads_; }

    // Traduce una dirección de RAM (estática o de un bloque autoload) a offset en el
    // binario. Devuelve false si el rango [addr, addr+len) no está respaldado por datos.
    bool addrToOffset(u32 addr, u32 len, u32& off) const;

    u32 read32(u32 addr) const;
    void write32(u32 addr, u32 value);
    void writeBytes(u32 addr, const Bytes& bytes);

    // Añade un bloque autoload al final de la lista (sus datos se insertan tras los
    // del último bloque y la tabla se desplaza). Actualiza los parámetros de módulo.
    void addAutoload(u32 dest, const Bytes& payload, u32 bssSize);

private:
    u32 param(int i) const { return rd32(bin_, paramsOff_ + 4 * static_cast<u32>(i)); }
    void setParam(int i, u32 v) { wr32(bin_, paramsOff_ + 4 * static_cast<u32>(i), v); }
    void parseAutoloads();

    Bytes bin_;
    u32 ramBase_;
    u32 paramsOff_ = 0;
    std::vector<AutoloadBlock> autoloads_;
};

}  // namespace rf2
