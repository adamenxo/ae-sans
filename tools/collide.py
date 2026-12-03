"""Independent collision check on compiled fonts: shape every same-script pair
with HarfBuzz (kerning applied), then measure the closest approach between the
two outlines. Reports pairs closer than the minimum gap.

Usage: python3 collide.py <font.ttf> [...]
"""
import sys
import unicodedata

import numpy as np
import uharfbuzz as hb
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

sys.path.insert(0, __file__.rsplit("/", 1)[0])

CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
         ".,:;!?'\"()[]{}-–—/&*«»‘’“”"
         "àáâãäåçèéêëìíîïñòóôõöùúûüýÿąćęłńśźżčďěňřšťůžőűğışțđ"
         "ÀÁÂÄÇÈÉÊÌÍÎÏÑÒÓÔÖÙÚÛÜÝŁŚŹŻČŠŽ"
         "ạảấầẩẫậắằặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹơưƠƯ"
         "абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯіїєґІЇЄҐјљњћђџЈЉЊЋЂЏ"
         "αβγδεζηθικλμνξοπρσςτυφχψωάέήίόύώΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ")
ROW = 8


def script(c):
    cp = ord(c)
    if 0x0370 <= cp <= 0x03FF:
        return "grek"
    if 0x0400 <= cp <= 0x052F:
        return "cyrl"
    return "latn" if unicodedata.category(c)[0] == "L" else "common"


def accented(c):
    d = unicodedata.decomposition(c)
    return bool(d) and not d.startswith("<")


def polylines(gs, name):
    from fontTools.pens.basePen import BasePen

    class PolyPen(BasePen):
        def __init__(self, glyphset):
            super().__init__(glyphset)
            self.polys, self.cur = [], []

        def _moveTo(self, p):
            self.cur = [p]

        def _lineTo(self, p):
            self.cur.append(p)

        def _curveToOne(self, p1, p2, p3):
            p0 = self._getCurrentPoint()
            for k in range(1, 9):
                u = k / 8
                a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
                self.cur.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))

        def _qCurveToOne(self, p1, p2):
            p0 = self._getCurrentPoint()
            for k in range(1, 7):
                u = k / 6
                self.cur.append(((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
                                 (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]))

        def _closePath(self):
            if self.cur:
                self.polys.append(self.cur)
            self.cur = []

        _endPath = _closePath

    pen = PolyPen(gs)
    gs[name].draw(pen)
    return pen.polys


def profile(polys, ys):
    segs = []
    for poly in polys:
        for i in range(len(poly)):
            (xa, ya), (xb, yb) = poly[i - 1], poly[i]
            if ya != yb:
                segs.append((xa, ya, xb, yb))
    if not segs:
        return np.full(len(ys), np.inf), np.full(len(ys), -np.inf)
    e = np.array(segs)
    y = ys[:, None]
    hit = ((e[:, 1] <= y) & (y < e[:, 3])) | ((e[:, 3] <= y) & (y < e[:, 1]))
    x = e[:, 0] + (y - e[:, 1]) * (e[:, 2] - e[:, 0]) / (e[:, 3] - e[:, 1])
    return np.where(hit, x, np.inf).min(axis=1), np.where(hit, x, -np.inf).max(axis=1)


def check(path):
    tt = TTFont(path)
    gs = tt.getGlyphSet()
    cmap = tt.getBestCmap()
    chars = [c for c in dict.fromkeys(CHARS) if ord(c) in cmap]
    ys = np.arange(-400, 1400, ROW) + 0.5
    prof = {c: profile(polylines(gs, cmap[ord(c)]), ys) for c in chars}
    face = hb.Face(hb.Blob.from_file_path(path))
    font = hb.Font(face)
    stem = min(gs[cmap[ord("l")]].width, 10 ** 9)
    l_left, l_right = prof["l"]
    stem = np.nanmax(np.where(np.isfinite(l_right - l_left), l_right - l_left, np.nan))
    min_gap = max(8, stem * 0.12) - 1  # 1 unit tolerance for rounding
    bad = []
    for a in chars:
        for b in chars:
            if accented(a) and accented(b):
                continue
            sa, sb = script(a), script(b)
            if "common" not in (sa, sb) and sa != sb:
                continue
            buf = hb.Buffer()
            buf.add_str(a + b)
            buf.guess_segment_properties()
            hb.shape(font, buf, {})
            if len(buf.glyph_positions) != 2:
                continue  # ligature
            adv = buf.glyph_positions[0].x_advance
            d = adv + prof[b][0] - prof[a][1]
            d = d[np.isfinite(d)]
            if d.size and d.min() < min_gap:
                bad.append((a + b, round(float(d.min()))))
    return bad, len(chars)


def check_all(statics, vfs, need_out=None):
    """Statics plus a grid of variable-font locations; returns {pair: need}."""
    import os
    import tempfile

    from fontTools.varLib.instancer import instantiateVariableFont

    paths = list(statics)
    tmp = tempfile.mkdtemp()
    for vf in vfs:
        for opsz in (9, 14, 24, 40):
            for w in (100, 300, 500, 700, 900, 1000):
                f = instantiateVariableFont(TTFont(vf), {"opsz": opsz, "wght": w})
                p = os.path.join(tmp, f"{os.path.basename(vf)}-{opsz}-{w}.ttf")
                f.save(p)
                paths.append(p)
    needs = {}
    total = 0
    for p in paths:
        tt = TTFont(p)
        gs = tt.getGlyphSet()
        cm = tt.getBestCmap()
        prof_l = profile(polylines(gs, cm[ord("l")]), np.arange(0, 400, 8) + 0.5)
        stem = float(np.nanmax(prof_l[1] - prof_l[0]))
        target = max(8, stem * 0.12)
        bad, n = check(p)
        total += len(bad)
        for pair, gap in bad:
            needs[pair] = max(needs.get(pair, 0), int(np.ceil(target - gap)) + 2)
    if need_out:
        import json

        json.dump(needs, open(need_out, "w"), ensure_ascii=False)
    return total, needs, len(paths)


if __name__ == "__main__":
    if sys.argv[1] == "--all":
        out = sys.argv[2]
        statics = [a for a in sys.argv[3:] if "[" not in a]
        vfs = [a for a in sys.argv[3:] if "[" in a]
        total, needs, n = check_all(statics, vfs, out)
        print(f"checked {n} fonts/instances: {total} too-close pair occurrences, {len(needs)} distinct pairs")
        sys.exit(1 if total else 0)
    total = 0
    for p in sys.argv[1:]:
        bad, n = check(p)
        total += len(bad)
        print(f"{p.split('/')[-1]}: {n} characters, {len(bad)} pairs too close", " ".join(f"{a}:{g}" for a, g in sorted(bad, key=lambda x: x[1])[:12]))
    sys.exit(1 if total else 0)
