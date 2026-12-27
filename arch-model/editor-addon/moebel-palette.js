/*
 * Moebel-Palette — schwebendes Fenster mit Vorschaubildern fuer einen Grundriss-Editor.
 * Keine Abhaengigkeiten. Eigenes Shadow DOM, damit sich nichts mit dem Editor-CSS beisst.
 *
 *   import { createMoebelPalette, itemsFromHouse } from './moebel-palette.js';
 *   const pal = createMoebelPalette({
 *     extraItems: itemsFromHouse(houseJson),  // optional: eigene Objekte aus house.json (Kategorie "Projekt")
 *     onPick(item)              { ... },   // Kachel angeklickt (item = null: Auswahl aufgehoben)
 *     onDragMove(item, x, y)    { ... },   // waehrend dem Ziehen ausserhalb des Fensters (fuer eine Live-Vorschau)
 *     onDragEnd(item, dropped)  { ... },   // Ziehen beendet (dropped = false: abgebrochen, Vorschau weg)
 *     onDrop(item, x, y, ev)    { ... },   // Kachel aus dem Fenster gezogen und losgelassen (Bildschirm-px)
 *   });
 *   // alternativ: document.addEventListener('moebel:pick' | 'moebel:drop' | 'moebel:dragmove', e => e.detail)
 *
 * item = { id, name, cat, w, d, h, rot, parts }   Masse in Metern: w = Breite (x), d = Tiefe (z), h = Hoehe.
 * Uebergeben wird immer die angepasste Variante: eigene Masse (B/T/H im Fenster) und Drehung rot (0/90/180/270,
 * im Uhrzeigersinn von oben) sind schon eingerechnet; w/d sind die Masse nach der Drehung, parts ebenso.
 * Teile: {t:'b', x,y,z, w,d,h, c}  Quader     (x,z = hintere linke Ecke, y = Unterkante)
 *        {t:'c', x,y,z, r,h, c}    Zylinder   (x,z = Mitte)
 *        {t:'s', x,y,z, r, c}      Kugel      (x,y,z = Mitte)
 * Teile werden in der angegebenen Reihenfolge gemalt: hinten/unten zuerst.
 */

const WOOD = '#b98a55', DARK = '#3b3733', STEEL = '#c9ced6', WHITE = '#eeeeea', FABRIC = '#6f7f99',
      CERAMIC = '#f4f4f0', GLASS = 'rgba(170,205,235,.35)', CONCRETE = '#a9a69f', BLACK = '#26272b', GREEN = '#5f9a5a';

const b = (x, y, z, w, d, h, c) => ({ t: 'b', x, y, z, w, d, h, c });
const cy = (x, y, z, r, h, c) => ({ t: 'c', x, y, z, r, h, c });
const sp = (x, y, z, r, c) => ({ t: 's', x, y, z, r, c });
const legs4 = (w, d, h, s = 0.05, i = 0.04, c = DARK) =>
  [b(i, 0, i, s, s, h, c), b(w - i - s, 0, i, s, s, h, c), b(i, 0, d - i - s, s, s, h, c), b(w - i - s, 0, d - i - s, s, s, h, c)];

