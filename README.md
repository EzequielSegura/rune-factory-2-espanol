# Rune Factory 2 en español — Traducción y parche al español (Nintendo DS)

**Rune Factory 2 en español**: traducción completa al español de **Rune Factory 2: A
Fantasy Harvest Moon** para **Nintendo DS (NDS)**, hecha por fans. Incluye el **parche
en español** (`.bps`) para tu ROM de la versión USA, un aplicador para Windows y el kit
de traducción para corregirla o traducir Rune Factory 2 a otros idiomas.

*Rune Factory 2 Spanish translation patch (fan translation) for Nintendo DS.*

> **Este paquete no incluye el juego.** Necesitas tu propia copia (volcado de tu
> cartucho). Comparte solo este paquete o el parche `.bps`, nunca ROMs.

## Qué hay aquí

| Carpeta / archivo | Para qué |
|---|---|
| `Aplicar_parche.bat` | **Para jugar**: convierte tu ROM en la versión en español |
| `parche/rf2_es.bps` | el parche (también sirve con Rom Patcher JS o Floating IPS) |
| `kit/` | **para traductores**: herramientas, la traducción editable y la guía (`kit/GUIA.md`) |

## Cómo jugar Rune Factory 2 en español

1. Comprueba que tu ROM es la correcta:

   | Dato | Valor |
   |---|---|
   | Juego | Rune Factory 2: A Fantasy Harvest Moon (USA), código `A6NE` |
   | Tamaño | 134 217 728 bytes (128 MiB) |
   | CRC32 | `75B65AFD` |
   | SHA-1 | `19dd24a88e6adbc998e317851835196439642db6` |

   No hace falta comprobarlo a mano: el parche lo verifica y avisa si no coincide.
2. Aplica el parche con **una** de estas opciones:
   - **Windows**: arrastra tu ROM sobre `Aplicar_parche.bat` (o haz doble clic y
     elígela). Se crea `Rune Factory 2 (ES).nds` junto a tu ROM. No necesitas instalar
     nada.
   - **Cualquier sistema**: abre [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/)
     en el navegador, elige tu ROM y `parche/rf2_es.bps`, y pulsa *Aplicar*.
   - **Floating IPS (Flips)**: *Apply Patch* → `rf2_es.bps` → tu ROM.
3. Juega la ROM resultante en un emulador de DS (melonDS, DeSmuME) o en una flashcart.

Las partidas guardadas son compatibles con las de la versión en inglés: puedes seguir
tu partida.

## Qué está traducido al español

- **Todo el texto del juego**: diálogos y escenas, objetos y descripciones, monstruos,
  encargos, tiendas, menús, calendario, clases, minijuego de tablero y Wi-Fi.
- **Los rótulos dibujados más visibles**: pantalla de título, aviso de licencia, menú
  de campamento y estadísticas, botones (SÍ/ANULAR, GUARDAR...), categorías de objetos,
  días de la semana, estados alterados, acciones con objetos, tienda (PRECIO), registro
  del nombre y fin de partida.

Siguen en inglés algunos rótulos dibujados de pantallas secundarias (cabecera BACKPACK
de la tienda y el almacén, historial de envíos, tablón de encargos, ficha de cultivos,
menús Wi-Fi, «YR» del reloj, MISS!) y la caligrafía de la segunda pantalla de fin de
partida.

Además de la traducción, el logotipo de Natsume del arranque aparece tachado y su
nombre, tachado en el aviso de copyright del título.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| «Esta ROM no es la que espera el parche» | Tu ROM no es la USA original sin modificar (otra región, recortada o ya parcheada). |
| Windows bloquea `Aplicar_parche.bat` | Clic derecho en el archivo → Propiedades → *Desbloquear*, o usa Rom Patcher JS. |
| Algún texto sale en inglés | Es uno de los rótulos dibujados que faltan (lista de arriba). |

## Corregir la traducción o traducir a otro idioma

Abre **`kit/GUIA.md`**. En resumen: instala Python, arrastra tu ROM sobre
`kit/Construir.bat` y edita los textos en `kit/trabajo/es/textos/`. Las herramientas
comprueban por ti que cada texto quepa en pantalla y conserve sus marcadores.

## Aviso

Rune Factory 2 pertenece a sus titulares (Marvelous / Neverland). Esta es una
traducción de fans sin ánimo de lucro, sin relación con ellos ni con el distribuidor.
El paquete no contiene el juego ni su texto original: el kit reconstruye todo a partir
de la copia de cada usuario.

## Palabras clave

Rune Factory 2 en español · Rune Factory 2 español · Rune Factory 2 traducido al
español · traducción Rune Factory 2 · parche español Rune Factory 2 · Rune Factory 2 A
Fantasy Harvest Moon español · Rune Factory 2 NDS español · Rune Factory 2 Nintendo DS
en español · Rune Factory 2 castellano · Rune Factory 2 parche de traducción ·
Rune Factory 2 ROM español · traducción de fans · Harvest Moon DS español ·
Rune Factory 2 Spanish translation · Rune Factory 2 Spanish patch
