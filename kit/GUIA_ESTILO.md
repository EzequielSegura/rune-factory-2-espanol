# Guía de traducción al español de Rune Factory 2

## Ficheros

Cada línea de `trabajo/es/textos/*.jsonl` (y `trabajo/es/textos/rf2mc/*.jsonl`, el guion) es un
objeto JSON:

```json
{"i": 26370, "en": "       I do not know who I am\n\n        or where I came from.", "es": ""}
```

- `i`: índice de la cadena en el juego (no se toca).
- `en`: texto original en inglés (no se toca).
- `es`: la traducción. Se rellena; si se deja vacía, el juego mostrará el inglés.

Un fichero debe seguir siendo JSON válido línea a línea (una entrada por línea, comillas
y barras escapadas, saltos de línea como `\n`). Valida siempre con:

```
python herramientas/traduccion/check.py trabajo/es/textos/<fichero>.jsonl
```

## Reglas obligatorias

1. **Marcadores `＠…＠`**: se copian **exactamente** (caracteres de ancho completo
   incluidos) y deben aparecer los mismos, aunque puedes moverlos de sitio. El juego los
   sustituye al mostrar el texto:

   | Marcador | Significado |
   |---|---|
   | `＠カイル＠＠`, `＠アルス＠＠`, `＠アリス＠＠` | nombre del protagonista (Kyle/Aaron/Aria) |
   | `＠アイテム０＠` … `＠アイテム９＠` | nombre de un objeto (en MAYÚSCULAS, p. ej. NABO) |
   | `＠数字０＠` … `＠数字９＠` | un número |
   | `＠マップ０＠` … `＠マップ９＠` | nombre de un lugar |
   | `＠キャラ０＠` … | nombre de un personaje |
   | `＠会話モンスター＠` | nombre del monstruo con el que se habla |
   | `＠牧場＠` | nombre de la granja |

   En inglés a veces va una `S` pegada al marcador de objeto para el plural
   (`＠アイテム３＠S`); en español quita la `S` y reformula si hace falta
   («unos cuantos ＠アイテム３＠», «＠数字０＠ de ＠アイテム０＠»).
2. **Solo caracteres que la fuente tiene**: letras latinas con tildes y diéresis
   (á é í ó ú ü ñ Á É Í Ó Ú Ü Ñ), `¿ ¡ « » … — – ‘ ’ “ ”` y ASCII. Nada de emojis ni
   otros alfabetos (salvo dentro de los marcadores).
3. **Saltos de línea**: las cuadros de diálogo muestran como mucho **4 líneas** de unos
   **240 píxeles** (≈ 38–40 caracteres). Pon los `\n` donde quede natural, imitando el
   original; si una línea no cabe, el generador recoloca el párrafo automáticamente,
   pero no puede añadir más líneas de las que caben. Si la frase española es mucho más
   larga, resume sin perder el sentido.
4. **Espacios iniciales** (textos centrados, como la introducción) y líneas en blanco
   (`\n\n`): se conservan.
5. **Nombres y etiquetas de una línea** (objetos, lugares, monstruos, misiones, menús):
   no pueden ser más anchos que el original o se saldrán del recuadro. Objetos: en
   MAYÚSCULAS como el original y **máximo ~16 caracteres**; abrevia si hace falta
   («SEM. NABO ROSA»). `check.py` avisa cuando un nombre es más ancho que el inglés.

## Estilo

- Español neutro: «tú» en el trato informal y «usted» cuando el original es formal o
  respetuoso; nada de «vosotros» (usa «ustedes»). Evita localismos fuertes.
- Traduce el sentido y el tono (desenfadado, cariñoso, cómico), no palabra por palabra.
  Mantén las muletillas y la personalidad de cada personaje (si alguien habla de forma
  infantil, ruda o muy educada, que se note).
- Signos de apertura `¿` y `¡` siempre. Puntos suspensivos como `...` (igual que el
  original).
- **Nombres propios de personajes**: se mantienen como en la versión inglesa (Kyle,
  Mana, Tanya, Herman, Mist...). Los **nombres de lugares, objetos, monstruos,
  habilidades y misiones** se traducen, y siempre igual: usa el glosario (los ficheros
  ya traducidos `rf2TxtItemName`, `rf2TxtMapName`, `rf2TxtMonsterName`,
  `rf2TxtMonsterCategory`, `rf2TxtQuestName`, `rf2TxtCalendar`).
- Términos fijos: **HP, RP, G y LV se dejan igual** (las pantallas de estado los
  dibujan como imágenes en inglés). Level → nivel, Skill → habilidad, Rune → runa,
  Earthmate → Earthmate (término propio del juego; se explica en el guion),
  A Button → Botón A, Touch Screen → pantalla táctil, stylus → lápiz táctil,
  Save → guardar, Camp Menu → menú de campamento, Rune Ability → habilidad rúnica,
  Request/Quest → encargo.
