#include "names.h"

#include <cctype>

namespace rf2 {

namespace {
constexpr u32 kPushR0Lr = 0xE92D4001;        // push {r0, lr}
constexpr u32 kLdrR0PcMask = 0xFFFFF000;     // ldr r0, [pc, #imm12]
constexpr u32 kLdrR0Pc = 0xE59F0000;
}  // namespace

bool isIdentifier(const std::string& s) {
    if (s.empty() || !(std::isalpha(static_cast<unsigned char>(s[0])) || s[0] == '_')) return false;
    for (char c : s)
        if (!(std::isalnum(static_cast<unsigned char>(c)) || c == '_')) return false;
    return true;
}

std::string readCString(const Bytes& img, u32 base, u32 addr, std::size_t maxLen) {
    if (addr < base || addr >= base + img.size()) return {};
    std::string s;
    for (std::size_t i = addr - base; i < img.size() && s.size() <= maxLen; ++i) {
        const char c = static_cast<char>(img[i]);
        if (c == '\0') return s;
        if (c < 0x20 || c > 0x7E) return {};
        s.push_back(c);
    }
    return {};  // sin terminador dentro del límite
}

std::vector<NamedFunction> scanPrologueNames(const Bytes& code, u32 base,
                                             const std::function<std::string(u32)>& readString) {
    std::vector<NamedFunction> out;
    for (std::size_t o = 0; o + 8 <= code.size(); o += 4) {
        if (rd32(code, o) != kPushR0Lr) continue;
        const u32 ldr = rd32(code, o + 4);
        if ((ldr & kLdrR0PcMask) != kLdrR0Pc) continue;
        const std::size_t lit = o + 4 + 8 + (ldr & 0xFFF);  // pc = instrucción + 8
        if (lit + 4 > code.size()) continue;
        const std::string name = readString(rd32(code, lit));
        if (isIdentifier(name)) out.push_back({base + static_cast<u32>(o), name});
    }
    return out;
}

}  // namespace rf2