export const DEFAULT_ITEMS = [
  // ---- Bar & Club ----
  { id: 'theke', name: 'Theke', cat: 'Bar', w: 2.0, d: 0.6, h: 1.1,
    parts: [b(0, 0, 0.08, 2.0, 0.5, 1.04, DARK), b(0, 1.04, 0, 2.0, 0.6, 0.06, WOOD), cy(0.1, 0.18, 0.62, 0.02, 0.02, STEEL)] },
  { id: 'backbar', name: 'Backbar', cat: 'Bar', w: 1.8, d: 0.45, h: 2.0,
    parts: [b(0, 0, 0, 1.8, 0.05, 2.0, DARK), b(0, 0, 0, 1.8, 0.45, 0.9, DARK), b(0, 0.9, 0, 1.8, 0.45, 0.04, WOOD),
            b(0, 1.3, 0, 1.8, 0.25, 0.03, WOOD), b(0, 1.65, 0, 1.8, 0.25, 0.03, WOOD),
            ...[0.15, 0.35, 0.55, 1.1, 1.3, 1.5].map(x => cy(x, 1.33, 0.12, 0.035, 0.24, '#7fae7a'))] },
  { id: 'barhocker', name: 'Barhocker', cat: 'Bar', w: 0.4, d: 0.4, h: 0.76,
    parts: [cy(0.2, 0, 0.2, 0.19, 0.03, STEEL), cy(0.2, 0.03, 0.2, 0.03, 0.67, STEEL), cy(0.2, 0.7, 0.2, 0.18, 0.06, BLACK)] },
  { id: 'stehtisch', name: 'Stehtisch', cat: 'Bar', w: 0.7, d: 0.7, h: 1.1,
    parts: [cy(0.35, 0, 0.35, 0.25, 0.03, STEEL), cy(0.35, 0.03, 0.35, 0.035, 1.03, STEEL), cy(0.35, 1.06, 0.35, 0.35, 0.04, WOOD)] },
  { id: 'djbooth', name: 'DJ-Booth', cat: 'Bar', w: 2.4, d: 0.7, h: 1.0,
    parts: [b(0, 0, 0, 2.4, 0.7, 0.96, DARK), b(0, 0.96, 0, 2.4, 0.7, 0.04, WOOD),
            b(0.25, 1.0, 0.12, 0.45, 0.36, 0.08, BLACK), cy(0.47, 1.08, 0.3, 0.14, 0.01, '#55585e'),
            b(0.98, 1.0, 0.1, 0.44, 0.42, 0.09, '#2e3036'),
            b(1.7, 1.0, 0.12, 0.45, 0.36, 0.08, BLACK), cy(1.92, 1.08, 0.3, 0.14, 0.01, '#55585e')] },
  { id: 'pa', name: 'Lautsprecher', cat: 'Bar', w: 0.5, d: 0.45, h: 0.8,
    parts: [b(0, 0, 0, 0.5, 0.45, 0.8, BLACK), b(0.04, 0.04, 0.44, 0.42, 0.02, 0.72, '#3a3c42')] },
  { id: 'getraenkekuehler', name: 'Getränkekühler', cat: 'Bar', w: 0.6, d: 0.6, h: 1.85,
    parts: [b(0, 0, 0, 0.6, 0.6, 1.85, STEEL), b(0.05, 0.12, 0.58, 0.5, 0.03, 1.6, GLASS)] },
  // ---- Kueche ----
  { id: 'kuechenzeile', name: 'Küchenzeile', cat: 'Küche', w: 2.4, d: 0.6, h: 2.15,
    parts: [b(0, 0.9, 0, 2.4, 0.02, 0.55, '#d8d4cc'), b(0, 1.45, 0, 2.4, 0.35, 0.7, WHITE), b(0, 0, 0, 2.4, 0.6, 0.86, WHITE), b(0, 0.86, 0, 2.4, 0.6, 0.04, WOOD),
            b(1.5, 0.88, 0.1, 0.5, 0.4, 0.03, '#8d939b'), b(0.3, 0.9, 0.08, 0.6, 0.5, 0.005, BLACK)] },
  { id: 'spuele', name: 'Spüle', cat: 'Küche', w: 0.8, d: 0.6, h: 0.9,
    parts: [b(0, 0, 0, 0.8, 0.6, 0.86, WHITE), b(0, 0.86, 0, 0.8, 0.6, 0.04, STEEL), b(0.15, 0.88, 0.12, 0.5, 0.36, 0.03, '#8d939b'),
            cy(0.4, 0.9, 0.06, 0.015, 0.25, STEEL)] },
  { id: 'kuehlschrank', name: 'Kühlschrank', cat: 'Küche', w: 0.6, d: 0.65, h: 1.8,
    parts: [b(0, 0, 0, 0.6, 0.65, 1.8, WHITE), b(0.5, 0.9, 0.65, 0.03, 0.03, 0.5, STEEL)] },
  { id: 'esstisch', name: 'Esstisch', cat: 'Küche', w: 1.6, d: 0.9, h: 0.75,
    parts: [...legs4(1.6, 0.9, 0.71), b(0, 0.71, 0, 1.6, 0.9, 0.04, WOOD)] },
  { id: 'stuhl', name: 'Stuhl', cat: 'Küche', w: 0.45, d: 0.5, h: 0.85,
    parts: [...legs4(0.45, 0.5, 0.43, 0.035, 0.02), b(0, 0.43, 0, 0.45, 0.5, 0.04, WOOD), b(0, 0.47, 0, 0.45, 0.04, 0.38, WOOD)] },
  // ---- Wohnen ----
  { id: 'sofa', name: 'Sofa', cat: 'Wohnen', w: 2.1, d: 0.9, h: 0.8,
    parts: [b(0, 0, 0, 2.1, 0.22, 0.8, FABRIC), b(0, 0, 0, 2.1, 0.9, 0.4, FABRIC), b(0, 0, 0, 0.18, 0.9, 0.62, FABRIC),
            b(1.92, 0, 0, 0.18, 0.9, 0.62, FABRIC), b(0.2, 0.4, 0.24, 0.84, 0.64, 0.08, '#7d8da7'), b(1.06, 0.4, 0.24, 0.84, 0.64, 0.08, '#7d8da7')] },
  { id: 'bett', name: 'Bett 160', cat: 'Wohnen', w: 1.6, d: 2.0, h: 0.9,
    parts: [b(0, 0, 0, 1.6, 0.06, 0.9, WOOD), b(0, 0, 0, 1.6, 2.0, 0.3, WOOD), b(0.03, 0.3, 0.06, 1.54, 1.92, 0.2, WHITE),
            b(0.12, 0.5, 0.12, 0.6, 0.38, 0.1, '#dfe3ea'), b(0.88, 0.5, 0.12, 0.6, 0.38, 0.1, '#dfe3ea'),
            b(0.03, 0.5, 0.75, 1.54, 1.23, 0.04, '#8aa0b8')] },
  { id: 'schrank', name: 'Schrank', cat: 'Wohnen', w: 1.2, d: 0.6, h: 2.1,
    parts: [b(0, 0, 0, 1.2, 0.6, 2.1, '#d9d3c7'), b(0.59, 0.05, 0.6, 0.02, 0.005, 2.0, '#9c958a'),
            b(0.5, 1.0, 0.6, 0.02, 0.03, 0.2, STEEL), b(0.68, 1.0, 0.6, 0.02, 0.03, 0.2, STEEL)] },
  { id: 'regal', name: 'Regal', cat: 'Wohnen', w: 0.9, d: 0.35, h: 1.8,
    parts: [b(0, 0, 0, 0.9, 0.02, 1.8, WOOD), b(0, 0, 0, 0.03, 0.35, 1.8, WOOD), b(0.87, 0, 0, 0.03, 0.35, 1.8, WOOD),
            ...[0, 0.45, 0.9, 1.35, 1.77].map(y => b(0, y, 0, 0.9, 0.35, 0.03, WOOD)),
            b(0.1, 0.48, 0.05, 0.08, 0.22, 0.3, '#b04a3c'), b(0.19, 0.48, 0.05, 0.06, 0.22, 0.27, '#3c6fb0'), b(0.5, 0.93, 0.08, 0.2, 0.2, 0.18, CERAMIC)] },
  { id: 'pflanze', name: 'Pflanze', cat: 'Wohnen', w: 0.5, d: 0.5, h: 1.2,
    parts: [cy(0.25, 0, 0.25, 0.17, 0.35, '#b56a45'), cy(0.25, 0.35, 0.25, 0.025, 0.4, '#6b5236'), sp(0.25, 0.9, 0.25, 0.3, GREEN)] },
  // ---- Buero ----
  { id: 'schreibtisch', name: 'Schreibtisch', cat: 'Büro', w: 1.6, d: 0.8, h: 1.2,
    parts: [b(0.02, 0, 0.05, 0.05, 0.7, 0.72, BLACK), b(1.53, 0, 0.05, 0.05, 0.7, 0.72, BLACK), b(0, 0.72, 0, 1.6, 0.8, 0.03, WHITE),
            b(0.75, 0.75, 0.15, 0.1, 0.06, 0.12, BLACK), b(0.45, 0.85, 0.15, 0.7, 0.03, 0.38, BLACK), b(0.55, 0.75, 0.45, 0.5, 0.16, 0.015, '#55585e')] },
  { id: 'buerostuhl', name: 'Bürostuhl', cat: 'Büro', w: 0.6, d: 0.6, h: 1.1,
    parts: [cy(0.3, 0, 0.3, 0.3, 0.04, BLACK), cy(0.3, 0.04, 0.3, 0.025, 0.42, STEEL), b(0.07, 0.46, 0.1, 0.46, 0.46, 0.07, BLACK),
            b(0.09, 0.53, 0.08, 0.42, 0.06, 0.55, BLACK)] },
  { id: 'aktenschrank', name: 'Rollcontainer', cat: 'Büro', w: 0.42, d: 0.55, h: 0.6,
    parts: [b(0, 0.03, 0, 0.42, 0.55, 0.57, '#d6d8dc'), b(0.14, 0.45, 0.55, 0.14, 0.015, 0.02, STEEL), b(0.14, 0.25, 0.55, 0.14, 0.015, 0.02, STEEL)] },
  // ---- Bad ----
  { id: 'wc', name: 'WC', cat: 'Bad', w: 0.38, d: 0.62, h: 0.8,
    parts: [b(0.02, 0.3, 0, 0.34, 0.16, 0.5, CERAMIC), cy(0.19, 0, 0.38, 0.11, 0.25, CERAMIC), cy(0.19, 0.25, 0.4, 0.18, 0.15, CERAMIC)] },
  { id: 'lavabo', name: 'Lavabo', cat: 'Bad', w: 0.6, d: 0.45, h: 0.9,
    parts: [cy(0.3, 0, 0.18, 0.08, 0.68, CERAMIC), b(0, 0.68, 0, 0.6, 0.45, 0.17, CERAMIC), b(0.08, 0.8, 0.1, 0.44, 0.28, 0.05, '#d7dcde'),
            cy(0.3, 0.85, 0.05, 0.015, 0.14, STEEL)] },
  { id: 'dusche', name: 'Dusche', cat: 'Bad', w: 0.9, d: 0.9, h: 2.0,
    parts: [b(0, 0, 0, 0.9, 0.9, 0.06, CERAMIC), b(0, 0.06, 0, 0.9, 0.02, 1.94, '#cfd6da'), b(0, 0.06, 0, 0.02, 0.9, 1.94, '#cfd6da'),
            cy(0.45, 1.85, 0.12, 0.1, 0.02, STEEL), b(0.88, 0.06, 0, 0.02, 0.9, 1.94, GLASS), b(0, 0.06, 0.88, 0.9, 0.02, 1.94, GLASS)] },
  { id: 'badewanne', name: 'Badewanne', cat: 'Bad', w: 1.7, d: 0.75, h: 0.6,
    parts: [b(0, 0, 0, 1.7, 0.75, 0.6, CERAMIC), b(0.08, 0.58, 0.08, 1.54, 0.59, 0.025, '#cfe0ea')] },
  { id: 'waschmaschine', name: 'Waschmaschine', cat: 'Technik', w: 0.6, d: 0.6, h: 0.85,
    parts: [b(0, 0, 0, 0.6, 0.6, 0.85, WHITE), b(0, 0.85, 0, 0.6, 0.6, 0.005, '#dcdcd8'), b(0.05, 0.72, 0.6, 0.5, 0.005, 0.1, '#c8ccd2')] },
  { id: 'tumbler', name: 'Tumbler', cat: 'Technik', w: 0.6, d: 0.6, h: 0.85,
    parts: [b(0, 0, 0, 0.6, 0.6, 0.85, '#e3e5e8'), b(0.05, 0.72, 0.6, 0.5, 0.005, 0.1, '#9fb4c8')] },
  { id: 'heizung', name: 'Heizkessel', cat: 'Technik', w: 0.6, d: 0.6, h: 1.6,
    parts: [b(0, 0, 0, 0.6, 0.6, 1.6, '#e7e3da'), cy(0.3, 1.6, 0.3, 0.07, 0.3, STEEL), b(0.15, 1.3, 0.6, 0.3, 0.005, 0.15, BLACK)] },
  // ---- Bauteile ----
  { id: 'stuetze', name: 'Stütze', cat: 'Bau', w: 0.25, d: 0.25, h: 2.6,
    parts: [b(0, 0, 0, 0.25, 0.25, 2.6, CONCRETE)] },
  { id: 'stuetze_rund', name: 'Rundstütze', cat: 'Bau', w: 0.3, d: 0.3, h: 2.6,
    parts: [cy(0.15, 0, 0.15, 0.15, 2.6, CONCRETE)] },
];

