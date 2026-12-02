#include "arm9_image.h"

#include "nds_rom.h"

namespace rf2 {

Arm9Image::Arm9Image(Bytes bin, u32 ramBase, const Bytes& footer) : bin_(std::move(bin)), ramBase_(ramBase) {
    // El pie contiene el offset de los parámetros de módulo; si no existe se buscan
    // las marcas que cierran la estructura (bytes 21 06 C0 DE DE C0 06 21).
    if (footer.size() >= 8 && rd32(footer, 0) == kNitroCode) {
        paramsOff_ = rd32(footer, 4);
    } else {
        bool found = false;
        for (u32 o = 0x1C; o + 8 <= bin_.size() && o < 0x8000; o += 4) {
            if (rd32(bin_, o) == kNitroCode && rd32(bin_, o + 4) == 0x2106C0DE) {
                paramsOff_ = o - 0x1C;
                found = true;
                break;
            }
        }
        if (!found) fail("ARM9: no se encuentran los parámetros de módulo");
    }
    if (paramsOff_ + 0x24 > bin_.size() || rd32(bin_, paramsOff_ + 0x1C) != kNitroCode)
        fail("ARM9: parámetros de módulo inválidos en " + hex(paramsOff_));
    if (compressedEnd() != 0)
        fail("ARM9 comprimido (BLZ): descomprimir antes de usar Arm9Image (no soportado en este flujo)");
    parseAutoloads();
}

void Arm9Image::parseAutoloads() {
    autoloads_.clear();
    const u32 listStart = autoloadListStart() - ramBase_;
    const u32 listEnd = autoloadListEnd() - ramBase_;
    u32 dataOff = autoloadStart() - ramBase_;
    if (listEnd < listStart || listEnd > bin_.size() || (listEnd - listStart) % 12)
        fail("ARM9: tabla autoload inválida");
    for (u32 o = listStart; o < listEnd; o += 12) {
        AutoloadBlock b;
        b.dest = rd32(bin_, o);
        b.size = rd32(bin_, o + 4);
        b.bssSize = rd32(bin_, o + 8);
        b.fileOffset = dataOff;
        dataOff += b.size;
        autoloads_.push_back(b);
    }
    if (dataOff != listStart) fail("ARM9: los datos autoload no terminan donde empieza la tabla");
}

bool Arm9Image::addrToOffset(u32 addr, u32 len, u32& off) const {
    const u32 staticEnd = autoloadStart();
    if (addr >= ramBase_ && addr + len <= staticEnd && addr + len >= addr) {
        off = addr - ramBase_;
        return true;
    }
    for (const auto& b : autoloads_) {
        if (addr >= b.dest && addr + len <= b.dest + b.size && addr + len >= addr) {
            off = b.fileOffset + (addr - b.dest);
            return true;
        }
    }
    return false;
}

u32 Arm9Image::read32(u32 addr) const {
    u32 off;
    if (!addrToOffset(addr, 4, off)) fail("ARM9: dirección sin datos: " + hex(addr));
    return rd32(bin_, off);
}

void Arm9Image::write32(u32 addr, u32 value) {
    u32 off;
    if (!addrToOffset(addr, 4, off)) fail("ARM9: dirección sin datos: " + hex(addr));
    wr32(bin_, off, value);
}

void Arm9Image::writeBytes(u32 addr, const Bytes& bytes) {
    u32 off;
    if (!addrToOffset(addr, static_cast<u32>(bytes.size()), off)) fail("ARM9: rango sin datos: " + hex(addr));
    std::copy(bytes.begin(), bytes.end(), bin_.begin() + off);
}

void Arm9Image::addAutoload(u32 dest, const Bytes& payload, u32 bssSize) {
    if (payload.size() % 4 || bssSize % 4) fail("autoload: tamaño no múltiplo de 4");
    if (dest % 4) fail("autoload: destino no alineado");
    const u32 listStart = autoloadListStart() - ramBase_;
    const u32 listEnd = autoloadListEnd() - ramBase_;
    if (listEnd != bin_.size())
        fail("autoload: la tabla no está al final del binario ARM9; disposición no soportada");

    const Bytes table = slice(bin_, listStart, listEnd - listStart);
    bin_.resize(listStart);
    bin_.insert(bin_.end(), payload.begin(), payload.end());
    const u32 newListStart = static_cast<u32>(bin_.size());
    bin_.insert(bin_.end(), table.begin(), table.end());
    Bytes entry(12);
    wr32(entry, 0, dest);
    wr32(entry, 4, static_cast<u32>(payload.size()));
    wr32(entry, 8, bssSize);
    bin_.insert(bin_.end(), entry.begin(), entry.end());

    setParam(0, ramBase_ + newListStart);
    setParam(1, ramBase_ + static_cast<u32>(bin_.size()));
    parseAutoloads();
}

}  // namespace rf2
