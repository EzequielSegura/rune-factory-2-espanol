// Lector mínimo de ELF32 little-endian (ARM) para los módulos enlazados con ld.lld.
#pragma once

#include <map>
#include <string>
#include <vector>

#include "util.h"

namespace rf2 {

struct ElfSection {
    std::string name;
    u32 type = 0;   // SHT_*
    u32 flags = 0;  // SHF_*
    u32 addr = 0;
    u32 offset = 0;
    u32 size = 0;
    Bytes data;     // vacío para SHT_NOBITS

    bool alloc() const { return flags & 0x2; }
    bool nobits() const { return type == 8; }
};

struct ElfSymbol {
    std::string name;
    u32 value = 0;
    u32 size = 0;
    u8 info = 0;
    u16 shndx = 0;
};

class Elf32 {
public:
    static Elf32 load(const std::string& path);
    static Elf32 parse(const Bytes& raw);

    const std::vector<ElfSection>& sections() const { return sections_; }
    const ElfSection* section(const std::string& name) const;
    const std::vector<ElfSymbol>& symbols() const { return symbols_; }
    bool symbol(const std::string& name, u32& value) const;
    u16 machine() const { return machine_; }

private:
    u16 machine_ = 0;
    std::vector<ElfSection> sections_;
    std::vector<ElfSymbol> symbols_;
    std::map<std::string, u32> symIndex_;
};

}  // namespace rf2
