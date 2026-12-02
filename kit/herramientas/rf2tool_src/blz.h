// Descompresión "Backward LZ" (BLZ) usada por el SDK de Nitro para el ARM9 y los overlays.
#pragma once

#include "util.h"

namespace rf2 {

// Descomprime un bloque BLZ completo (los últimos 8 bytes contienen la cabecera).
// Si el bloque no está comprimido (tamaño extra = 0) se devuelve tal cual.
Bytes blzDecompress(const Bytes& in);

}  // namespace rf2
