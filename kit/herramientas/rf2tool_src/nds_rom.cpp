#include "nds_rom.h"

#include <algorithm>
#include <map>
#include <sstream>

namespace rf2 {

namespace {

constexpr u32 kAlign = 0x200;
constexpr u8 kPad = 0xFF;

const char* kindName(NdsRom::Kind k) {
    switch (k) {
        case NdsRom::Kind::Header: return "header";
        case NdsRom::Kind::Arm9: return "arm9";
        case NdsRom::Kind::Ov9Table: return "ov9table";
        case NdsRom::Kind::Ov7Table: return "ov7table";
        case NdsRom::Kind::Arm7: return "arm7";
        case NdsRom::Kind::Fnt: return "fnt";
        case NdsRom::Kind::Fat: return "fat";
        case NdsRom::Kind::Banner: return "banner";
        case NdsRom::Kind::File: return "file";
    }
    return "?";
}

NdsRom::Kind kindFromName(const std::string& s) {
    static const std::map<std::string, NdsRom::Kind> m = {
        {"header", NdsRom::Kind::Header}, {"arm9", NdsRom::Kind::Arm9},
        {"ov9table", NdsRom::Kind::Ov9Table}, {"ov7table", NdsRom::Kind::Ov7Table},
        {"arm7", NdsRom::Kind::Arm7}, {"fnt", NdsRom::Kind::Fnt},
        {"fat", NdsRom::Kind::Fat}, {"banner", NdsRom::Kind::Banner},
        {"file", NdsRom::Kind::File}};
    auto it = m.find(s);
    if (it == m.end()) fail("tipo de región desconocido: " + s);
    return it->second;
}

// Recorre la FNT y devuelve la ruta de cada id de fichero con nombre.
void walkFnt(const Bytes& fnt, u32 dirId, const std::string& prefix, std::vector<std::string>& paths,
             int depth) {
    if (depth > 64) fail("FNT: anidamiento excesivo (¿tabla corrupta?)");
    const u32 entry = (dirId & 0xFFF) * 8;
    const u32 subOff = rd32(fnt, entry);
    u32 fileId = rd16(fnt, entry + 4);
    u32 p = subOff;
    for (;;) {
        if (p >= fnt.size()) fail("FNT: fin inesperado");
        const u8 t = fnt[p++];
        if (t == 0) break;
        const u32 len = t & 0x7F;
        if (p + len > fnt.size()) fail("FNT: nombre fuera de rango");
        const std::string name(reinterpret_cast<const char*>(&fnt[p]), len);
        p += len;
        if (t & 0x80) {
            const u32 sub = rd16(fnt, p);
            p += 2;
            walkFnt(fnt, sub, prefix + name + "/", paths, depth + 1);
        } else {
            if (fileId >= paths.size()) paths.resize(fileId + 1);
            paths[fileId] = prefix + name;
            ++fileId;
        }
    }
}

}  // namespace

std::vector<OverlayEntry> parseOverlayTable(const Bytes& raw) {
    if (raw.size() % 32) fail("tabla de overlays con tamaño no múltiplo de 32");
    std::vector<OverlayEntry> out;
    for (std::size_t o = 0; o < raw.size(); o += 32) {
        OverlayEntry e;
        e.id = rd32(raw, o + 0);
        e.ramAddr = rd32(raw, o + 4);
        e.ramSize = rd32(raw, o + 8);
        e.bssSize = rd32(raw, o + 12);
        e.sinitStart = rd32(raw, o + 16);
        e.sinitEnd = rd32(raw, o + 20);
        e.fileId = rd32(raw, o + 24);
        e.flags = rd32(raw, o + 28);
        out.push_back(e);
    }
    return out;
}

Bytes buildOverlayTable(const std::vector<OverlayEntry>& entries) {
    Bytes raw(entries.size() * 32);
    for (std::size_t i = 0; i < entries.size(); ++i) {
        const auto& e = entries[i];
        const std::size_t o = i * 32;
        wr32(raw, o + 0, e.id);
        wr32(raw, o + 4, e.ramAddr);
        wr32(raw, o + 8, e.ramSize);
        wr32(raw, o + 12, e.bssSize);
        wr32(raw, o + 16, e.sinitStart);
        wr32(raw, o + 20, e.sinitEnd);
        wr32(raw, o + 24, e.fileId);
        wr32(raw, o + 28, e.flags);
    }
    return raw;
}

u32 NdsRom::bannerSize(const Bytes& image, u32 off) {
    if (off == 0) return 0;
    const u16 ver = rd16(image, off);
    switch (ver) {
        case 0x0001: return 0x840;
        case 0x0002: return 0x940;
        case 0x0003: return 0xA40;
        case 0x0103: return 0x23C0;
        default: return 0x840;
    }
}

NdsRom NdsRom::load(const std::string& path) { return fromImage(readFile(path)); }

NdsRom NdsRom::fromImage(const Bytes& img) {
    if (img.size() < 0x200) fail("fichero demasiado pequeño para ser una ROM de NDS");
    NdsRom rom;
    rom.imageSize = static_cast<u32>(img.size());

    const u32 headerSize = rd32(img, hdr::kHeaderSize);
    const u32 arm9Off = rd32(img, hdr::kArm9Off), arm9Size = rd32(img, hdr::kArm9Size);
    const u32 arm7Off = rd32(img, hdr::kArm7Off), arm7Size = rd32(img, hdr::kArm7Size);
    const u32 fntOff = rd32(img, hdr::kFntOff), fntSize = rd32(img, hdr::kFntSize);
    const u32 fatOff = rd32(img, hdr::kFatOff), fatSize = rd32(img, hdr::kFatSize);
    const u32 ov9Off = rd32(img, hdr::kOv9Off), ov9Size = rd32(img, hdr::kOv9Size);
    const u32 ov7Off = rd32(img, hdr::kOv7Off), ov7Size = rd32(img, hdr::kOv7Size);
    const u32 bannerOff = rd32(img, hdr::kBannerOff);

    if (headerSize < 0x200 || headerSize > arm9Off) fail("tamaño de cabecera inválido");
    const u16 crc = crc16(img.data(), 0x15E);
    if (crc != rd16(img, hdr::kHeaderCrc))
        fail("CRC de cabecera incorrecto (" + hex(crc, 4) + "), ¿no es una ROM de NDS?");

    rom.header = slice(img, 0, arm9Off);  // cabecera + relleno hasta el ARM9
    rom.arm9 = slice(img, arm9Off, arm9Size);
    if (arm9Off + arm9Size + 12 <= img.size() && rd32(img, arm9Off + arm9Size) == kNitroCode)
        rom.arm9Footer = slice(img, arm9Off + arm9Size, 12);
    rom.arm7 = slice(img, arm7Off, arm7Size);
    rom.fnt = slice(img, fntOff, fntSize);
    rom.ov9Table = ov9Size ? slice(img, ov9Off, ov9Size) : Bytes{};
    rom.ov7Table = ov7Size ? slice(img, ov7Off, ov7Size) : Bytes{};
    const u32 bSize = bannerSize(img, bannerOff);
    rom.banner = bSize ? slice(img, bannerOff, bSize) : Bytes{};

    struct Placed {
        Kind kind;
        u32 index;
        u32 start, end;
    };
    std::vector<Placed> placed;
    placed.push_back({Kind::Header, 0, 0, arm9Off});
    placed.push_back({Kind::Arm9, 0, arm9Off, arm9Off + arm9Size + static_cast<u32>(rom.arm9Footer.size())});
    if (ov9Size) placed.push_back({Kind::Ov9Table, 0, ov9Off, ov9Off + ov9Size});
    if (ov7Size) placed.push_back({Kind::Ov7Table, 0, ov7Off, ov7Off + ov7Size});
    placed.push_back({Kind::Arm7, 0, arm7Off, arm7Off + arm7Size});
    placed.push_back({Kind::Fnt, 0, fntOff, fntOff + fntSize});
    placed.push_back({Kind::Fat, 0, fatOff, fatOff + fatSize});
    if (bSize) placed.push_back({Kind::Banner, 0, bannerOff, bannerOff + bSize});

    const u32 nFiles = fatSize / 8;
    rom.files.resize(nFiles);
    rom.emptyFileOffsets.assign(nFiles, 0);
    for (u32 i = 0; i < nFiles; ++i) {
        const u32 s = rd32(img, fatOff + i * 8), e = rd32(img, fatOff + i * 8 + 4);
        if (e < s || e > img.size()) fail("entrada FAT inválida para el fichero " + std::to_string(i));
        rom.files[i] = slice(img, s, e - s);
        if (e == s)
            rom.emptyFileOffsets[i] = s;
        else
            placed.push_back({Kind::File, i, s, e});
    }

    std::stable_sort(placed.begin(), placed.end(),
                     [](const Placed& a, const Placed& b) { return a.start < b.start; });

    u32 prevEnd = 0;
    for (std::size_t i = 0; i < placed.size(); ++i) {
        const auto& p = placed[i];
        Region r{p.kind, p.index, kAlign, 0};
        if (i == 0) {
            if (p.start != 0) fail("la cabecera no empieza en 0");
        } else if (p.start >= alignUp(prevEnd, kAlign)) {
            r.gap = p.start - alignUp(prevEnd, kAlign);
        } else if (p.start >= prevEnd) {
            r.align = 1;  // región no alineada a 0x200 en el original
            r.gap = p.start - prevEnd;
        } else {
            fail("regiones solapadas en la ROM (offset " + hex(p.start) + ")");
        }
        rom.layout.push_back(r);
        prevEnd = p.end;
    }

    rom.paths.assign(nFiles, "");
    if (!rom.fnt.empty()) {
        std::vector<std::string> paths;
        walkFnt(rom.fnt, 0xF000, "", paths, 0);
        for (std::size_t i = 0; i < paths.size() && i < nFiles; ++i) rom.paths[i] = paths[i];
    }
    return rom;
}

const Bytes& NdsRom::regionData(const Region& r) const {
    switch (r.kind) {
        case Kind::Header: return header;
        case Kind::Arm9: return arm9;
        case Kind::Ov9Table: return ov9Table;
        case Kind::Ov7Table: return ov7Table;
        case Kind::Arm7: return arm7;
        case Kind::Fnt: return fnt;
        case Kind::Banner: return banner;
        case Kind::File: return files.at(r.index);
        case Kind::Fat: break;
    }
    fail("regionData: región sin datos directos");
}

u32 NdsRom::regionSize(const Region& r) const {
    if (r.kind == Kind::Fat) return static_cast<u32>(files.size() * 8);
    if (r.kind == Kind::Arm9) return static_cast<u32>(arm9.size() + arm9Footer.size());
    return static_cast<u32>(regionData(r).size());
}

Bytes NdsRom::build() const {
    if (header.size() < 0x200) fail("cabecera incompleta");
    // 1) Calcular la posición de cada región.
    std::vector<u32> offs(layout.size());
    u32 cursor = 0;
    for (std::size_t i = 0; i < layout.size(); ++i) {
        const auto& r = layout[i];
        const u32 start = (i == 0) ? 0 : alignUp(cursor, r.align) + r.gap;
        offs[i] = start;
        cursor = start + regionSize(r);
    }
    const u32 used = cursor;

    // 2) Tamaño de la imagen: el original si cabe; si no, la siguiente potencia de dos.
    u32 total = imageSize;
    if (used > total) {
        total = 0x20000;
        while (total < used) total <<= 1;
    }
    Bytes img(total, kPad);

    // 3) Copiar regiones y construir la FAT.
    Bytes fat(files.size() * 8, 0);
    u32 fatOff = 0, fatSize = static_cast<u32>(fat.size());
    for (std::size_t i = 0; i < files.size(); ++i) {
        wr32(fat, i * 8, emptyFileOffsets[i]);
        wr32(fat, i * 8 + 4, emptyFileOffsets[i]);
    }
    Bytes hdrOut = header;
    for (std::size_t i = 0; i < layout.size(); ++i) {
        const auto& r = layout[i];
        const u32 o = offs[i];
        switch (r.kind) {
            case Kind::Fat: fatOff = o; continue;
            case Kind::File:
                wr32(fat, r.index * 8, o);
                wr32(fat, r.index * 8 + 4, o + static_cast<u32>(files[r.index].size()));
                break;
            case Kind::Arm9:
                wr32(hdrOut, hdr::kArm9Off, o);
                wr32(hdrOut, hdr::kArm9Size, static_cast<u32>(arm9.size()));
                std::copy(arm9Footer.begin(), arm9Footer.end(),
                          img.begin() + static_cast<std::ptrdiff_t>(o + arm9.size()));
                break;
            case Kind::Arm7:
                wr32(hdrOut, hdr::kArm7Off, o);
                wr32(hdrOut, hdr::kArm7Size, static_cast<u32>(arm7.size()));
                break;
            case Kind::Fnt:
                wr32(hdrOut, hdr::kFntOff, o);
                wr32(hdrOut, hdr::kFntSize, static_cast<u32>(fnt.size()));
                break;
            case Kind::Ov9Table:
                wr32(hdrOut, hdr::kOv9Off, o);
                wr32(hdrOut, hdr::kOv9Size, static_cast<u32>(ov9Table.size()));
                break;
            case Kind::Ov7Table:
                wr32(hdrOut, hdr::kOv7Off, o);
                wr32(hdrOut, hdr::kOv7Size, static_cast<u32>(ov7Table.size()));
                break;
            case Kind::Banner: wr32(hdrOut, hdr::kBannerOff, o); break;
            case Kind::Header: break;
        }
        if (r.kind == Kind::Header) continue;  // la cabecera se escribe al final
        const Bytes& d = regionData(r);
        std::copy(d.begin(), d.end(), img.begin() + o);
    }
    wr32(hdrOut, hdr::kFatOff, fatOff);
    wr32(hdrOut, hdr::kFatSize, fatSize);
    std::copy(fat.begin(), fat.end(), img.begin() + fatOff);

    // 4) Cabecera: tamaño usado, capacidad y CRC.
    wr32(hdrOut, hdr::kTotalUsed, used);
    u8 cap = 0;
    while ((0x20000u << cap) < total) ++cap;
    if (total > imageSize) hdrOut[hdr::kCapacity] = cap;
    wr16(hdrOut, hdr::kHeaderCrc, crc16(hdrOut.data(), 0x15E));
    std::copy(hdrOut.begin(), hdrOut.end(), img.begin());
    return img;
}

std::string NdsRom::gameTitle() const {
    std::string s(reinterpret_cast<const char*>(&header[hdr::kGameTitle]), 12);
    return s.substr(0, s.find('\0'));
}

std::string NdsRom::gameCode() const {
    return std::string(reinterpret_cast<const char*>(&header[hdr::kGameCode]), 4);
}

int NdsRom::findFile(const std::string& path) const {
    for (std::size_t i = 0; i < paths.size(); ++i)
        if (paths[i] == path) return static_cast<int>(i);
    return -1;
}

// ---------------------------------------------------------------------------
// Directorio de trabajo:
//   header.bin arm9.bin arm9_footer.bin arm7.bin y9.bin y7.bin fnt.bin banner.bin
//   overlay/ov_NN.bin       (overlays ARM9 por id de overlay)
//   files/<ruta NitroFS>    (ficheros con nombre)
//   files/__id_NNNNN.bin    (ficheros sin nombre que no son overlays)
//   layout.txt              (orden, huecos y tamaño de imagen; necesario para reconstruir)
// ---------------------------------------------------------------------------

static std::string unnamedPath(u32 id) {
    char buf[32];
    std::snprintf(buf, sizeof buf, "files/__id_%05u.bin", id);
    return buf;
}

static std::string overlayPath(u32 ovId) {
    char buf[32];
    std::snprintf(buf, sizeof buf, "overlay/ov_%02u.bin", ovId);
    return buf;
}

void NdsRom::saveToDir(const std::string& dir) const {
    makeDirs(dir);
    const auto put = [&](const std::string& name, const Bytes& b) { writeFile(dir + "/" + name, b); };
    put("header.bin", header);
    put("arm9.bin", arm9);
    if (!arm9Footer.empty()) put("arm9_footer.bin", arm9Footer);
    put("arm7.bin", arm7);
    put("y9.bin", ov9Table);
    if (!ov7Table.empty()) put("y7.bin", ov7Table);
    put("fnt.bin", fnt);
    if (!banner.empty()) put("banner.bin", banner);

    std::vector<int> fileToOverlay(files.size(), -1);
    for (const auto& e : overlays9()) {
        if (e.fileId >= files.size()) fail("overlay con id de fichero inválido");
        fileToOverlay[e.fileId] = static_cast<int>(e.id);
    }

    std::ostringstream lay;
    lay << "# rf2tool layout v1 - no editar a mano salvo que se sepa lo que se hace\n";
    lay << "image_size " << hex(imageSize) << "\n";
    for (std::size_t i = 0; i < files.size(); ++i) {
        std::string rel;
        if (fileToOverlay[i] >= 0)
            rel = overlayPath(static_cast<u32>(fileToOverlay[i]));
        else if (!paths[i].empty())
            rel = "files/" + paths[i];
        else
            rel = unnamedPath(static_cast<u32>(i));
        put(rel, files[i]);
        lay << "file " << i << " " << hex(emptyFileOffsets[i]) << " " << rel << "\n";
    }
    for (const auto& r : layout)
        lay << "region " << kindName(r.kind) << " " << r.index << " " << hex(r.align) << " " << hex(r.gap) << "\n";
    const std::string s = lay.str();
    put("layout.txt", Bytes(s.begin(), s.end()));
}

NdsRom NdsRom::loadFromDir(const std::string& dir) {
    NdsRom rom;
    const auto get = [&](const std::string& name) { return readFile(dir + "/" + name); };
    const auto opt = [&](const std::string& name) {
        return fileExists(dir + "/" + name) ? get(name) : Bytes{};
    };
    rom.header = get("header.bin");
    rom.arm9 = get("arm9.bin");
    rom.arm9Footer = opt("arm9_footer.bin");
    rom.arm7 = get("arm7.bin");
    rom.ov9Table = get("y9.bin");
    rom.ov7Table = opt("y7.bin");
    rom.fnt = get("fnt.bin");
    rom.banner = opt("banner.bin");

    const Bytes layRaw = get("layout.txt");
    std::istringstream in(std::string(layRaw.begin(), layRaw.end()));
    std::string line;
    while (std::getline(in, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#') continue;
        std::istringstream ls(line);
        std::string tag;
        ls >> tag;
        if (tag == "image_size") {
            std::string v;
            ls >> v;
            rom.imageSize = parseU32(v);
        } else if (tag == "file") {
            std::string id, emptyOff, rel;
            ls >> id >> emptyOff;
            std::getline(ls, rel);
            rel = trim(rel);
            const u32 i = parseU32(id);
            if (i >= rom.files.size()) {
                rom.files.resize(i + 1);
                rom.paths.resize(i + 1);
                rom.emptyFileOffsets.resize(i + 1);
            }
            rom.files[i] = get(rel);
            rom.emptyFileOffsets[i] = parseU32(emptyOff);
            if (rel.rfind("files/", 0) == 0 && rel.rfind("files/__id_", 0) != 0) rom.paths[i] = rel.substr(6);
        } else if (tag == "region") {
            std::string k, idx, al, gap;
            ls >> k >> idx >> al >> gap;
            rom.layout.push_back({kindFromName(k), parseU32(idx), parseU32(al), parseU32(gap)});
        } else {
            fail("layout.txt: línea no reconocida: " + line);
        }
    }
    if (rom.layout.empty()) fail("layout.txt sin regiones");
    // Un fichero que estaba vacío y ahora tiene contenido necesita su propia región.
    for (std::size_t i = 0; i < rom.files.size(); ++i) {
        const bool inLayout = std::any_of(rom.layout.begin(), rom.layout.end(), [&](const Region& r) {
            return r.kind == Kind::File && r.index == i;
        });
        if (!inLayout && !rom.files[i].empty()) rom.layout.push_back({Kind::File, static_cast<u32>(i), kAlign, 0});
    }
    return rom;
}

}  // namespace rf2
