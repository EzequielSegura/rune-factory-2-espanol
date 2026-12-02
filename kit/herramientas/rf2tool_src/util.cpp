#include "util.h"

#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>

namespace rf2 {

void fail(const std::string& msg) { throw Error(msg); }

std::string hex(u32 v, int width) {
    char buf[16];
    std::snprintf(buf, sizeof buf, "0x%0*X", width, v);
    return buf;
}

static void checkRange(const Bytes& b, std::size_t off, std::size_t len) {
    if (off > b.size() || len > b.size() - off)
        fail("acceso fuera de rango: offset " + hex(static_cast<u32>(off)) + " + " +
             std::to_string(len) + " > " + hex(static_cast<u32>(b.size())));
}

u16 rd16(const Bytes& b, std::size_t off) {
    checkRange(b, off, 2);
    return rd16(b.data() + off);
}
u32 rd32(const Bytes& b, std::size_t off) {
    checkRange(b, off, 4);
    return rd32(b.data() + off);
}
void wr16(Bytes& b, std::size_t off, u16 v) {
    checkRange(b, off, 2);
    wr16(b.data() + off, v);
}
void wr32(Bytes& b, std::size_t off, u32 v) {
    checkRange(b, off, 4);
    wr32(b.data() + off, v);
}
Bytes slice(const Bytes& b, std::size_t off, std::size_t len) {
    checkRange(b, off, len);
    return Bytes(b.begin() + static_cast<std::ptrdiff_t>(off),
                 b.begin() + static_cast<std::ptrdiff_t>(off + len));
}

Bytes readFile(const std::string& path) {
    std::ifstream f(std::filesystem::u8path(path), std::ios::binary);
    if (!f) fail("no se puede abrir: " + path);
    f.seekg(0, std::ios::end);
    const auto size = static_cast<std::size_t>(f.tellg());
    f.seekg(0, std::ios::beg);
    Bytes data(size);
    if (size && !f.read(reinterpret_cast<char*>(data.data()), static_cast<std::streamsize>(size)))
        fail("error leyendo: " + path);
    return data;
}

void writeFile(const std::string& path, const Bytes& data) {
    const auto p = std::filesystem::u8path(path);
    if (p.has_parent_path()) std::filesystem::create_directories(p.parent_path());
    std::ofstream f(p, std::ios::binary | std::ios::trunc);
    if (!f) fail("no se puede crear: " + path);
    if (!data.empty() &&
        !f.write(reinterpret_cast<const char*>(data.data()), static_cast<std::streamsize>(data.size())))
        fail("error escribiendo: " + path);
}

void makeDirs(const std::string& path) { std::filesystem::create_directories(std::filesystem::u8path(path)); }

bool fileExists(const std::string& path) { return std::filesystem::exists(std::filesystem::u8path(path)); }

u16 crc16(const u8* data, std::size_t len, u16 init) {
    u32 crc = init;
    for (std::size_t i = 0; i < len; ++i) {
        crc ^= data[i];
        for (int b = 0; b < 8; ++b) crc = (crc & 1) ? (crc >> 1) ^ 0xA001 : (crc >> 1);
    }
    return static_cast<u16>(crc);
}

std::string trim(const std::string& s) {
    const auto a = s.find_first_not_of(" \t\r\n");
    if (a == std::string::npos) return {};
    const auto b = s.find_last_not_of(" \t\r\n");
    return s.substr(a, b - a + 1);
}

std::vector<std::string> split(const std::string& s, char sep) {
    std::vector<std::string> out;
    std::string cur;
    std::istringstream in(s);
    while (std::getline(in, cur, sep)) out.push_back(cur);
    if (!s.empty() && s.back() == sep) out.emplace_back();
    return out;
}

u32 parseU32(const std::string& s) {
    const std::string t = trim(s);
    if (t.empty()) fail("número vacío");
    std::size_t idx = 0;
    unsigned long v = 0;
    try {
        v = std::stoul(t, &idx, 0);
    } catch (const std::exception&) {
        fail("número inválido: '" + t + "'");
    }
    if (idx != t.size() || v > 0xFFFFFFFFul) fail("número inválido: '" + t + "'");
    return static_cast<u32>(v);
}

}  // namespace rf2
