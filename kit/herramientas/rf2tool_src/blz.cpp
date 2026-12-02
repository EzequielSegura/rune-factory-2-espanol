#include "blz.h"

namespace rf2 {

Bytes blzDecompress(const Bytes& in) {
    if (in.size() < 8) fail("BLZ: bloque demasiado pequeño");
    const u32 footer = rd32(in, in.size() - 8);
    const u32 extra = rd32(in, in.size() - 4);
    if (extra == 0) return in;

    const u32 encLen = footer & 0xFFFFFF;  // bytes comprimidos (incluida la cabecera)
    const u32 hdrLen = footer >> 24;       // tamaño de la cabecera
    if (encLen > in.size() || hdrLen > encLen || hdrLen < 8) fail("BLZ: cabecera inválida");

    Bytes out(in.size() + extra);
    std::copy(in.begin(), in.end(), out.begin());
    std::size_t src = in.size() - hdrLen;
    std::size_t dst = out.size();
    const std::size_t end = in.size() - encLen;

    while (src > end) {
        u8 flags = in[--src];
        for (int i = 0; i < 8 && src > end; ++i, flags <<= 1) {
            if (flags & 0x80) {
                if (src < end + 2) fail("BLZ: datos truncados");
                src -= 2;
                const u32 v = in[src] | (in[src + 1] << 8);
                const u32 len = (v >> 12) + 3;
                const u32 disp = (v & 0xFFF) + 3;
                for (u32 k = 0; k < len; ++k) {
                    if (dst == 0 || dst + disp - 1 >= out.size()) fail("BLZ: referencia fuera de rango");
                    --dst;
                    out[dst] = out[dst + disp];
                }
            } else {
                if (dst == 0) fail("BLZ: desbordamiento de salida");
                out[--dst] = in[--src];
            }
        }
    }
    return out;
}

}  // namespace rf2
