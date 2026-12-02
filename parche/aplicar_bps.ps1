# Aplica rf2_es.bps a tu ROM de Rune Factory 2 (USA) sin instalar nada.
# Uso: arrastra la ROM sobre "Aplicar_parche.bat", o
#      powershell -ExecutionPolicy Bypass -File aplicar_bps.ps1 -Rom "ruta\rom.nds" [-Parche x.bps] [-Salida y.nds]
param(
    [string]$Rom = "",
    [string]$Parche = "",
    [string]$Salida = ""
)
$ErrorActionPreference = "Stop"
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Parche) { $Parche = Join-Path $aqui "rf2_es.bps" }

Add-Type -TypeDefinition @'
using System;
public static class Bps
{
    static uint[] table;

    public static uint Crc32(byte[] d, int len)
    {
        if (table == null)
        {
            table = new uint[256];
            for (uint i = 0; i < 256; i++)
            {
                uint c = i;
                for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320u ^ (c >> 1) : c >> 1;
                table[i] = c;
            }
        }
        uint crc = 0xFFFFFFFFu;
        for (int i = 0; i < len; i++) crc = table[(crc ^ d[i]) & 0xFF] ^ (crc >> 8);
        return crc ^ 0xFFFFFFFFu;
    }

    static long Dec(byte[] p, ref int o)
    {
        long data = 0, shift = 1;
        while (true)
        {
            byte x = p[o++];
            data += (x & 0x7F) * shift;
            if ((x & 0x80) != 0) break;
            shift <<= 7;
            data += shift;
        }
        return data;
    }

    // Devuelve la ROM parcheada; lanza una excepción con un código si algo no cuadra.
    public static byte[] Apply(byte[] src, byte[] patch)
    {
        int n = patch.Length;
        if (n < 19 || patch[0] != 'B' || patch[1] != 'P' || patch[2] != 'S' || patch[3] != '1')
            throw new Exception("NO_BPS");
        if (Crc32(patch, n - 4) != BitConverter.ToUInt32(patch, n - 4)) throw new Exception("PATCH_CRC");
        uint srcCrc = BitConverter.ToUInt32(patch, n - 12);
        uint dstCrc = BitConverter.ToUInt32(patch, n - 8);
        uint have = Crc32(src, src.Length);
        if (have != srcCrc) throw new Exception("SOURCE_CRC " + have.ToString("X8") + " " + srcCrc.ToString("X8"));
        int o = 4;
        Dec(patch, ref o);
        long dstSize = Dec(patch, ref o);
        long meta = Dec(patch, ref o);
        o += (int)meta;
        byte[] dst = new byte[dstSize];
        int op = 0, sro = 0, tro = 0, end = n - 12;
        while (o < end)
        {
            long d = Dec(patch, ref o);
            int len = (int)(d >> 2) + 1;
            switch ((int)(d & 3))
            {
                case 0: Buffer.BlockCopy(src, op, dst, op, len); op += len; break;
                case 1: Buffer.BlockCopy(patch, o, dst, op, len); o += len; op += len; break;
                case 2:
                {
                    long x = Dec(patch, ref o);
                    sro += (int)(((x & 1) != 0 ? -1 : 1) * (x >> 1));
                    Buffer.BlockCopy(src, sro, dst, op, len); sro += len; op += len; break;
                }
                default:
                {
                    long x = Dec(patch, ref o);
                    tro += (int)(((x & 1) != 0 ? -1 : 1) * (x >> 1));
                    for (int k = 0; k < len; k++) dst[op++] = dst[tro++];
                    break;
                }
            }
        }
        if (Crc32(dst, dst.Length) != dstCrc) throw new Exception("TARGET_CRC");
        return dst;
    }
}
'@

if (-not $Rom) {
    Add-Type -AssemblyName System.Windows.Forms
    $dlg = New-Object System.Windows.Forms.OpenFileDialog
    $dlg.Title = "Elige tu ROM de Rune Factory 2 (USA)"
    $dlg.Filter = "ROM de Nintendo DS (*.nds)|*.nds|Todos los archivos (*.*)|*.*"
    if ($dlg.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { Write-Host "Cancelado."; exit 1 }
    $Rom = $dlg.FileName
}
$Rom = (Resolve-Path -LiteralPath $Rom).Path
if (-not $Salida) { $Salida = Join-Path (Split-Path -Parent $Rom) "Rune Factory 2 (ES).nds" }

Write-Host "ROM:    $Rom"
Write-Host "Parche: $Parche"
Write-Host "Aplicando el parche (unos segundos)..."
try {
    $out = [Bps]::Apply([System.IO.File]::ReadAllBytes($Rom), [System.IO.File]::ReadAllBytes($Parche))
} catch {
    $m = $_.Exception.InnerException
    if (-not $m) { $m = $_.Exception }
    $m = $m.Message
    if ($m -like "SOURCE_CRC*") {
        $p = $m.Split(" ")
        Write-Host ""
        Write-Host "Esta ROM no es la que espera el parche (CRC32 $($p[1]); se esperaba $($p[2]))." -ForegroundColor Red
        Write-Host "Necesitas Rune Factory 2: A Fantasy Harvest Moon, versión USA, sin recortar ni modificar."
    } elseif ($m -eq "PATCH_CRC" -or $m -eq "NO_BPS") {
        Write-Host "El archivo del parche está dañado o no es un parche BPS: vuelve a descargarlo." -ForegroundColor Red
    } else {
        Write-Host "No se pudo aplicar el parche: $m" -ForegroundColor Red
    }
    exit 1
}
[System.IO.File]::WriteAllBytes($Salida, $out)
Write-Host ""
Write-Host "Listo: $Salida" -ForegroundColor Green
Write-Host "Ábrela con un emulador de DS (melonDS, DeSmuME) o cópiala a tu flashcart."