// ---------------- Vorschaubilder (Iso-Ansicht von Suedost oder Grundriss) ----------------
const C30 = Math.cos(Math.PI / 6), S30 = 0.5;
const iso = (x, y, z) => [(x - z) * C30, (x + z) * S30 - y];

function shade(col, k) {
  if (col.startsWith('rgba')) return col;
  const n = parseInt(col.slice(1), 16);
  const ch = s => Math.max(0, Math.min(255, Math.round(((n >> s) & 255) * k)));
  return `rgb(${ch(16)},${ch(8)},${ch(0)})`;
}
function partBounds(p) {   // projizierte 2D-Ecken eines Teils
  if (p.t === 'b') {
    const pts = [];
    for (const dx of [0, p.w]) for (const dy of [0, p.h]) for (const dz of [0, p.d]) pts.push(iso(p.x + dx, p.y + dy, p.z + dz));
    return pts;
  }
  if (p.t === 'c') {
    const rx = p.r * C30 * Math.SQRT2, ry = p.r * S30 * Math.SQRT2, [cx, cyB] = iso(p.x, p.y, p.z), [, cyT] = iso(p.x, p.y + p.h, p.z);
    return [[cx - rx, cyT - ry], [cx + rx, cyB + ry]];
  }
  const [cx, cy0] = iso(p.x, p.y, p.z); return [[cx - p.r, cy0 - p.r], [cx + p.r, cy0 + p.r]];
}

