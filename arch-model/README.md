# Haus — grobes parametrisches Arbeitsmodell

Ein **parametrisches** Architektur-Grobmodell. Alle Masse stehen in **einer** Datei
(`house.json`); ein Generator baut daraus `house.glb` — das gleiche File läuft in
**Blender** *und* im **WebGL-Viewer**.

```
 house.json  ──►  build_house.py  ──►  house.glb ──┬─►  Blender  (File ▸ Import ▸ glTF 2.0)
 (Masse)          (numpy/pygltflib)                └─►  WebGL    (viewer/, Three.js GLTFLoader)
```

**Der Update-Loop (darum geht's):** Du schickst neue Masse → ich (oder du) änderst
nur `house.json` → `python3 build_house.py` → Blender **und** Viewer bekommen
automatisch dasselbe aktualisierte Modell. Kein Nachmodellieren von Hand.

---

## Dateien

| Datei | Zweck |
|---|---|
| `house.json` | **Einzige Quelle der Wahrheit.** Alle Masse, Räume, Öffnungen. |
| `build_house.py` | Generator: JSON → `house.glb` (+ optionale Vorschau-PNG). |
| `house.glb` | Das fertige Modell. Für Blender und WebGL. Wird neu generiert. |
| `viewer/index.html` | Standalone WebGL-Viewer (Vogelperspektive, Three.js). |
| `preview.png` | Offline-Vorschau aus dem letzten Build. |
| `editor-addon/moebel-palette.js` | Schwebende Möbel-Palette mit Vorschaubildern für den Grundriss-Editor (ein File, keine Abhängigkeiten). |
| `editor-addon/demo.html` | Demo: Palette + Mini-Grundriss zum Reinziehen. |

---

## Neu generieren

```bash
cd arch-model
python3 build_house.py                       # schreibt house.glb
python3 build_house.py --preview preview.png  # zusätzlich eine Vorschau-PNG
```

Einmalig die zwei kleinen Abhängigkeiten:
```bash
pip install pygltflib numpy          # für den Build
pip install matplotlib               # nur für --preview (optional)
```

Der Build gibt einen Report aus (Geschossfläche, Fensterfläche, Höhe) — praktisch,
um gegen bekannte Werte zu kalibrieren (z. B. Plan sagt `B.: 47.0 m²`).

---

## In Blender öffnen

**Empfohlen: mit dem Setup-Skript** – es richtet alles ein, was man sonst von Hand klickt:

1. Blender öffnen → *Datei ▸ Neu ▸ Allgemein*
2. Arbeitsbereich **Scripting** → `blender_setup.py` öffnen → **Skript ausführen** (▶)
   (`house.glb` muss im selben Ordner liegen)

Das Skript macht:
- **Sammlungen pro Stockwerk** (Dach, OG3 … UG, Umgebung) – im Outliner ein-/ausblenden
- **Materialien**: echtes Glas, Holzmaserung (Theken, Balken, Türen), Metall-Handlauf,
  Beton-Decken, weisse Modellwände, matte Raumfarben
- **Modellsockel**, Sonne + Himmel, ruhiger heller Hintergrund
- **Kameras**: `Axo` (Axonometrie), `Perspektive` (von Südwesten), `Grundriss` (von oben,
  Norden oben) – jeweils exakt aufs Modell eingepasst
- **Kantenlinien** beim Rendern (Freestyle), Viewport mit Kavität + Umrissen

Rendern ohne Oberfläche:
```bash
blender -b --python blender_setup.py -- --render haus.png
blender -b --python blender_setup.py -- --render schnitt.png --hide Dach,OG3,OG2,OG1 --camera Perspektive
blender -b --python blender_setup.py -- --render eg.png --hide Dach,OG3,OG2,OG1 --camera Grundriss
blender -b --python blender_setup.py -- --engine cycles --samples 128 --render haus.png
blender -b --python blender_setup.py -- --save haus.blend
```

Ohne Skript geht auch `Datei ▸ Import ▸ glTF 2.0` → `house.glb` (Meter, Z oben, Norden = +Y).

![Blender-Render](render_blender_axo.png)

## WebGL-Viewer starten

Ein lokaler Server ist nötig (ein `.glb` lädt nicht über `file://`). Am einfachsten:

```bash
python3 arch-model/serve.py        # startet im richtigen Ordner, öffnet den Browser
# -> http://localhost:8000/viewer/   (anderer Port: python3 arch-model/serve.py 8080)
```

Von Hand geht auch – wichtig ist, den Server **im Ordner `arch-model`** zu starten,
sonst gibt `/viewer/` einen 404:

```bash
cd arch-model
python3 -m http.server 8000
```

**Steuerung:** Ziehen = drehen · Scroll = zoomen · Rechts-Ziehen = schieben
`R` Dach · `G` Hülle · `F` neu einpassen · `T` Draufsicht.
Bauteile rechts einzeln ein-/ausblenden.

Der Viewer lädt Three.js (0.160.0) per CDN.

### Teilbarer Viewer (GLB eingebettet, ein File)

Für einen Viewer, der ohne Server/Dateien überall läuft (z. B. als Link):

```bash
python3 build_house.py --artifact viewer_standalone.html
```

Erzeugt aus `viewer/standalone.template.html` + `house.glb` eine self-contained
HTML-Seite (GLB als data-URI eingebettet). Diese Variante hat zusätzlich feste
**Ansichten** (`1`–`6`: Front / Hinten / Links / Rechts / Oben / ISO) und einen
**`U` = UI aus**-Modus für saubere Markup-Screenshots.

Jedes **Stockwerk** (Dach, OG3 … UG, Umgebung) lässt sich einzeln ein- und
ausblenden. Mit **„Einzeln“** zeigt ein Tipp nur dieses Stockwerk, **„Alle zeigen“**
holt alles zurück. Die Fenster sind aufklappbar; am Handy starten sie zugeklappt.

Im GLB ist das Modell als Baum **Stockwerk → Bauteil** aufgebaut (z. B. `EG/Shell`),
in Blender erscheinen die Etagen also als eigene Gruppen im Outliner.

**Möbel & Objekte**: schwebendes Fenster mit allen Objekten (Bar, Backbar, DJ-Booth,
Küchen, Waschmaschine, Tumbler, WC/Bad, Stützen, Wendeltreppe) nach Stockwerk, mit Suche.
Antippen → Objekt leuchtet blau, Kamera fährt hin, Masse B × T × H werden angezeigt;
Auge = einzeln aus-/einblenden. Im 3D ein Objekt antippen wählt es ebenfalls aus,
`Esc` hebt die Auswahl auf. Am Desktop lässt sich das Fenster an der Titelleiste
verschieben (Position wird gemerkt), am Handy öffnet es als Leiste von unten.
Jedes Objekt ist dafür im GLB ein eigenes Teil (`EG/Features#bar_arm`).
Jede Zeile zeigt ein kleines Vorschaubild, das beim Laden aus dem echten
Modellteil gerendert wird (Südost-Ansicht, eigener kleiner WebGL-Renderer).

Bauteile im GLB: Türen mit Türblatt (offen zur Raumseite), Fenster mit Glas,
Rahmen, Sprossen und Fensterbank, Wendeltreppe mit Spindel, Handlauf und
Stäben, Theken (`"style": "counter"`) mit Holzplatte auf dunklem Korpus.
Die 2D-Pläne (`--plan`) sind im Stil eines Architekturplans gezeichnet:
geschnittene Wände schwarz, Türaufschläge, Fenster, m² pro Raum,
Sanitärsymbole, Massketten, Massstab und Plankopf.

---

## Möbel-Palette für den Grundriss-Editor

`editor-addon/moebel-palette.js` ist ein schwebendes Fenster für einen beliebigen
Web-Editor (ein File, keine Abhängigkeiten, Shadow DOM: beisst sich nicht mit dem Editor-CSS).

- 29 Möbel/Objekte in Kategorien (Bar, Küche, Wohnen, Büro, Bad, Technik, Bau) plus
  **Projekt**: die echten Objekte aus `house.json` (Bar, Backbar, DJ-Booth, Küchen, Waschmaschine …)
  über `itemsFromHouse(house)`.
- Vorschaubilder umschaltbar **3D** (Iso) / **Plan** (Draufsicht-Symbol).
- Gewähltes Objekt: **Breite/Tiefe/Höhe anpassen** (5-cm-Schritte, wird pro Objekt gemerkt, Punkt
  auf der Kachel = angepasst, „Standard“ setzt zurück), **⟳ 90° drehen** (Taste R), **★ Favorit**.
- Chips **★ Favoriten** und **Zuletzt** (die letzten 8) erscheinen automatisch.
- Klick = wählen (Werkzeug scharf), Kachel in den Plan ziehen = platzieren, mit Live-Vorschau
  über `onDragMove`/`onDragEnd`. Pfeiltasten wandern durch die Kacheln.
- Fenster verschiebbar, einklappbar (Doppelklick auf Titel; eingeklappt zeigt der Titel das
  gewählte Objekt), Position gemerkt; am Handy als Leiste unten.

```html
<script type="module">
  import { createMoebelPalette, itemsFromHouse } from './moebel-palette.js';
  const pal = createMoebelPalette({
    extraItems: itemsFromHouse(house),          // optional, Kategorie "Projekt"
    onPick: item => { /* Fixture-Werkzeug mit item scharf schalten (null = abgewählt) */ },
    onDragMove: (item, x, y) => { /* Vorschau-Rechteck an Bildschirm-px x/y zeichnen */ },
    onDragEnd: (item, dropped) => { /* Vorschau weg */ },
    onDrop: (item, x, y) => { /* px -> Planmeter, item platzieren (5-cm-Raster) */ },
    // theme: 'dark' | 'light'   items: [...] eigener Katalog
  });
  // pal.toggle() · pal.minimize(true) · pal.rotate() · pal.selected · pal.clearSelection()
  // ohne Callbacks: document.addEventListener('moebel:drop' | 'moebel:pick' | 'moebel:dragmove', e => e.detail)
</script>
```

`item = { id, name, cat, w, d, h, rot, parts }` in Metern. Übergeben wird immer die angepasste
Variante: eigene Masse und Drehung sind eingerechnet (`w`/`d` nach der Drehung, `rot` in Grad).
`parts` sind einfache Quader/Zylinder/Kugeln (`y` = Unterkante); daraus zeichnet
`thumbnail(item, {mode})` die Vorschau, und der Editor kann dieselben Teile als 3D-Meshes bauen.
Hilfsfunktionen: `resizeItem`, `rotateItem`, `variant`.

**Demo** (`editor-addon/demo.html`): Mini-Grundriss-Editor mit den echten Stockwerken aus
`house.json` (Räume, Innenwände mit Türen, Wendeltreppe, Stützen, Bestand gelb umrandet).
Platzieren, verschieben (ziehen), drehen (R / ⟳), duplizieren (D / ⧉), löschen (Entf / 🗑),
Rückgängig (Ctrl+Z / ↶), Stockwerk wechseln. Am Handy klappt das Fenster nach dem Wählen ein,
dann in den Plan tippen.
Lokal: `python3 arch-model/serve.py` → `http://localhost:8000/editor-addon/demo.html`.

---

## Konventionen

- **Einheiten:** Meter. **Achsen:** Y = oben; Grundriss in X (Breite) / Z (Tiefe).
- **Nullpunkt:** Südwest-Ecke des Hauses, Boden EG bei `Y = 0`.
- **Geschosse** werden von unten aufsummiert (`EG`, `OG1`, `OG2`, `OG3`).
- **`detail_floor.level_index`** bestimmt, welches Geschoss den detaillierten
  Grundriss bekommt (aktuell `1` = OG1 — das Wohngeschoss aus dem Plan).

### Öffnungen (Türen/Fenster)
Werden ohne CSG erzeugt: eine Wand wird in Pfosten / Brüstung / Sturz zerlegt.
Jede Öffnung: `{ from, to, y0, y1 }` entlang der Wand (`from/to` = Lauflänge,
`y0/y1` = Höhe über Geschossboden).

---

## Stand & was als Nächstes hilft

Rev 1 ist **grob** und bewusst voller markierter Schätzungen
(`"_conf": "estimate"` in `house.json`). Am meisten bringen als Nächstes:

1. **Aussenmasse** des Fussabdrucks (Breite × Tiefe) — aktuell geschätzt, damit
   die Netto-Geschossfläche ~47 m² trifft.
2. **Geschosshöhe** (Boden-zu-Boden) und **Anzahl Geschosse** bestätigen.
3. **Innenwände** des Wohngeschosses: Lage/Länge, Tür­breiten.
4. **Fenster/Türen:** Breite, Brüstungshöhe, Position pro Wand.
5. **Dach:** Firsthöhe, Neigung bzw. Dachform, Überstand.

Schick die Zahlen so grob oder präzise wie du sie hast — jede ersetzt eine
Schätzung, und das Modell wird Schritt für Schritt genauer.
