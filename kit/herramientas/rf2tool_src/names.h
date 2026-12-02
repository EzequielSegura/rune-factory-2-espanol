// Recuperación de nombres de función a partir del propio binario.
//
// Rune Factory 2 se compiló con perfilado de funciones: cada función empieza con
//
//     push {r0, lr}
//     ldr  r0, =<cadena con el nombre de la función>
//     bl   __prof_enter
//     pop  {r0, lr}
//
// por lo que el nombre exacto de cada función puede leerse desde su prólogo.
#pragma once

#include <functional>
#include <string>
#include <vector>

#include "util.h"

namespace rf2 {

struct NamedFunction {
    u32 addr;
    std::string name;
};

// Busca prólogos de perfilado en `code` (cargado en `base`). `readString(addr)` debe
// devolver la cadena C situada en esa dirección o "" si no es legible.
std::vector<NamedFunction> scanPrologueNames(const Bytes& code, u32 base,
                                             const std::function<std::string(u32)>& readString);

// Lee una cadena ASCII terminada en cero dentro de `img` (cargado en `base`).
std::string readCString(const Bytes& img, u32 base, u32 addr, std::size_t maxLen = 96);

bool isIdentifier(const std::string& s);

}  // namespace rf2