function drawIso(ctx, item, W, H, pad) {
  const pts = item.parts.flatMap(partBounds);
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const s = Math.min((W - 2 * pad) / (x1 - x0 || 1), (H - 2 * pad) / (y1 - y0 || 1));
  const ox = (W - (x1 - x0) * s) / 2 - x0 * s, oy = (H - (y1 - y0) * s) / 2 - y0 * s;
  const P = (x, y, z) => { const [u, v] = iso(x, y, z); return [u * s + ox, v * s + oy]; };
  // Bodenschatten
  const [gx0, gy0] = P(0, 0, 0), [gx1, gy1] = P(item.w, 0, item.d), [gx2] = P(item.w, 0, 0), [gx3] = P(0, 0, item.d);
  ctx.fillStyle = 'rgba(0,0,0,.12)'; ctx.beginPath();
  ctx.ellipse((gx2 + gx3) / 2, (gy0 + gy1) / 2, Math.abs(gx2 - gx3) / 2 + 2, Math.abs(gy1 - gy0) / 2 + 2, 0, 0, 7); ctx.fill();
  ctx.lineJoin = 'round'; ctx.lineWidth = Math.max(0.6, s * 0.006);
  const poly = (a, fill) => { ctx.beginPath(); a.forEach(([u, v], i) => i ? ctx.lineTo(u, v) : ctx.moveTo(u, v)); ctx.closePath();
    ctx.fillStyle = fill; ctx.fill(); ctx.strokeStyle = 'rgba(15,17,22,.55)'; ctx.stroke(); };
  for (const p of item.parts) {
    if (p.t === 'b') {
      const { x, y, z, w, d, h, c } = p;
      poly([P(x, y + h, z), P(x + w, y + h, z), P(x + w, y + h, z + d), P(x, y + h, z + d)], shade(c, 1.06));   // oben
      poly([P(x + w, y, z), P(x + w, y, z + d), P(x + w, y + h, z + d), P(x + w, y + h, z)], shade(c, 0.80));   // Ost
      poly([P(x, y, z + d), P(x + w, y, z + d), P(x + w, y + h, z + d), P(x, y + h, z + d)], shade(c, 0.64));   // Sued
    } else if (p.t === 'c') {
      const [cx, cb] = P(p.x, p.y, p.z), [, ct] = P(p.x, p.y + p.h, p.z), rx = p.r * C30 * Math.SQRT2 * s, ry = p.r * S30 * Math.SQRT2 * s;
      const g = ctx.createLinearGradient(cx - rx, 0, cx + rx, 0);
      g.addColorStop(0, shade(p.c, 0.62)); g.addColorStop(0.55, shade(p.c, 0.86)); g.addColorStop(1, shade(p.c, 0.7));
      ctx.beginPath(); ctx.ellipse(cx, cb, rx, ry, 0, 0, Math.PI); ctx.lineTo(cx - rx, ct); ctx.ellipse(cx, ct, rx, ry, 0, Math.PI, 0, true);
      ctx.closePath(); ctx.fillStyle = g; ctx.fill(); ctx.strokeStyle = 'rgba(15,17,22,.55)'; ctx.stroke();
      ctx.beginPath(); ctx.ellipse(cx, ct, rx, ry, 0, 0, 7); ctx.fillStyle = shade(p.c, 1.06); ctx.fill(); ctx.stroke();
    } else {
      const [cx, c0] = P(p.x, p.y, p.z), r = p.r * s, g = ctx.createRadialGradient(cx - r * .35, c0 - r * .4, r * .1, cx, c0, r);
      g.addColorStop(0, shade(p.c, 1.25)); g.addColorStop(1, shade(p.c, 0.62));
      ctx.beginPath(); ctx.arc(cx, c0, r, 0, 7); ctx.fillStyle = g; ctx.fill(); ctx.strokeStyle = 'rgba(15,17,22,.4)'; ctx.stroke();
    }
  }
}

function drawPlan(ctx, item, W, H, pad, ink) {   // Grundriss-Symbol: Sicht von oben, Sueden unten
  const s = Math.min((W - 2 * pad) / item.w, (H - 2 * pad) / item.d), ox = (W - item.w * s) / 2, oz = (H - item.d * s) / 2;
  ctx.lineWidth = 1; ctx.strokeStyle = ink;
  const order = item.parts.map((p, i) => [p, i]).sort((a, c) => ((a[0].y + (a[0].h || 0)) - (c[0].y + (c[0].h || 0))) || a[1] - c[1]);
  for (const [p] of order) {
    ctx.fillStyle = p.c.startsWith('rgba') ? 'rgba(170,205,235,.25)' : shade(p.c, 1.0);
    ctx.globalAlpha = 0.9; ctx.beginPath();
    if (p.t === 'b') ctx.rect(ox + p.x * s, oz + p.z * s, Math.max(1, p.w * s), Math.max(1, p.d * s));
    else ctx.arc(ox + p.x * s, oz + p.z * s, p.r * s, 0, 7);
    ctx.fill(); ctx.globalAlpha = 1; ctx.stroke();
  }
  ctx.setLineDash([3, 2]); ctx.strokeStyle = ink; ctx.globalAlpha = .5;
  ctx.strokeRect(ox - .5, oz - .5, item.w * s + 1, item.d * s + 1); ctx.setLineDash([]); ctx.globalAlpha = 1;
}

// ---------------- Varianten: eigene Masse + Drehung ----------------
const r2 = v => Math.round(v * 1000) / 1000;
export function resizeItem(item, w, d, h) {
  const sx = w / item.w, sz = d / item.d, sy = h / item.h;
  const parts = item.parts.map(p => p.t === 'b'
    ? { ...p, x: p.x * sx, z: p.z * sz, y: p.y * sy, w: p.w * sx, d: p.d * sz, h: p.h * sy }
    : p.t === 'c' ? { ...p, x: p.x * sx, z: p.z * sz, y: p.y * sy, h: p.h * sy, r: p.r * Math.min(sx, sz) }
    : { ...p, x: p.x * sx, z: p.z * sz, y: p.y * sy, r: p.r * Math.min(sx, sy, sz) });
  return { ...item, w: r2(w), d: r2(d), h: r2(h), parts };
}
export function rotateItem(item, rot) {          // 90er-Schritte im Uhrzeigersinn (Draufsicht, Norden oben)
  let it = item;
  for (let k = 0; k < ((rot / 90) % 4 + 4) % 4; k++) {
    const D = it.d;
    it = { ...it, w: it.d, d: it.w, parts: it.parts.map(p => p.t === 'b'
      ? { ...p, x: D - (p.z + p.d), z: p.x, w: p.d, d: p.w } : { ...p, x: D - p.z, z: p.x }) };
  }
  return { ...it, rot: ((rot % 360) + 360) % 360 };
}
export function variant(item, o = {}) {
  const base = (o.w && o.d && o.h && (o.w !== item.w || o.d !== item.d || o.h !== item.h)) ? resizeItem(item, o.w, o.d, o.h) : item;
  return rotateItem(base, o.rot || 0);
}

// ---------------- Projekt-Objekte aus house.json ----------------
// Jedes "feature" eines Stockwerks wird ein Palette-Objekt (Kategorie "Projekt"), mit Theken-Look fuer style "counter".
export function itemsFromHouse(spec, { cat = 'Projekt' } = {}) {
  const out = [], levels = (spec && spec.building && spec.building.levels) || [];
  for (const lv of levels) for (const f of ((lv.plan && lv.plan.features) || [])) {
    if (f.type === 'ceiling' || !f.w || !f.d) continue;
    const w = f.w, d = f.d, h = f.h || (f.type === 'column' ? (lv.height || 2.6) : 0.9);
    let parts;
    if (f.type === 'column') parts = [b(0, 0, 0, w, d, h, CONCRETE)];
    else if (f.style === 'counter') parts = [b(0.03, 0, 0.03, w - 0.06, d - 0.06, h - 0.05, DARK), b(0, h - 0.05, 0, w, d, 0.05, WOOD)];
    else if (/wasch|wama/i.test(f.id + f.label)) parts = [b(0, 0, 0, w, d, h, WHITE), b(0.05 * w / 0.6, h - 0.13, d, w * 0.83, 0.005, 0.1, '#c8ccd2')];
    else parts = [b(0, 0, 0, w, d, h, '#e3e5e8')];
    out.push({ id: lv.name + ':' + f.id, name: (f.label || f.id), sub: lv.name + (lv.role ? ' · ' + lv.role : ''), cat, w, d, h, parts,
      source: { level: lv.name, feature: f.id, x: f.x, z: f.z } });
  }
  return out;
}

