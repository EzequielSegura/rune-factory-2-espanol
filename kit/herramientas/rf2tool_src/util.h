// rf2tool - utilidades comunes (lectura/escritura little-endian, ficheros, errores).
#pragma once

#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

namespace rf2 {

using u8 = std::uint8_t;
using u16 = std::uint16_t;
using u32 = std::uint32_t;
using s32 = std::int32_t;
using Bytes = std::vector<u8>;

class Error : public std::runtime_error {
public:
    using std::runtime_error::runtime_error;
};

[[noreturn]] void fail(const std::string& msg);
std::string hex(u32 v, int width = 8);

inline u16 rd16(const u8* p) { return static_cast<u16>(p[0] | (p[1] << 8)); }
inline u32 rd32(const u8* p) {
    return static_cast<u32>(p[0]) | (static_cast<u32>(p[1]) << 8) |
           (static_cast<u32>(p[2]) << 16) | (static_cast<u32>(p[3]) << 24);
}
inline void wr16(u8* p, u16 v) {
    p[0] = static_cast<u8>(v);
    p[1] = static_cast<u8>(v >> 8);
}
inline void wr32(u8* p, u32 v) {
    p[0] = static_cast<u8>(v);
    p[1] = static_cast<u8>(v >> 8);
    p[2] = static_cast<u8>(v >> 16);
    p[3] = static_cast<u8>(v >> 24);
}

// Lectura con comprobación de límites sobre un buffer.
u16 rd16(const Bytes& b, std::size_t off);
u32 rd32(const Bytes& b, std::size_t off);
void wr16(Bytes& b, std::size_t off, u16 v);
void wr32(Bytes& b, std::size_t off, u32 v);
Bytes slice(const Bytes& b, std::size_t off, std::size_t len);

inline u32 alignUp(u32 v, u32 a) { return (v + a - 1) & ~(a - 1); }

Bytes readFile(const std::string& path);
void writeFile(const std::string& path, const Bytes& data);
void makeDirs(const std::string& path);
bool fileExists(const std::string& path);

// CRC16 usado por la cabecera NDS (polinomio 0xA001, valor inicial 0xFFFF).
u16 crc16(const u8* data, std::size_t len, u16 init = 0xFFFF);

std::string trim(const std::string& s);
std::vector<std::string> split(const std::string& s, char sep);
u32 parseU32(const std::string& s);  // admite decimal o 0x...

}  // namespace rf2
