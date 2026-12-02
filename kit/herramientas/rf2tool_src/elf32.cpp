#include "elf32.h"

namespace rf2 {

namespace {
constexpr u32 SHT_SYMTAB = 2;
constexpr u32 SHT_NOBITS = 8;

std::string cstr(const Bytes& tab, u32 off) {
    if (off >= tab.size()) fail("ELF: índice de cadena fuera de rango");
    std::string s;
    for (u32 i = off; i < tab.size() && tab[i]; ++i) s.push_back(static_cast<char>(tab[i]));
    return s;
}
}  // namespace

Elf32 Elf32::load(const std::string& path) { return parse(readFile(path)); }

Elf32 Elf32::parse(const Bytes& raw) {
    if (raw.size() < 52 || raw[0] != 0x7F || raw[1] != 'E' || raw[2] != 'L' || raw[3] != 'F')
        fail("ELF: firma inválida");
    if (raw[4] != 1 || raw[5] != 1) fail("ELF: se requiere ELF32 little-endian");
    Elf32 elf;
    elf.machine_ = rd16(raw, 18);
    const u32 shoff = rd32(raw, 32);
    const u16 shentsize = rd16(raw, 46);
    const u16 shnum = rd16(raw, 48);
    const u16 shstrndx = rd16(raw, 50);
    if (shentsize != 40) fail("ELF: tamaño de cabecera de sección inesperado");

    struct Raw {
        u32 name, type, flags, addr, offset, size, link, info, align, entsize;
    };
    std::vector<Raw> hs(shnum);
    for (u32 i = 0; i < shnum; ++i) {
        const u32 o = shoff + i * 40;
        hs[i] = {rd32(raw, o), rd32(raw, o + 4), rd32(raw, o + 8), rd32(raw, o + 12), rd32(raw, o + 16),
                 rd32(raw, o + 20), rd32(raw, o + 24), rd32(raw, o + 28), rd32(raw, o + 32), rd32(raw, o + 36)};
    }
    if (shstrndx >= shnum) fail("ELF: shstrndx inválido");
    const Bytes shstr = slice(raw, hs[shstrndx].offset, hs[shstrndx].size);

    for (u32 i = 0; i < shnum; ++i) {
        ElfSection s;
        s.name = cstr(shstr, hs[i].name);
        s.type = hs[i].type;
        s.flags = hs[i].flags;
        s.addr = hs[i].addr;
        s.offset = hs[i].offset;
        s.size = hs[i].size;
        if (s.type != SHT_NOBITS && s.type != 0) s.data = slice(raw, s.offset, s.size);
        elf.sections_.push_back(std::move(s));
    }
    for (u32 i = 0; i < shnum; ++i) {
        if (hs[i].type != SHT_SYMTAB) continue;
        if (hs[i].link >= shnum) fail("ELF: tabla de cadenas de símbolos inválida");
        const Bytes& strtab = elf.sections_[hs[i].link].data;
        const Bytes& symtab = elf.sections_[i].data;
        for (u32 o = 16; o + 16 <= symtab.size(); o += 16) {
            ElfSymbol sym;
            sym.name = cstr(strtab, rd32(symtab, o));
            sym.value = rd32(symtab, o + 4);
            sym.size = rd32(symtab, o + 8);
            sym.info = symtab[o + 12];
            sym.shndx = rd16(symtab, o + 14);
            if (!sym.name.empty()) elf.symIndex_[sym.name] = static_cast<u32>(elf.symbols_.size());
            elf.symbols_.push_back(std::move(sym));
        }
    }
    return elf;
}

const ElfSection* Elf32::section(const std::string& name) const {
    for (const auto& s : sections_)
        if (s.name == name) return &s;
    return nullptr;
}

bool Elf32::symbol(const std::string& name, u32& value) const {
    auto it = symIndex_.find(name);
    if (it == symIndex_.end()) return false;
    value = symbols_[it->second].value;
    return true;
}

}  // namespace rf2