// ---------------- Vorschaubild ----------------
const thumbCache = new Map();
const sig = it => it.id + '|' + it.w + 'x' + it.d + 'x' + it.h + '|' + (it.rot || 0);
export function thumbnail(item, { size = 72, mode = 'iso', ink = '#cfd6e2' } = {}) {
  const dpr = Math.min(globalThis.devicePixelRatio || 1, 2), key = sig(item) + '|' + mode + '|' + size + '|' + dpr + '|' + ink;
  if (thumbCache.has(key)) return thumbCache.get(key);
  const cv = document.createElement('canvas'); cv.width = cv.height = Math.round(size * dpr);
  const ctx = cv.getContext('2d'); ctx.scale(dpr, dpr);
  mode === 'plan' ? drawPlan(ctx, item, size, size, 8, ink) : drawIso(ctx, item, size, size, 6);
  const url = cv.toDataURL('image/png');
  if (thumbCache.size > 400) thumbCache.delete(thumbCache.keys().next().value);
  thumbCache.set(key, url); return url;
}

// ---------------- Fenster ----------------
const CSS = `
:host{all:initial}
.win{--bg:#12151b;--panel:#171a21;--line:#2a2f3a;--fg:#e8ecf3;--dim:#8f98a8;--accent:#6ea8fe;--tile:#1b1f27;--warm:#f2c26b;
  position:fixed;z-index:2147483000;width:332px;max-width:calc(100vw - 16px);display:flex;flex-direction:column;
  max-height:min(78vh,680px);background:color-mix(in srgb,var(--bg) 94%,transparent);color:var(--fg);
  font:12px/1.35 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;border:1px solid var(--line);border-radius:12px;
  box-shadow:0 12px 32px rgba(0,0,0,.45);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);overflow:hidden}
@media (prefers-color-scheme:light){.win.auto{--bg:#f7f7f5;--panel:#fff;--line:#d9dbe0;--fg:#1d2128;--dim:#6b7280;--tile:#eef0f3;--accent:#2f6fd6;--warm:#b7791f}}
.win.light{--bg:#f7f7f5;--panel:#fff;--line:#d9dbe0;--fg:#1d2128;--dim:#6b7280;--tile:#eef0f3;--accent:#2f6fd6;--warm:#b7791f}
.bar{display:flex;align-items:center;gap:8px;padding:8px 8px 8px 12px;cursor:grab;user-select:none;touch-action:none;min-height:40px;box-sizing:border-box}
.win.drag .bar{cursor:grabbing}
.bar .t{flex:1;min-width:0;font-weight:600;font-size:12.5px;letter-spacing:.2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar .cur{color:var(--accent);font-weight:600;margin-left:6px}
.win:not(.min) .bar .cur{display:none}
.bar .t small{color:var(--dim);font-weight:400;margin-left:4px}
.ib{font:inherit;color:var(--fg);background:transparent;border:1px solid transparent;border-radius:7px;min-width:30px;height:30px;cursor:pointer;line-height:1}
.ib:hover{background:var(--tile)}
button:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.win.min .content{display:none}
.content{flex:1 1 auto;display:flex;flex-direction:column;min-height:0;border-top:1px solid var(--line)}
.tools{flex:none;display:flex;flex-direction:column;gap:8px;padding:10px 10px 8px}
.row{display:flex;gap:6px;align-items:center}
input{font:inherit;color:var(--fg);background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:7px 9px;min-height:32px;box-sizing:border-box}
input[type=search]{flex:1;min-width:0}
.seg{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden;flex:none}
.seg button{font:inherit;font-size:11px;color:var(--dim);background:var(--panel);border:0;padding:0 9px;min-height:30px;cursor:pointer}
.seg button[aria-pressed=true]{color:var(--fg);background:var(--tile);box-shadow:inset 0 -2px 0 var(--accent)}
.chips{display:flex;flex-wrap:wrap;gap:5px}
.chip{flex:none;font:inherit;font-size:11px;color:var(--dim);background:var(--panel);border:1px solid var(--line);border-radius:999px;padding:4px 10px;cursor:pointer;min-height:28px}
.chip[aria-pressed=true]{color:var(--fg);border-color:var(--accent)}
.chip.sp{border-style:dashed}
.grid{flex:1 1 auto;min-height:96px;display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:6px;padding:2px 10px 10px;overflow:auto;min-height:0;overscroll-behavior:contain}
.tile{position:relative;display:flex;flex-direction:column;align-items:center;gap:2px;font:inherit;color:var(--fg);background:var(--tile);
  border:1px solid var(--line);border-radius:9px;padding:6px 4px 6px;cursor:grab;touch-action:pan-y;text-align:center;user-select:none;min-width:0}
.tile:hover{border-color:color-mix(in srgb,var(--accent) 50%,var(--line))}
.tile[aria-pressed=true]{border-color:var(--accent);background:color-mix(in srgb,var(--accent) 16%,var(--tile))}
.tile img{width:72px;height:72px;pointer-events:none}
.tile .n{font-size:11.5px;font-weight:550;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tile .s{font-size:10px;color:var(--dim);font-variant-numeric:tabular-nums;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tile .badge{position:absolute;top:4px;right:5px;font-size:11px;color:var(--warm);pointer-events:none}
.tile .mod{position:absolute;top:4px;left:5px;font-size:9px;color:var(--accent);pointer-events:none;font-weight:600}
.empty{grid-column:1/-1;color:var(--dim);padding:10px 2px}
.foot{flex:none;border-top:1px solid var(--line);padding:8px 10px;color:var(--dim);font-size:11px;min-height:20px}
.foot b{color:var(--fg);font-weight:600}
.sel{display:flex;gap:10px;align-items:flex-start}
.sel img{flex:none;width:64px;height:64px;border-radius:8px;background:var(--tile)}
.sel .info{flex:1;min-width:0;display:flex;flex-direction:column;gap:6px}
.sel .ttl{display:flex;gap:6px;align-items:baseline;min-width:0}
.sel .ttl b{font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sel .ttl small{color:var(--dim);white-space:nowrap}
.dims{display:grid;grid-template-columns:repeat(3,1fr);gap:5px}
.dims label{display:flex;flex-direction:column;gap:2px;font-size:10px;color:var(--dim)}
.dims input{width:100%;padding:5px 6px;min-height:30px;font-variant-numeric:tabular-nums;text-align:right}
.acts{display:flex;gap:5px;flex-wrap:wrap}
.acts button{font:inherit;font-size:11px;color:var(--fg);background:var(--panel);border:1px solid var(--line);border-radius:7px;min-height:30px;padding:0 9px;cursor:pointer}
.acts button[aria-pressed=true]{color:var(--warm);border-color:color-mix(in srgb,var(--warm) 60%,var(--line))}
.acts button:disabled{opacity:.45;cursor:default}
.ghost{position:fixed;z-index:2147483001;pointer-events:none;width:64px;height:64px;transform:translate(-50%,-60%);opacity:.9;
  filter:drop-shadow(0 6px 10px rgba(0,0,0,.4))}
@media (max-width:640px){
  .win{left:8px!important;right:8px!important;top:auto!important;bottom:calc(8px + env(safe-area-inset-bottom,0px))!important;width:auto;max-width:none;max-height:58vh}
  .bar{cursor:default}
  .grid{grid-template-columns:repeat(auto-fill,minmax(84px,1fr))}
  .sel img{width:52px;height:52px}
}
@media (prefers-reduced-motion:no-preference){.tile{transition:border-color .12s,background .12s}}
`;

