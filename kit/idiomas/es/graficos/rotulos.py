"""Rótulos dibujados como imagen, traducidos al español (los aplica tools/graficos/rotulos.py).

Cada entrada describe un gráfico del juego (res/obj/<name>):
    kind     "bg" (NCGR+NSCR) o "cell" (sprites NCGR+NCER; `cells` elige las celdas)
    core     índices de color del relleno de las letras (para encontrar las palabras)
    fill     índice con que se dibuja la letra nueva; outline: índice del contorno (o None)
    core_h   altura del núcleo de una mayúscula; gap: columnas entre letras
    labels   palabras detectadas, en orden de lectura: (inglés, español[, opciones])
             - inglés: la palabra original (sus letras se usan como fuente; "" = no usar)
             - español: el texto nuevo (None = no tocar esa palabra)
             - opciones: box (caja a borrar/usar), area (x0, x1) disponible, align
             Con varios lienzos (celdas), labels es una lista por lienzo.
    font / export_font: compartir letras cosechadas entre gráficos del mismo estilo.
"""

# Fuente de los rótulos del menú de campamento: blanco (15) con contorno oscuro (1).
CAMP = dict(kind="bg", core={15}, fill=15, outline=1, core_h=9, gap=3)

# Botones: letra 15 con sombra 1; el fondo del botón tiene franjas (se borra por filas).
BTN = dict(kind="cell", core={15}, fill=15, shadow=1, core_h=9, gap=1, bg="row", compact_accents=True,
           area=(4, 2, 46, 13), word_gap=4)

# Categorías de objeto: tinta única 15 (sin contorno), letras de trazo fino de 9 px.
CAT = dict(kind="cell", core={15}, fill=15, core_h=9, gap=1, compact_accents=True, font="cat",
           export_font="cat", min_h=4)

# Etiquetas de los menús del campo (rf2NcgFieldSystem.bcg): como los botones, más bajas.
FIELD = dict(kind="sheet", width=4, core={15}, fill=15, shadow=1, core_h=7, gap=1, bg="row",
             compact_accents=True, min_h=4)

