"""Dibuja texto con las fuentes de Windows (GDI, vía ctypes; sin librerías externas).

render(texto, fuente, alto_em, negrita, ancho) -> matriz de cobertura 0..255 (antialias),
recortada al texto. `ancho` (opcional) estrecha o ensancha las letras (ancho medio en
píxeles; 0 = el normal de la fuente).

Se usa para crear rótulos con letras que no existen en los gráficos originales (por
ejemplo, la P, R, D o V de «NUEVA PARTIDA» en los botones del título), a los que luego
se aplica el sombreado del juego (ver rotulos.synth_label).
"""
import ctypes
from ctypes import wintypes

gdi32 = ctypes.WinDLL("gdi32")
user32 = ctypes.WinDLL("user32")


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


gdi32.CreateFontW.restype = wintypes.HANDLE
gdi32.CreateCompatibleDC.restype = wintypes.HANDLE
gdi32.CreateDIBSection.restype = wintypes.HANDLE
gdi32.SelectObject.restype = wintypes.HANDLE
gdi32.SelectObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
gdi32.DeleteDC.argtypes = [wintypes.HANDLE]
gdi32.SetTextColor.argtypes = [wintypes.HANDLE, wintypes.DWORD]
gdi32.SetBkMode.argtypes = [wintypes.HANDLE, ctypes.c_int]
gdi32.TextOutW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_int, wintypes.LPCWSTR, ctypes.c_int]
gdi32.CreateDIBSection.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
gdi32.CreateCompatibleDC.argtypes = [wintypes.HANDLE]

ANTIALIASED_QUALITY = 4


def render(text, face="Times New Roman", height=17, bold=True, width=0, canvas=(512, 64)):
    W, H = canvas
    dc = gdi32.CreateCompatibleDC(None)
    bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), W, -H, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    bmp = gdi32.CreateDIBSection(dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    old_bmp = gdi32.SelectObject(dc, bmp)
    font = gdi32.CreateFontW(-height, width, 0, 0, 700 if bold else 400, 0, 0, 0, 0, 0, 0,
                             ANTIALIASED_QUALITY, 0, face)
    old_font = gdi32.SelectObject(dc, font)
    gdi32.SetTextColor(dc, 0x00FFFFFF)
    gdi32.SetBkMode(dc, 1)  # TRANSPARENT
    gdi32.TextOutW(dc, 4, 4, text, len(text))
    buf = (ctypes.c_uint32 * (W * H)).from_address(bits.value)
    cov = [[buf[y * W + x] & 0xFF for x in range(W)] for y in range(H)]
    gdi32.SelectObject(dc, old_font)
    gdi32.DeleteObject(font)
    gdi32.SelectObject(dc, old_bmp)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(dc)
    ys = [y for y in range(H) if any(cov[y])]
    xs = [x for x in range(W) if any(cov[y][x] for y in range(H))]
    if not ys:
        return []
    return [row[xs[0]:xs[-1] + 1] for row in cov[ys[0]:ys[-1] + 1]]


if __name__ == "__main__":
    import sys
    c = render(sys.argv[1] if len(sys.argv) > 1 else "NUEVA PARTIDA", height=int(sys.argv[2]) if len(sys.argv) > 2 else 17)
    print(len(c[0]), "x", len(c))
    for r in c:
        print("".join(" .:-=+*#%@"[min(9, v // 26)] for v in r))
