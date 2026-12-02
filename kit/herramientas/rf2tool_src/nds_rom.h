// Lectura y reconstrucción de imágenes ROM de Nintendo DS (formato NTR).
//
// La reconstrucción conserva el orden original de todas las regiones (cabecera,
// ARM9, tabla de overlays, ARM7, FNT, FAT, banner y ficheros) y los huecos que
// hubiera entre ellas, de forma que cargar y guardar una ROM sin cambios produce
// un fichero idéntico byte a byte. Si una región crece, las siguientes se
// desplazan manteniendo la alineación de 0x200 bytes.
#pragma once

#include <string>
#include <vector>

#include "util.h"

namespace rf2 {

// Entrada de la tabla de overlays (32 bytes, formato del SDK de Nitro).
struct OverlayEntry {
    u32 id = 0;
    u32 ramAddr = 0;
    u32 ramSize = 0;
    u32 bssSize = 0;
    u32 sinitStart = 0;
    u32 sinitEnd = 0;
    u32 fileId = 0;
    u32 flags = 0;  // bits 0-23: tamaño comprimido, bit 24: comprimido (BLZ), bit 25: verificación

    bool compressed() const { return (flags >> 24) & 1; }
};

std::vector<OverlayEntry> parseOverlayTable(const Bytes& raw);
Bytes buildOverlayTable(const std::vector<OverlayEntry>& entries);

namespace hdr {
constexpr u32 kGameTitle = 0x000;
constexpr u32 kGameCode = 0x00C;
constexpr u32 kCapacity = 0x014;
constexpr u32 kArm9Off = 0x020, kArm9Entry = 0x024, kArm9Ram = 0x028, kArm9Size = 0x02C;
constexpr u32 kArm7Off = 0x030, kArm7Entry = 0x034, kArm7Ram = 0x038, kArm7Size = 0x03C;
constexpr u32 kFntOff = 0x040, kFntSize = 0x044, kFatOff = 0x048, kFatSize = 0x04C;
constexpr u32 kOv9Off = 0x050, kOv9Size = 0x054, kOv7Off = 0x058, kOv7Size = 0x05C;
constexpr u32 kBannerOff = 0x068;
constexpr u32 kTotalUsed = 0x080;
constexpr u32 kHeaderSize = 0x084;
constexpr u32 kHeaderCrc = 0x15E;
}  // namespace hdr

constexpr u32 kNitroCode = 0xDEC00621;  // marca del pie del ARM9 / parámetros de módulo

class NdsRom {
public:
    // Tipos de región en la imagen.
    enum class Kind { Header, Arm9, Ov9Table, Ov7Table, Arm7, Fnt, Fat, Banner, File };

    struct Region {
        Kind kind;
        u32 index;      // id de fichero para Kind::File
        u32 align;      // alineación usada al reconstruir
        u32 gap;        // bytes de relleno extra tras la alineación (conservados del original)
    };

    // --- Contenido ---
    Bytes header;       // área de cabecera completa (normalmente 0x4000 bytes)
    Bytes arm9;         // binario ARM9 (estático + autoload), sin el pie
    Bytes arm9Footer;   // pie de 12 bytes (0xDEC00621, offset de params, 0) o vacío
    Bytes arm7;
    Bytes ov9Table;     // tabla de overlays ARM9 en bruto
    Bytes ov7Table;
    Bytes fnt;          // tabla de nombres de ficheros (se conserva tal cual)
    Bytes banner;
    std::vector<Bytes> files;        // contenido por id de fichero
    std::vector<std::string> paths;  // ruta NitroFS por id ("" si no tiene nombre, p. ej. overlays)
    std::vector<u32> emptyFileOffsets;  // offset original de ficheros vacíos (se conserva)

    // --- Disposición ---
    std::vector<Region> layout;  // en orden de aparición en la imagen
    u32 imageSize = 0;           // tamaño total del fichero (relleno incluido)

    static NdsRom load(const std::string& path);
    static NdsRom fromImage(const Bytes& image);
    Bytes build() const;
    void save(const std::string& path) const { writeFile(path, build()); }

    // Volcado/carga desde un directorio de trabajo editable.
    void saveToDir(const std::string& dir) const;
    static NdsRom loadFromDir(const std::string& dir);

    std::vector<OverlayEntry> overlays9() const { return parseOverlayTable(ov9Table); }
    void setOverlays9(const std::vector<OverlayEntry>& e) { ov9Table = buildOverlayTable(e); }

    std::string gameTitle() const;
    std::string gameCode() const;
    u32 arm9Ram() const { return rd32(header, hdr::kArm9Ram); }
    u32 arm9Entry() const { return rd32(header, hdr::kArm9Entry); }
    u32 arm7Ram() const { return rd32(header, hdr::kArm7Ram); }

    int findFile(const std::string& path) const;

private:
    static u32 bannerSize(const Bytes& image, u32 off);
    const Bytes& regionData(const Region& r) const;
    u32 regionSize(const Region& r) const;
};

}  // namespace rf2