SPECS = [
    # ------------------------------------------------------------ menú de campamento
    dict(CAMP, name="win_cbottom02_00", export_font="camp", labels=[
        ("SKILL", "HABILIDADES"),
        ("WEAPONS", "ARMAS", {"area": (12, 89)}), ("", None),
        ("MAGIC", "MAGIA", {"area": (136, 209)}), ("", None),
        ("FARMING", "CULTIVO", {"area": (12, 89)}), ("", None),
        ("LOGGING", "TALA", {"area": (136, 209)}), ("", None),
        ("MINING", "MINERÍA", {"area": (12, 89)}), ("", None),
        ("FISHING", "PESCA", {"area": (136, 209)}), ("", None),
        ("PHARMACY", "FARMACIA", {"area": (12, 89)}), ("", None),
        ("FORGING", "FORJA", {"area": (136, 209)}), ("", None),
        # ACCESSORIES y su LV salen como una sola palabra: se borra solo la parte izquierda
        ("", "ACCESORIOS", {"box": (17, 140, 91, 151), "area": (12, 89)}),
        ("COOKING", "COCINA", {"area": (136, 209)}), ("", None),
        ("CAMPING", "ACAMPADA", {"area": (12, 89)}), ("", None),
        ("COMMUNICATION", "AMISTAD", {"area": (136, 209)}), ("", None),
    ]),
    # Panel de estado (pantalla superior del campamento). Letras sobre el panel: al borrar
    # se pone el color del panel (4 a la izquierda, 5 a la derecha). Sin sitio para tildes.
    dict(kind="bg", name="win_ctop01", map="win_ctop01_02", core={15}, fill=15, outline=1, core_h=9, gap=2,
         labels=[
             ("ATTACK", "ATAQUE", {"bg": 5, "area": (142, 189)}), ("", None), ("", None),
             ("DEFENSE", "DEFENSA", {"bg": 5, "area": (142, 189)}),
             ("MGC", "AT. MAG.", {"box": (144, 35, 185, 46), "bg": 5, "area": (142, 189)}), ("ATK", None),
             ("NEXT", "SIG.", {"bg": 4, "area": (13, 50)}),
             ("MGC", "DEF. MAG.", {"box": (144, 48, 185, 59), "bg": 5, "area": (142, 189)}), ("DEF", None),
             ("", None), ("", None),
             ("STRENGTH", "FUERZA", {"bg": 5, "area": (142, 189)}),
             ("", None), ("", None),
             ("VITALITY", "VITAL.", {"bg": 5, "area": (142, 189)}),
             ("MONEY", "DINERO", {"bg": 4, "area": (11, 50)}),
             ("", None), ("", None),
         ]),
    # Cabecera de la mochila (sprite).
    dict(kind="cell", name="font_ruckheader", core={15}, fill=15, outline=1, core_h=9, gap=2, core_w=7,
         labels=[("BACKPACK", "MOCHILA")]),
    dict(CAMP, name="win_cbottom01_00", font="camp", labels=[
        ("EQUIPPED", "EQUIPO"),
        ("HELD", "EN MANO", {"area": (6, 70)}),
        ("R", "MANO DER.", {"box": (12, 81, 60, 94), "area": (6, 70)}), ("HAND", None),
        ("L", "MANO IZQ.", {"box": (12, 109, 60, 122), "area": (6, 66)}), ("HAND", None),
        ("", "RÚNICA", {"area": (6, 70)}),
        ("", "ACCES.", {"area": (6, 70)}),
    ]),
    dict(CAMP, name="win_cbottom04_00", font="camp", core={15}, labels=[
        ("NAME", "NOMBRE", {"area": (24, 136)}),
        ("FRIEND", "AMISTAD", {"area": (136, 186)}),
        ("LOVE", "AMOR", {"area": (188, 244)}),
    ]),
    dict(CAMP, name="win_cbottom05_00", font="camp", labels=[
        ("PLOT", "OBJETOS CLAVE", {"box": (100, 20, 156, 32), "area": (40, 216)}), ("ITEMS", None),
    ]),
    dict(CAMP, name="win_cbottom06_00", font="camp", labels=[
        ("SETTINGS", "AJUSTES"),
        ("DISPLAY", "CASILLA DE OBJETIVO", {"box": (38, 48, 137, 59), "area": (14, 152)}), ("TARGET", None), ("BOX", None),
        ("O", "SÍ", {"box": (161, 48, 181, 59), "area": (150, 194)}), ("N", None),
        ("O", "NO", {"box": (201, 48, 232, 59), "area": (194, 244)}), ("F", None), ("F", None),
        ("", None),
        ("SWITCH", "CAMBIAR BOTONES", {"box": (61, 72, 137, 84), "area": (61, 152)}), ("BUTTONS", None),
        ("O", "SÍ", {"box": (161, 72, 181, 83), "area": (150, 194)}), ("N", None),
        ("O", "NO", {"box": (201, 72, 232, 83), "area": (194, 244)}), ("F", None), ("F", None),
        ("", None),
        ("SWITCH", "CAMBIAR BOTONES", {"box": (61, 95, 137, 108), "area": (61, 152)}), ("BUTTONS", None),
        ("O", "SÍ", {"box": (161, 96, 181, 107), "area": (150, 194)}), ("N", None),
        ("O", "NO", {"box": (201, 96, 232, 107), "area": (194, 244)}), ("F", None), ("F", None),
    ]),

    # ------------------------------------------------------------ botones (sprites)
    # Letra con trazo 15 y sombra 1 desplazada; fondo del botón en franjas: se borra por filas.
    dict(BTN, name="btnA_editlist", export_font="btn", labels=[
        [("DELETE", "BORRAR", {"area": (5, 45)})], [("DELETE", "BORRAR", {"area": (5, 45)})],
        [("ADD", "AÑADIR", {"area": (5, 45)})], [("ADD", "AÑADIR", {"area": (5, 45)})],
        [("EDIT", "EDITAR", {"area": (5, 45)})], [("EDIT", "EDITAR", {"area": (5, 45)})],
    ]),
    dict(BTN, name="btnA_seek_wait", font="btn", export_font="btn", labels=[
        [("SEARCH", "BUSCAR", {"area": (5, 45)})], [("SEARCH", "BUSCAR", {"area": (5, 45)})],
        [("WAIT", "ESPERA", {"area": (5, 45)})], [("WAIT", "ESPERA", {"area": (5, 45)})],
    ]),
    dict(BTN, name="btnA_ok_cansel", font="btn", export_font="btn", labels=[
        [("O", None), ("K", None)], [("O", None), ("K", None)],
        [("CANCEL", "ANULAR", {"area": (5, 45)})], [("CANCEL", "ANULAR", {"area": (5, 45)})],
    ]),
    dict(BTN, name="btnA_yes_no", font="btn", word_gap=4, labels=[
        [("YES", "SÍ", {"area": (5, 45)})], [("YES", "SÍ", {"area": (5, 45)})],
        [("N", None), ("O", None)], [("N", None), ("O", None)],
    ]),
    # ------------------------------------------------------------ días de la semana (16x8, dibujados a mano)
    dict(kind="cell", name="font_7daus_01", fill=14, bitmap=[
        "XX............XX",
        "X.XX...X..X..X.X",
        "X.X.X.X.X.XXXX.X",
        "X.X.X.X.X.XXXX.X",
        "X.X.X.X.X.X..X.X",
        "X.XX...X..X..X.X",
        "XX............XX",
    ]),
    dict(kind="cell", name="font_7daus_02", fill=15, bitmap=[
        "XX............XX",
        "X.X...X.X.X..X.X",
        "X.X...X.X.XX.X.X",
        "X.X...X.X.X.XX.X",
        "X.X...X.X.X..X.X",
        "X.XXX.XXX.X..X.X",
        "XX............XX",
    ]),
    dict(kind="cell", name="font_7daus_03", fill=15, bitmap=[
        "XX............XX",
        "X.X..X..X..XX..X",
        "X.XXXX.X.X.X.X.X",
        "X.XXXX.XXX.XX..X",
        "X.X..X.X.X.X.X.X",
        "X.X..X.X.X.X.X.X",
        "XX............XX",
    ]),
    dict(kind="cell", name="font_7daus_04", fill=15, bitmap=[
        "XX............XX",
        "X.X..X.XXX.XXX.X",
        "X.XXXX..X..X...X",
        "X.XXXX..X..XX..X",
        "X.X..X..X..X...X",
        "X.X..X.XXX.XXX.X",
        "XX............XX",
    ]),
    dict(kind="cell", name="font_7daus_05", fill=15, bitmap=[
        "XX............XX",
        "X...X.X.X.XXX..X",
        "X...X.X.X.X....X",
        "X...X.X.X.XX...X",
        "X.X.X.X.X.X....X",
        "X..X..XXX.XXX..X",
        "XX............XX",
    ]),
    dict(kind="cell", name="font_7daus_06", fill=15, bitmap=[
        "XX............XX",
        "X.X.X.XXX.XXX..X",
        "X.X.X..X..X....X",
        "X.X.X..X..XX...X",
        "X.X.X..X..X....X",
        "X..X..XXX.XXX..X",
        "XX............XX",
    ]),
    dict(kind="cell", name="font_7daus_07", fill=8, bitmap=[
        "XX............XX",
        "X..XX..X..XX...X",
        "X.X...X.X.X.X..X",
        "X..X..XXX.XX...X",
        "X...X.X.X.X.X..X",
        "X.XX..X.X.XX...X",
        "XX............XX",
    ]),
    # ------------------------------------------------------------ categorías de objetos (sprites 64x16)
    # Una sola tinta (15), trazo de 1 píxel; centradas sobre x = 25 como las originales.
    dict(CAT, name="font_category01", labels=[("VEGETABLE", "VERDURA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category02", labels=[("FRUIT", "FRUTA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category03", labels=[("GRASS", "HIERBA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category04", labels=[("MEDICINE", "MEDICINA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category05", labels=[("COOKING", "COCINA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category06", labels=[("CURIO", "RAREZA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category07", labels=[("SHORTSWORD", "ESP.CORTA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category08", labels=[("SPEAR", "LANZA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category09", labels=[("ROD", "BASTÓN", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category10", labels=[("HAMMER", "MARTILLO", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category11", labels=[("AXE", "HACHA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category12", labels=[("HOE", "AZADA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category13", labels=[("SICKLE", "HOZ", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category14", labels=[("WATERPOT", "REGADERA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category15", labels=[("FISHING ROD", "CAÑA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category16", labels=[("SHIELD", "ESCUDO", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category17", labels=[("ACCESSORY", "ACCESORIO", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category18", labels=[("TOOL", "UTENSILIO", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category19", labels=[("SEED", "SEMILLA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category20", labels=[("MAGIC", "LIB. MAGIA", {"box": (0, 0, 51, 9), "area": (0, 64)}), ("BOOK", None)]),
    dict(CAT, name="font_category21", labels=[("SKILL SEAL", "SELLO", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category22", labels=[("MUSIC BOOK", "MÚSICA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category23", labels=[("FISH", "PESCADO", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category24", labels=[("TRASH", "BASURA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    dict(CAT, name="font_category25", labels=[("PLOT", "OBJ. CLAVE", {"box": (0, 0, 51, 9), "area": (0, 64)}), ("ITEM", None)]),
    dict(CAT, name="font_category26", labels=[("LONGSWORD", "ESP.LARGA", {"box": (0, 0, 51, 9), "area": (0, 64)})]),
    # ------------------------------------------------------------ botones del título
    # Sprites de rf2ObjNcgMTitle.bcg; su disposición la fija el código, se tomó de la OAM
    # de un savestate de la pantalla de título: (x, y, ancho, alto, tile en unidades de 4).
    # Faltan letras (P, R, D, V) en la fuente original: se dibujan con una fuente de Windows
    # y el mismo sombreado (relleno claro con antialias y halo oscuro). El .bcg tiene dos
    # copias del dibujo (la segunda, 0x27 unidades después).
    dict(kind="oam", name="rf2ObjNcgMTitle", unit=4, shifts=[0, 0x27], groups=[
        dict(pieces=[(72, 64, 64, 32, 0x2), (136, 64, 32, 32, 0xa), (168, 64, 16, 32, 0xe)],
             lines=[dict(text="NUEVA PARTIDA")]),
        dict(pieces=[(72, 104, 64, 32, 0x10), (136, 104, 32, 32, 0x18), (168, 104, 16, 32, 0x1c)],
             lines=[dict(text="CONTINUAR")]),
        dict(pieces=[(56, 144, 32, 16, 0x25), (88, 144, 32, 16, 0x27), (120, 144, 32, 16, 0x21),
                     (152, 144, 32, 16, 0x23), (184, 144, 16, 16, 0x20), (112, 160, 32, 8, 0x1e),
                     (144, 160, 8, 8, 0x1f)],
             lines=[dict(text="Conexión Wi-Fi de Nintendo", face="Arial", cap_h=8, max_w=144,
                         style="thin", center=(72, 6.5)),
                    dict(text="AJUSTES", face="Verdana", cap_h=8, max_w=44, style="outline",
                         center=(76, 17.5))]),
    ]),
    # ------------------------------------------------------------ fin de partida
    # «TRY AGAIN» dorado sobre negro (fondo de 8 bpp; su paleta está en el .bcl).
    dict(kind="bg", name="tryagain", palette="rf2BgxNclGameOver.bcl",
         synth=[dict(box=(56, 87, 203, 107), text="REINTENTAR", max_w=140)]),
    # ------------------------------------------------------------ menús del campo (.bcg)
    # rf2NcgFieldSystem.bcg: sin descripción de sprites; vistos como hojas de 4 tiles de
    # ancho (32 px, el ancho de estos sprites) cada palabra queda entera.
    # Bloque 3: estados alterados. Bloques 17 y 18: acciones con un objeto en la mano
    # (normal y seleccionado). Letra 15 con sombra 1 sobre botón en franjas.
    dict(FIELD, name="rf2NcgFieldSystem", blocks=[3], labels=[[
        ("POISON", "VENENO", {"area": (1, 31)}), ("PRLYZE", "PARAL.", {"area": (2, 30)}),
        ("SEAL", "SELLO", {"area": (2, 30)}), ("FTGUE", "FATIGA", {"area": (2, 30)}),
        ("COLD", "RESFR.", {"area": (2, 30)}), ("FOOD", "INDIG.", {"area": (2, 30)}),
    ]]),
    dict(FIELD, name="rf2NcgFieldSystem", blocks=[17, 18], labels=[[
        ("", None), ("TOSS", "TIRA", {"area": (2, 30)}), ("PUTIN", "METE", {"area": (2, 30)}),
        ("GIVE", "DA", {"area": (2, 30)}), ("USE", "USA", {"area": (2, 30)}), ("", None),
        ("EAT", "COME", {"area": (2, 30)}), ("", None), ("KEEP", "NADA", {"area": (2, 30)}),
    ]] * 2),
    # Botones comunes (rf2ObjNcgStaticData.bcg, bloque 0: dos sprites de 64x32).
    dict(BTN, kind="sheet", width=8, name="rf2ObjNcgStaticData", blocks=[0], area=None, labels=[[
        ("SAVE", "GUARDAR", {"area": (4, 46)}), ("RESET", "REINIC.", {"area": (4, 46)}),
    ]]),
    # Tienda (rf2ObjNcgMShopMenu.bcg): bloque 0 = SÍ/NO (estilo botón), bloque 5 = bocadillo
    # PRICE (cada letra, trazo 6, sobre su recuadro 11; recuadros separados por blanco 15).
    dict(BTN, kind="sheet", width=8, name="rf2ObjNcgMShopMenu", blocks=[0], area=None, labels=[[
        ("YES", "SÍ", {"area": (4, 46)}), ("N", None), ("O", None),
    ]]),
    dict(kind="sheet", width=8, name="rf2ObjNcgMShopMenu", blocks=[5], core={6}, fill=6, cell_bg=11,
         core_h=9, gap=1, bg=15, min_h=4, erase={6, 11}, word_gap=2,
         labels=[[("PRICE", "PRECIO", {"area": (8, 52)})]]),
    # Registro del nombre (rf2ObjNcgNameEntry.bcg, bloque 1: botones de 64x32). Los botones
    # de modo de escritura (かな, カナ, A/1) se dejan como están.
    dict(BTN, kind="sheet", width=8, name="rf2ObjNcgNameEntry", blocks=[1], area=None, labels=[[
        ("", None), ("", None), ("", None), ("", None), ("", None),
        ("DELETE", "BORRAR", {"area": (4, 46)}), ("ENTER", "LISTO", {"area": (4, 46)}),
    ]]),
    # Ayuda del registro del nombre (rf2ObjNcgNameEntry2.bcg): «X Y INPUT», «L R SWITCH».
    # Letra 8 con sombra blanca 15 sobre la barra 9, alineada a la derecha.
    dict(kind="sheet", width=8, name="rf2ObjNcgNameEntry2", blocks=[0], area=(0, 62, 60, 94), core={8},
         fill=8, shadow=15, core_h=9, gap=1, bg=9, align="right", min_h=5, labels=[[
             ("INPUT", "INTRO", {"area": (6, 56)}), ("SWITCH", "CAMBIO", {"area": (6, 56)}),
         ]]),
    # Pantalla de partidas guardadas (rf2ObjNcgPlayData.bcg): bloque 4 = SÍ/NO, 5 = OK/ANULAR.
    dict(BTN, kind="sheet", width=8, name="rf2ObjNcgPlayData", blocks=[4, 5], area=None, labels=[
        [("YES", "SÍ", {"area": (4, 46)}), ("N", None), ("O", None)],
        [("O", None), ("K", None), ("CANCEL", "ANULAR", {"area": (4, 46)})],
    ]),
]

# Los mismos botones SÍ/NO y OK/ANULAR (bloques idénticos byte a byte) se repiten en otros
# menús: consejos Wi-Fi, comunicación de monstruos, síntesis, sugoroku y tablón de encargos.
_YES_NO = [[("YES", "SÍ", {"area": (4, 46)}), ("N", None), ("O", None)]]
_OK_CANCEL = [[("O", None), ("K", None), ("CANCEL", "ANULAR", {"area": (4, 46)})]]
for _name, _block, _labels in [
    ("katTipsNcg", 5, _YES_NO), ("katTipsNcg", 6, _OK_CANCEL),
    ("rf2NcgMonsterCommuMain", 13, _YES_NO), ("rf2NcgMonsterCommuMain", 12, _OK_CANCEL),
    ("rf2ObjNcgMainSugoroku", 13, _YES_NO), ("rf2ObjNcgMainSugorokuLobby", 17, _YES_NO),
    ("rf2ObjNcgQuestBoard", 8, _YES_NO), ("rf2ObjNcgQuestBoard", 10, _OK_CANCEL),
    ("rf2ObjNcgMItemSynthesis", 1, _OK_CANCEL),
]:
    SPECS.append(dict(BTN, kind="sheet", width=8, name=_name, blocks=[_block], area=None, labels=_labels))
