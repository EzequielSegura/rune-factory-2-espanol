# Kit de traducción de Rune Factory 2

Con este kit puedes **corregir la traducción al español**, **traducir el juego a otro
idioma** o **cambiar textos e imágenes** de tu copia, y generar un parche para
compartir. No hace falta saber programar para los textos (secciones 1–6).

> Necesitas tu propia copia del juego (USA, CRC32 `75B65AFD`). El kit no contiene el
> juego: los textos en inglés y las imágenes originales se sacan de tu ROM.

## Índice

1. [Requisitos](#1-requisitos)
2. [Primer uso](#2-primer-uso)
3. [Qué hay en el kit](#3-qué-hay-en-el-kit)
4. [Cambiar o corregir textos](#4-cambiar-o-corregir-textos)
5. [Traducir a otro idioma](#5-traducir-a-otro-idioma)
6. [Reglas de los textos (importante)](#6-reglas-de-los-textos-importante)
7. [Imágenes y rótulos dibujados](#7-imágenes-y-rótulos-dibujados)
8. [Compartir tu trabajo](#8-compartir-tu-trabajo)
9. [Problemas frecuentes](#9-problemas-frecuentes)

---

## 1. Requisitos

- **Windows 10 u 11.** (Las herramientas de texto funcionan en cualquier sistema, pero
  los rótulos dibujados usan las fuentes de Windows; `herramientas/rf2tool_src` trae el
  código de `rf2tool` para compilarlo en Linux o macOS.)
- **[Python](https://www.python.org/downloads/) 3.10 o superior**, sin librerías extra.
  Al instalarlo, marca *Add python.exe to PATH*.
- Tu ROM de Rune Factory 2 (USA).
- Un editor de texto que respete UTF-8. Recomendado: [VS Code](https://code.visualstudio.com/).

Todas las órdenes de esta guía se escriben en una consola abierta **dentro de la carpeta
`kit`** (en el Explorador: clic derecho en la carpeta → *Abrir en Terminal*).

## 2. Primer uso

Arrastra tu ROM sobre **`Construir.bat`**, o escribe:

```powershell
python construir.py "C:\ruta\a\tu_rom.nds"
```

La primera vez tarda algo más, porque desempaqueta la ROM. Al terminar tendrás:

| Ruta | Qué es |
|---|---|
| `salida/rf2_es.nds` | la ROM traducida, lista para jugar |
| `salida/rf2_es.bps` | el parche para compartir |
| `trabajo/es/textos/` | **los textos que editas** (inglés y español lado a lado) |
| `trabajo/es/graficos/` | **las imágenes y rótulos que editas** |
| `trabajo/es/informe.txt` | textos rechazados o que no caben |
| `trabajo/original/` | tu ROM desempaquetada (sin tocar) |

Después de cada cambio, repite la misma orden para generar la ROM de nuevo.

## 3. Qué hay en el kit

| Ruta | Contenido |
|---|---|
| `construir.py`, `Construir.bat` | generan la ROM y el parche |
| `idiomas/es/` | la traducción al español **sin** el texto original (para distribuirla) |
| `herramientas/rf2tool.exe` | desempaqueta y reconstruye la ROM |
| `herramientas/traduccion/` | extraer, comprobar y meter textos; crear parches BPS |
| `herramientas/graficos/` | convertir fondos a PNG y traducir rótulos dibujados |
| `GUIA_ESTILO.md`, `GLOSARIO.md` | reglas y términos usados en la traducción al español |

`idiomas/` es lo que se comparte; `trabajo/` es tu copia de trabajo. La primera vez,
`construir.py` crea `trabajo/<idioma>` combinando `idiomas/<idioma>` con tu ROM. Si
quieres volver a empezar desde la traducción del paquete, borra `trabajo/<idioma>`.

## 4. Cambiar o corregir textos

Los textos están en `trabajo/es/textos/`. Cada línea de un `.jsonl` es un texto del
juego:

```json
{"i": 26380, "en": "That's...one way to put it.", "es": "Bueno... es una forma de decirlo."}
```

- `i`: posición del texto en el juego. **No lo toques.**
- `en`: el original en inglés. **No lo toques** (sirve para encontrar cada texto).
- `es`: lo que se verá en el juego. **Esto es lo que se edita.**

| Fichero | Contenido |
|---|---|
| `rf2mc/0000.jsonl` … `0042.jsonl` | guion: todos los diálogos y escenas (en orden) |
| `rf2TxtItemName` / `rf2TxtItemHelp` | nombres y descripciones de objetos |
| `rf2TxtKeyItemHelp` | objetos clave |
| `rf2TxtMapName` | nombres de lugares |
| `rf2TxtMonsterName` / `Category` / `Comment` | monstruos y enciclopedia |
| `rf2TxtQuestName` / `rf2TxtQuestInfo` / `rf2TxtQuestDialog` | encargos del tablón |
| `rf2TxtCalendar` | festividades y cumpleaños |
| `rf2TxtMainMenu` | habilidades y opciones del menú |
| `rf2TxtLoad` | pantalla de cargar/guardar |
| `rf2TxtShop*`, `rf2TxtStorageMenu`, `rf2TxtShipHist` | tiendas, almacén y envíos |
| `rf2TxtLesson*` | clases de la academia |
| `rf2TxtSugoroku*` | minijuego de tablero |
| `rf2TxtWiFi*` | conexión Wi-Fi |
| `rf2TxtNpcName`, `rf2TxtDefaultName` | nombres de personajes y nombre por defecto |

**Para encontrar un texto que viste en el juego**, busca una de sus palabras en toda la
carpeta (en VS Code: Ctrl+Mayús+F), en español o en inglés.

Al terminar, comprueba y genera:

```powershell
python construir.py comprobar
python construir.py "C:\ruta\a\tu_rom.nds"
```

`comprobar` indica el fichero y la línea de cada problema (sección 6). Un texto que
no pase las comprobaciones sale **en inglés** en el juego, así que nunca lo rompe;
consulta `trabajo/es/informe.txt`.

> Un mismo texto inglés repetido en el juego (por ejemplo «Never mind.») aparece **una
> sola vez** y su traducción se aplica a todas sus apariciones.

## 5. Traducir a otro idioma

Elige un código (por ejemplo `fr`) y genera la ROM indicándolo:

```powershell
python construir.py "C:\ruta\a\tu_rom.nds" --idioma fr
```

Como no existe `idiomas/fr`, se crea `trabajo/fr/textos/` con todos los textos sin
traducir. Rellena el campo `"es"` con tu idioma: se llama así por costumbre, pero lo que
escribas es lo que saldrá en el juego. Lo que esté vacío sale en inglés, así que puedes
probar la ROM en cualquier momento.

Para comprobar los textos de otro idioma, añade también `--idioma`:
`python construir.py comprobar --idioma fr`.

Consejos:

- Empieza por los **nombres** (`rf2TxtItemName`, `rf2TxtMapName`,
  `rf2TxtMonsterCategory`, `rf2TxtQuestName`, `rf2TxtCalendar`): el resto de textos
  los mencionan y deben coincidir.
- `GUIA_ESTILO.md` y `GLOSARIO.md` son las reglas y términos del español: adáptalos a
  tu idioma para mantener la coherencia.
- Si trabajáis varias personas, repartíos ficheros o bloques `rf2mc/NNNN.jsonl` enteros
  (500 textos seguidos del guion cada uno).
- Para incorporar traducciones escritas aparte (líneas `{"i": …, "es": …}`):
  `python herramientas\traduccion\merge.py trabajo\fr\textos\rf2mc\0003.jsonl parte.jsonl`.
- La fuente del juego **solo tiene alfabeto latino**. Idiomas con otros alfabetos
  (ruso, griego…) necesitarían una fuente nueva, que este kit no cubre.
- Los rótulos dibujados (sección 7) se definen aparte; copia
  `trabajo/es/graficos/rotulos.py` a `trabajo/fr/graficos/` y cambia las palabras.

## 6. Reglas de los textos (importante)

### Marcadores `＠…＠`

Algunos textos llevan marcadores que el juego sustituye al mostrarlos:

| Marcador | Se convierte en |
|---|---|
| `＠カイル＠＠`, `＠アルス＠＠`, `＠アリス＠＠` | nombre del protagonista |
| `＠アイテム０＠` … `＠アイテム９＠` | nombre de un objeto |
| `＠数字０＠` … `＠数字９＠` | un número |
| `＠マップ０＠` … | nombre de un lugar |
| `＠キャラ０＠` … | nombre de un personaje |
| `＠モンスター０＠` … | nombre de un monstruo |
| `＠会話モンスター＠` | el monstruo con el que hablas |
| `＠牧場＠` | nombre de tu granja |

- Cópialos **exactamente** (son caracteres de ancho completo: copia y pega) y no quites
  ni añadas ninguno. Sí puedes moverlos de sitio.
- Si no coinciden con el original, `comprobar` da **ERROR** y el texto saldrá en inglés.

### Caracteres permitidos

La fuente tiene el alfabeto latino completo: letras con tilde y diéresis, `ñ ç ß`,
`¿ ¡ « » … — – ‘ ’ “ ”` y los signos habituales. Cualquier otro carácter (emojis, otros
alfabetos, flechas…) da **ERROR**. Un salto de línea se escribe `\n` dentro de las
comillas; nunca `\\n`.

### Espacio disponible

- **Diálogos**: hasta **4 líneas** de unos **230 píxeles** (≈ 36–38 letras). Los saltos
  `\n` los pones tú, pero si una línea no cabe el generador **recoloca el párrafo**
  solo. Lo que no puede es añadir líneas: si hacen falta más de 4, da **AVISO**.
- **Nombres de objetos**: una línea de ~128 píxeles (≈ 16 mayúsculas). Abrevia si hace
  falta («SEM. NABO ROSA»).
- **Otros nombres y etiquetas**: no mucho más anchos que el original; `comprobar` avisa.

```
ERROR rf2TxtLoad.jsonl:3: marcadores [...] != [...]
AVISO 0039.jsonl:58: 5 líneas tras recolocar (máx. 4): '...'
1000/1000 traducidas, 1 errores, 1 avisos
```

## 7. Imágenes y rótulos dibujados

### Fondos (logos, pantalla de título…)

Las pantallas fijas se editan como PNG en `trabajo/<idioma>/graficos/`. Cada PNG
sustituye al fondo del juego con el mismo nombre.

1. Exporta el original:

   ```powershell
   python herramientas\graficos\nitro.py export trabajo\original\files\res\obj\natsume_logo trabajo\es\graficos\natsume_logo.png
   ```

2. Edítalo con cualquier programa (Paint, GIMP…) **sin cambiar el tamaño** (256×256; en
   pantalla se ve la parte de arriba, 256×192) y guárdalo como PNG.
3. Genera la ROM. Los bloques de 8×8 que no cambiaste se conservan exactamente; los
   colores nuevos se añaden a la paleta (el DS admite 16 paletas de 15 colores).

Fondos del arranque: `natsume_logo`, `mmv_logo`, `has_logo`, `n_logo`, `op_text01`
(aviso de licencia), `rune2_logoA/B` y `rune2_titleA01…B02` (título).

Para escribir texto sobre un PNG:

```powershell
# con la letra del juego (fila 152, color 31216B, centrado)
python herramientas\graficos\texto.py entrada.png salida.png trabajo\original\files\res\obj\rf2Font.NFTR 152 31216B "Mi texto"
# con una fuente de Windows y los tonos de la imagen (ver la ayuda del script)
python herramientas\graficos\texto_gdi.py entrada.png salida.png --borrar 50:140 --linea "Mi texto|63|11|Arial"
```

### Rótulos dibujados (menús, botones, cabeceras)

Muchos textos de los menús son imágenes (EQUIPPED, OK/CANCEL, categorías, días…). No
se editan a mano: se describen en `trabajo/<idioma>/graficos/rotulos.py` (lista
`SPECS`, comentada, con un ejemplo de cada tipo). Al generar la ROM, las herramientas
encuentran cada palabra inglesa, recortan sus letras para usar **la misma letra, color y
contorno**, la borran y escriben la nueva. Las letras que no existen en el original
(Ñ, tildes, J…) salen de un alfabeto de reserva dibujado en el mismo estilo, y los
rótulos grandes (título) se dibujan con fuentes de Windows con el sombreado del juego.

```powershell
# qué colores y palabras tiene un gráfico (bg = fondo, cell = sprites)
python herramientas\graficos\rotulos.py inspect trabajo\original\files\res\obj win_cbottom02_00 bg
# ver el resultado sin generar la ROM (PNG original y traducido en trabajo\previa)
python herramientas\graficos\previa.py trabajo\original trabajo\es\graficos trabajo\previa win_cbottom02_00
```

`hoja.py` muestra las hojas de sprites de los menús `.bcg` (tienda, guardar…) y
`sprites.py export` las celdas de un sprite. Si un rótulo nuevo no cabe, la herramienta
estrecha el espacio entre letras y, si aun así no cabe, avisa sin tocar el gráfico.

## 8. Compartir tu trabajo

- **Para jugadores**: comparte `salida/rf2_<idioma>.bps`. Se aplica a la ROM USA con
  `Aplicar_parche.bat`, Rom Patcher JS o Floating IPS.
- **Para otros traductores**: ejecuta

  ```powershell
  python construir.py exportar               # o: exportar --idioma fr
  ```

  y comparte el kit con la carpeta `idiomas/<idioma>` actualizada. Esa carpeta solo
  guarda tus traducciones (sin el texto inglés) y, de las imágenes, solo los píxeles que
  cambiaste.
- **No compartas** ROMs, la carpeta `trabajo/` ni `salida/*.nds`: contienen el juego.

## 9. Problemas frecuentes

| Problema | Solución |
|---|---|
| «La ROM tiene CRC32 …; se esperaba 75B65AFD» | Tu ROM no es la USA original sin modificar. |
| «python» no se reconoce | Instala Python marcando *Add python.exe to PATH*, o usa `py` en lugar de `python`. |
| ERROR «marcadores distintos» | Copia los `＠…＠` exactamente del inglés, sin añadir ni quitar. |
| ERROR «caracteres que la fuente no tiene» | Quita emojis, flechas u otros alfabetos. |
| ERROR «barra invertida» | Has escrito `\\n` en vez de `\n`. |
| ERROR «JSON no válido» | Comillas sin escapar (`\"` dentro del texto), una línea partida o una coma de más. Cada entrada ocupa una sola línea. |
| AVISO «N líneas tras recolocar» | El texto no cabe en el cuadro: acórtalo. |
| Un texto sale en inglés | Está vacío o fue rechazado: búscalo en `trabajo/<idioma>/informe.txt`. |
| «no hay un fondo … se ignora» | El PNG no se llama como ningún fondo del juego. |
| Quiero volver a la traducción del paquete | Borra `trabajo/<idioma>` y genera de nuevo (perderás tus cambios: expórtalos antes). |