export function createMoebelPalette(opts = {}) {
  const items = [...(opts.extraItems || []), ...(opts.items || DEFAULT_ITEMS)];
  const byId = Object.fromEntries(items.map(i => [i.id, i]));
  const store = opts.storageKey || 'moebelPalette';
  const host = document.createElement('div'); host.setAttribute('data-moebel-palette', '');
  const root = host.attachShadow({ mode: 'open' });
  const load = k => { try { return JSON.parse(localStorage.getItem(store + '.' + k)); } catch (e) { return null; } };
  const save = (k, v) => { try { localStorage.setItem(store + '.' + k, JSON.stringify(v)); } catch (e) {} };
  const st = { cat: load('cat') || 'Alle', mode: load('mode') || 'iso', q: '', sel: null, min: !!load('min'),
    over: load('over') || {}, fav: load('fav') || [], recent: load('recent') || [] };
  const FAV = '★ Favoriten', REC = 'Zuletzt';
  const baseCats = ['Alle', ...new Set(items.map(i => i.cat))];
  const resolve = id => byId[id] ? variant(byId[id], st.over[id]) : null;

  root.innerHTML = `<style>${CSS}</style>
  <section class="win ${opts.theme === 'light' ? 'light' : opts.theme === 'dark' ? '' : 'auto'}" role="dialog" aria-label="Möbel & Objekte">
    <div class="bar"><span class="t"></span>
      <button class="ib fold" type="button" aria-label="Einklappen" title="Einklappen (Doppelklick auf Titel)">−</button>
      <button class="ib x" type="button" aria-label="Schliessen" title="Schliessen">✕</button></div>
    <div class="content">
      <div class="tools">
        <div class="row"><input type="search" placeholder="Suchen … (z. B. Bar, WC)" aria-label="Möbel suchen">
          <div class="seg" role="group" aria-label="Vorschau"><button type="button" data-m="iso">3D</button><button type="button" data-m="plan">Plan</button></div></div>
        <div class="chips" role="group" aria-label="Kategorie"></div>
      </div>
      <div class="grid" role="list"></div>
      <div class="foot" aria-live="polite"></div>
    </div>
  </section>`;
  const $ = s => root.querySelector(s);
  const win = $('.win'), grid = $('.grid'), chips = $('.chips'), input = $('input[type=search]'), foot = $('.foot');
  $('.bar .t').textContent = opts.title || 'Möbel & Objekte'; $('.bar .t').insertAdjacentHTML('beforeend', '<small class="cnt"></small><span class="cur"></span>');
  const ink = () => getComputedStyle(win).getPropertyValue('--fg').trim() || '#cfd6e2';
  const HINT = 'Klicken = wählen · in den Plan ziehen = platzieren';

  function renderChips() {
    const cats = [...(st.fav.length ? [FAV] : []), ...(st.recent.length ? [REC] : []), ...baseCats];
    if (!cats.includes(st.cat)) st.cat = 'Alle';
    chips.innerHTML = '';
    cats.forEach(c => { const bt = document.createElement('button'); bt.type = 'button'; bt.className = 'chip' + (c === FAV || c === REC ? ' sp' : '');
      bt.textContent = c; bt.dataset.c = c; bt.setAttribute('aria-pressed', String(c === st.cat));
      bt.addEventListener('click', () => { st.cat = c; save('cat', c); render(); }); chips.appendChild(bt); });
  }
  root.querySelectorAll('.seg button').forEach(bt => bt.addEventListener('click', () => { st.mode = bt.dataset.m; save('mode', st.mode); render(); }));
  input.addEventListener('input', () => { st.q = input.value.trim().toLowerCase(); render(); });

  const fmt = v => v.toFixed(2);
  function listFor() {
    const q = st.q, match = i => !q || (i.name + ' ' + i.cat + ' ' + i.id + ' ' + (i.sub || '')).toLowerCase().includes(q);
    if (st.cat === FAV) return st.fav.map(id => byId[id]).filter(Boolean).filter(match);
    if (st.cat === REC) return st.recent.map(id => byId[id]).filter(Boolean).filter(match);
    return items.filter(i => (st.cat === 'Alle' || i.cat === st.cat) && match(i));
  }
  function tileFor(base, fg) {
    const it = resolve(base.id), t = document.createElement('button');
    t.type = 'button'; t.className = 'tile'; t.setAttribute('role', 'listitem'); t.dataset.id = base.id;
    t.setAttribute('aria-pressed', String(st.sel === base.id));
    t.title = `${it.name}${it.sub ? ' (' + it.sub + ')' : ''} — B ${fmt(it.w)} × T ${fmt(it.d)} × H ${fmt(it.h)} m`;
    const img = new Image(); img.alt = ''; img.src = thumbnail(it, { mode: st.mode, ink: fg }); img.draggable = false;
    const n = document.createElement('span'); n.className = 'n'; n.textContent = it.name;
    const s = document.createElement('span'); s.className = 's'; s.textContent = it.sub ? it.sub.split(' · ')[0] + ' · ' + fmt(it.w) + '×' + fmt(it.d) : `${fmt(it.w)} × ${fmt(it.d)} m`;
    t.append(img, n, s);
    if (st.fav.includes(base.id)) t.insertAdjacentHTML('beforeend', '<span class="badge" aria-hidden="true">★</span>');
    if (st.over[base.id]) t.insertAdjacentHTML('beforeend', '<span class="mod" title="angepasst" aria-hidden="true">●</span>');
    return t;
  }
  function render() {
    renderChips();
    root.querySelectorAll('.seg button').forEach(bt => bt.setAttribute('aria-pressed', String(bt.dataset.m === st.mode)));
    const list = listFor(); $('.cnt').textContent = `(${list.length})`;
    const keep = grid.scrollTop; grid.innerHTML = '';
    if (!list.length) { const e = document.createElement('div'); e.className = 'empty'; e.textContent = 'Nichts gefunden.'; grid.appendChild(e); }
    const fg = ink(); for (const it of list) grid.appendChild(tileFor(it, fg));
    grid.scrollTop = keep; renderFoot();
  }
  function refreshTile(id) {
    const old = grid.querySelector('.tile[data-id="' + CSS_esc(id) + '"]'); if (old) old.replaceWith(tileFor(byId[id], ink()));
  }
  const CSS_esc = s => (globalThis.CSS && globalThis.CSS.escape) ? globalThis.CSS.escape(s) : s.replace(/["\\]/g, '\\$&');   // CSS hier = Stylesheet-Text

  // Auswahl-Kasten: Vorschau, Masse, Drehen, Favorit, Standard
  function renderFoot() {
    const it = st.sel && resolve(st.sel);
    $('.bar .cur').textContent = it ? '· ' + it.name : '';
    if (!it) { foot.textContent = st.flash || HINT; st.flash = null; return; }
    const o = st.over[st.sel] || {}, base = byId[st.sel], unrot = variant(base, { ...o, rot: 0 });
    foot.innerHTML = `<div class="sel"><img alt=""><div class="info">
      <div class="ttl"><b></b><small></small></div>
      <div class="dims">
        <label>Breite<input type="number" inputmode="decimal" step="0.05" min="0.05" max="20" data-k="w" aria-label="Breite in Metern"></label>
        <label>Tiefe<input type="number" inputmode="decimal" step="0.05" min="0.05" max="20" data-k="d" aria-label="Tiefe in Metern"></label>
        <label>Höhe<input type="number" inputmode="decimal" step="0.05" min="0.02" max="10" data-k="h" aria-label="Höhe in Metern"></label>
      </div>
      <div class="acts"><button type="button" data-a="rot" title="Drehen (R)">⟳ 90°</button>
        <button type="button" data-a="fav" aria-pressed="${st.fav.includes(st.sel)}">${st.fav.includes(st.sel) ? '★' : '☆'} Favorit</button>
        <button type="button" data-a="reset" ${st.over[st.sel] ? '' : 'disabled'}>Standard</button></div>
    </div></div>`;
    foot.querySelector('img').src = thumbnail(it, { mode: st.mode, size: 64, ink: ink() });
    foot.querySelector('.ttl b').textContent = it.name;
    foot.querySelector('.ttl small').textContent = (it.sub ? it.sub + ' · ' : '') + (it.rot ? it.rot + '°' : '') ;
    foot.querySelectorAll('.dims input').forEach(inp => { inp.value = fmt(unrot[inp.dataset.k]); });
  }
  function setOver(id, patch) {
    const base = byId[id], o = { w: base.w, d: base.d, h: base.h, rot: 0, ...(st.over[id] || {}), ...patch };
    const isDefault = o.w === base.w && o.d === base.d && o.h === base.h && !o.rot;
    if (isDefault) delete st.over[id]; else st.over[id] = o;
    save('over', st.over); refreshTile(id);
    if (st.sel === id) { const img = foot.querySelector('.sel img'), it = resolve(id);
      if (img) img.src = thumbnail(it, { mode: st.mode, size: 64, ink: ink() });
      const sm = foot.querySelector('.ttl small'); if (sm) sm.textContent = (it.sub ? it.sub + ' · ' : '') + (it.rot ? it.rot + '°' : '');
      const rs = foot.querySelector('[data-a=reset]'); if (rs) rs.disabled = !st.over[id];
      emitPick(); }
  }
  foot.addEventListener('change', e => {
    const inp = e.target.closest('.dims input'); if (!inp || !st.sel) return;
    let v = parseFloat(String(inp.value).replace(',', '.'));
    if (!isFinite(v) || v <= 0) { renderFoot(); return; }
    v = Math.min(20, Math.max(0.02, Math.round(v * 100) / 100)); inp.value = fmt(v);
    setOver(st.sel, { [inp.dataset.k]: v });
  });
  foot.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('.dims input')) e.target.blur(); });
  foot.addEventListener('click', e => {
    const a = e.target.closest('[data-a]'); if (!a || !st.sel) return;
    if (a.dataset.a === 'rot') rotateSel();
    if (a.dataset.a === 'fav') { const i = st.fav.indexOf(st.sel); i >= 0 ? st.fav.splice(i, 1) : st.fav.unshift(st.sel); save('fav', st.fav);
      if (st.cat === FAV && !st.fav.length) st.cat = 'Alle'; render(); }
    if (a.dataset.a === 'reset') { delete st.over[st.sel]; save('over', st.over); refreshTile(st.sel); renderFoot(); emitPick(); }
  });
  function rotateSel() { if (!st.sel) return; const o = st.over[st.sel] || {}; setOver(st.sel, { rot: ((o.rot || 0) + 90) % 360 }); }
  function remember(id) { st.recent = [id, ...st.recent.filter(x => x !== id)].slice(0, 8); save('recent', st.recent); }

  function emitPick() {
    const it = st.sel ? resolve(st.sel) : null;
    opts.onPick && opts.onPick(it);
    document.dispatchEvent(new CustomEvent('moebel:pick', { detail: { item: it } }));
  }
  function select(id) {
    st.sel = st.sel === id ? null : id;
    grid.querySelectorAll('.tile').forEach(t => t.setAttribute('aria-pressed', String(t.dataset.id === st.sel)));
    renderFoot(); emitPick();
  }

  // Kachel: Klick = waehlen, Ziehen aus dem Fenster = platzieren
  let drag = null, ghost = null;
  grid.addEventListener('pointerdown', e => {
    const t = e.target.closest('.tile'); if (!t || e.button !== 0) return;
    drag = { id: t.dataset.id, x: e.clientX, y: e.clientY, pid: e.pointerId, on: false, out: false };
    addEventListener('pointermove', dmove, { passive: false }); addEventListener('pointerup', dend); addEventListener('pointercancel', dend);
  });
  function dmove(e) {
    if (!drag || e.pointerId !== drag.pid) return;
    if (!drag.on && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return;
    if (!drag.on) {
      // auf Touch: senkrechtes Wischen in der Liste = scrollen, nicht ziehen
      if (e.pointerType === 'touch' && Math.abs(e.clientY - drag.y) > Math.abs(e.clientX - drag.x) * 1.2 && insideWin(e)) { cleanup(); return; }
      drag.on = true; drag.item = resolve(drag.id);
      ghost = document.createElement('img'); ghost.className = 'ghost'; ghost.src = thumbnail(drag.item, { mode: st.mode, ink: ink() }); root.appendChild(ghost);
    }
    e.preventDefault(); ghost.style.left = e.clientX + 'px'; ghost.style.top = e.clientY + 'px';
    const out = !insideWin(e); ghost.style.opacity = out ? (opts.onDragMove ? '.35' : '.95') : '.45';
    if (out) { drag.out = true; opts.onDragMove && opts.onDragMove(drag.item, e.clientX, e.clientY);
      document.dispatchEvent(new CustomEvent('moebel:dragmove', { detail: { item: drag.item, clientX: e.clientX, clientY: e.clientY } })); }
    else if (drag.out) { drag.out = false; opts.onDragEnd && opts.onDragEnd(drag.item, false); }
  }
  const insideWin = e => { const r = win.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; };
  function dend(e) {
    if (!drag || (e && e.pointerId !== drag.pid)) return;
    const dropped = drag.on && e.type === 'pointerup' && !insideWin(e);
    if (drag.on) opts.onDragEnd && opts.onDragEnd(drag.item, dropped);
    if (dropped) {
      const it = drag.item; remember(drag.id);
      opts.onDrop && opts.onDrop(it, e.clientX, e.clientY, e);
      document.dispatchEvent(new CustomEvent('moebel:drop', { detail: { item: it, clientX: e.clientX, clientY: e.clientY } }));
      if (!st.sel) { st.flash = it.name + ' platziert.'; renderFoot(); }
      if (st.cat === REC) render(); else renderChips();
    } else if (!drag.on && e.type === 'pointerup') { if (st.sel !== drag.id) remember(drag.id); select(drag.id); renderChips(); }
    cleanup();
  }
  function cleanup() {
    removeEventListener('pointermove', dmove); removeEventListener('pointerup', dend); removeEventListener('pointercancel', dend);
    if (ghost) ghost.remove(); ghost = null; drag = null;
  }
  grid.addEventListener('keydown', e => {
    const t = e.target.closest('.tile'); if (!t) return;
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(t.dataset.id); return; }
    const tiles = [...grid.querySelectorAll('.tile')], i = tiles.indexOf(t);
    const cols = Math.max(1, Math.round(grid.clientWidth / (t.offsetWidth + 6)));
    const j = { ArrowRight: i + 1, ArrowLeft: i - 1, ArrowDown: i + cols, ArrowUp: i - cols }[e.key];
    if (j !== undefined && tiles[j]) { e.preventDefault(); tiles[j].focus(); }
  });

  // Fenster verschieben (Position gemerkt)
  const bar = $('.bar');
  function place(x, y) {
    const w = win.offsetWidth; x = Math.max(4, Math.min(innerWidth - w - 4, x)); y = Math.max(4, Math.min(innerHeight - 44, y));
    Object.assign(win.style, { left: x + 'px', top: y + 'px' });
  }
  let mv = null;
  bar.addEventListener('pointerdown', e => {
    if (e.target.closest('button') || e.button !== 0 || matchMedia('(max-width:640px)').matches) return;
    const r = win.getBoundingClientRect(); mv = { dx: e.clientX - r.left, dy: e.clientY - r.top, pid: e.pointerId };
    win.classList.add('drag'); bar.setPointerCapture(e.pointerId);
  });
  bar.addEventListener('pointermove', e => { if (mv && e.pointerId === mv.pid) place(e.clientX - mv.dx, e.clientY - mv.dy); });
  const stop = e => { if (!mv || e.pointerId !== mv.pid) return; mv = null; win.classList.remove('drag');
    const r = win.getBoundingClientRect(); save('pos', { x: r.left, y: r.top }); };
  bar.addEventListener('pointerup', stop); bar.addEventListener('pointercancel', stop);
  bar.addEventListener('dblclick', e => { if (!e.target.closest('button')) toggleMin(); });
  addEventListener('resize', () => { const r = win.getBoundingClientRect(); place(r.left, r.top); });

  function toggleMin(force) { st.min = force ?? !st.min; win.classList.toggle('min', st.min); save('min', st.min);
    $('.fold').textContent = st.min ? '+' : '−'; $('.fold').setAttribute('aria-label', st.min ? 'Ausklappen' : 'Einklappen'); }
  $('.fold').addEventListener('click', () => toggleMin());
  $('.x').addEventListener('click', () => api.hide());
  root.addEventListener('keydown', e => {
    const inField = e.composedPath()[0].tagName === 'INPUT';
    if (e.key === 'Escape') { if (inField) e.composedPath()[0].blur(); else if (st.sel) select(st.sel); else api.hide(); }
    if (!inField && e.key.toLowerCase() === 'r' && !e.ctrlKey && !e.metaKey) rotateSel();
  });

  const api = {
    el: host,
    show() { host.hidden = false; }, hide() { host.hidden = true; opts.onClose && opts.onClose(); },
    toggle() { host.hidden ? api.show() : api.hide(); },
    get visible() { return !host.hidden; },
    minimize(on = true) { toggleMin(!!on); },   // z. B. am Handy nach dem Waehlen einklappen, damit der Plan frei ist
    get minimized() { return st.min; },
    get selected() { return st.sel ? resolve(st.sel) : null; },
    select(id) { if (byId[id] && st.sel !== id) select(id); },
    clearSelection() { if (st.sel) select(st.sel); },
    rotate: rotateSel,                     // dreht das gewaehlte Objekt um 90° (auch per R im Fenster)
    resolve,                               // id -> angepasste Variante
    destroy() { cleanup(); host.remove(); },
  };
  render(); toggleMin(st.min);
  (opts.container || document.body).appendChild(host);
  const p0 = load('pos'); place(p0 ? p0.x : innerWidth - win.offsetWidth - 16, p0 ? p0.y : 64);
  if (opts.hidden) api.hide();
  return api;
}

if (typeof window !== 'undefined') window.MoebelPalette = { createMoebelPalette, thumbnail, itemsFromHouse, variant, DEFAULT_ITEMS };
