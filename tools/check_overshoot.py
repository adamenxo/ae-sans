"""Check compiled fonts: no round or flat top/bottom on a glyph's silhouette
may sit just past (or a hair short of) a line it belongs on.

Lines are measured per font instance: top of x, H, l; bottom of p; baseline 0;
superscript figures and ordinals use onesuperior's top and bottom.

Usage: python3 check_overshoot.py [--grid] <font.ttf> ...
  --grid  also check variable fonts at opsz 9/14/24/40 x wght 100/400/1000
Prints, per glyph, how many instances still have an off-line feature.
"""
import sys
import unicodedata
from collections import defaultdict

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OVER, UNDER, EPS = 15, 4, 0.6
SMALL_RANGES = [(0x2070, 0x209F), (0x1D2C, 0x1DBF), (0x02B0, 0x02FF), (0xA770, 0xA770), (0xAB5C, 0xAB5F),
                (0x10780, 0x107BF), (0x1DF00, 0x1DFFF)]


def contours(gs, name, font=None, is_mark=None, tf=(1, 0, 0, 1, 0, 0)):
    """Outline as polylines. With font/is_mark, accent components are left out
    (accents are placed freely, not on lines)."""
    if font is not None and "glyf" in font:
        g = font["glyf"][name]
        if g.isComposite():
            out = []
            for comp in g.components:
                if is_mark(comp.glyphName):
                    continue
                if hasattr(comp, "transform"):
                    (a1, b1), (c1, d1) = comp.transform
                else:
                    a1, b1, c1, d1 = 1, 0, 0, 1
                a0, b0, c0, d0, e0, f0 = tf
                t = (a0 * a1 + c0 * b1, b0 * a1 + d0 * b1, a0 * c1 + c0 * d1, b0 * c1 + d0 * d1,
                     a0 * comp.x + c0 * comp.y + e0, b0 * comp.x + d0 * comp.y + f0)
                out.extend(contours(gs, comp.glyphName, font, is_mark, t))
            return out
    pen = DecomposingRecordingPen(gs)
    gs[name].draw(pen)
    out, cur = [], []
    a0, b0, c0, d0, e0, f0 = tf
    tx = lambda p: (a0 * p[0] + c0 * p[1] + e0, b0 * p[0] + d0 * p[1] + f0)
    value = [(op, tuple(None if q is None else tx(q) for q in args)) for op, args in pen.value]
    for op, args in value:
        if op == "moveTo":
            cur = [args[0]]
        elif op == "lineTo":
            cur.append(args[0])
        elif op == "qCurveTo":
            pts = list(args)
            start = cur[-1] if cur else pts[-1]
            if pts[-1] is None:  # closed contour of off-curves only
                pts = pts[:-1]
                start = ((pts[-1][0] + pts[0][0]) / 2, (pts[-1][1] + pts[0][1]) / 2)
                pts = pts + [start]
                cur = [start]
            offs, end = pts[:-1], pts[-1]
            ons = [start]
            for k in range(len(offs) - 1):
                ons.append(((offs[k][0] + offs[k + 1][0]) / 2, (offs[k][1] + offs[k + 1][1]) / 2))
            ons.append(end)
            for k, c in enumerate(offs):
                a, b = ons[k], ons[k + 1]
                for t in range(1, 9):
                    t /= 8
                    cur.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0],
                                (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1]))
        elif op == "curveTo":
            a = cur[-1]
            p1, p2, b = args
            for t in range(1, 13):
                t /= 12
                u = 1 - t
                cur.append((u ** 3 * a[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * b[0],
                            u ** 3 * a[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * b[1]))
        elif op in ("closePath", "endPath"):
            if len(cur) > 2:
                if cur[0] == cur[-1]:
                    cur = cur[:-1]
                out.append(cur)
            cur = []
    return out


def winding(cs, x, y):
    w = 0
    for c in cs:
        for k in range(len(c)):
            a, b = c[k], c[(k + 1) % len(c)]
            if (a[0] - x) * (b[0] - x) < 0:
                yc = a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1])
                if yc > y:
                    w += 1 if b[0] > a[0] else -1
    return w


def extremes(cs):
    """Silhouette tops and bottoms: (kind, y, x)."""
    res = []
    for c in cs:
        n = len(c)
        for i in range(n):
            y = c[i][1]
            if abs(c[i - 1][1] - y) < 1e-6:
                continue  # only the first point of a plateau
            j = i
            while abs(c[(j + 1) % n][1] - y) < 1e-6 and (j + 1) % n != i:
                j += 1
            before, after = c[i - 1][1], c[(j + 1) % n][1]
            kind = "top" if before < y and after < y else "bottom" if before > y and after > y else None
            if kind is None:
                continue
            xs = [c[k % n][0] for k in range(i, j + 1)]
            x = (min(xs) + max(xs)) / 2 + 0.29
            off = 2 if kind == "top" else -2
            if winding(cs, x, y + off) == 0 and winding(cs, x, y - off) != 0:
                res.append((kind, y, x))
    return res


SUP_CPS = {0xB9, 0xB2, 0xB3, 0xAA, 0xBA, 0x2070} | set(range(0x2074, 0x207A))


def classify(name, cp, is_mark):
    if is_mark or (cp and unicodedata.category(chr(cp)) in ("Mn", "Me", "Sk")):
        return "mark"
    if cp in SUP_CPS or "superior" in name or name in ("ordfeminine", "ordmasculine"):
        return "sup"
    if any(t in name for t in ("inferior", ".sups", ".subs", ".sinf", ".numr", ".dnom")):
        return "small"
    if cp and (unicodedata.category(chr(cp)) == "Lm" or any(a <= cp <= b for a, b in SMALL_RANGES)):
        return "small"
    if cp and "FRACTION" in unicodedata.name(chr(cp), "") and cp != 0x2044:
        return "small"  # built from superscript and denominator figures, which have their own lines
    return "main"


def off_line(kind, y, lines):
    for L in lines["top" if kind == "top" else "bottom"]:
        dist = (y - L) if kind == "top" else (L - y)
        if abs(dist) <= EPS:
            return None
        if -UNDER <= dist <= OVER:
            return round(dist, 1)
    return None


def check_font(font, label, bad):
    gs = font.getGlyphSet()
    rev = {v: k for k, v in font.getBestCmap().items()}
    gdef = font["GDEF"].table.GlyphClassDef.classDefs if "GDEF" in font and font["GDEF"].table.GlyphClassDef else {}

    cmap = font.getBestCmap()

    def ext(ch, fn):
        return round(fn(p[1] for c in contours(gs, cmap[ord(ch)]) for p in c))

    main = {"top": [ext("x", max), ext("H", max), ext("l", max)], "bottom": [0, ext("p", min)]}
    sup = {"top": [ext("\u00b9", max)], "bottom": [ext("\u00b9", min)]}
    def is_mark(n):
        return classify(n, rev.get(n), gdef.get(n) == 3) == "mark" or "comb" in n

    for name in font.getGlyphOrder():
        cls = classify(name, rev.get(name), gdef.get(name) == 3)
        if cls in ("mark", "small") or "comb" in name:
            continue
        lines = sup if cls == "sup" else main
        for kind, y, x in extremes(contours(gs, name, font, is_mark)):
            d = off_line(kind, y, lines)
            if d is not None:
                bad[name].append((label, kind, round(y), d))
    return main


def main(argv):
    grid = "--grid" in argv
    paths = [a for a in argv if a != "--grid"]
    bad = defaultdict(list)
    labels = []
    for p in paths:
        f = TTFont(p)
        if "fvar" in f and grid:
            for opsz in (9, 14, 24, 40):
                for w in (100, 400, 1000):
                    inst = instantiateVariableFont(TTFont(p), {"opsz": opsz, "wght": w})
                    lab = f"{p.split('/')[-1]}@{opsz},{w}"
                    labels.append(lab)
                    check_font(inst, lab, bad)
        elif "fvar" not in f:
            labels.append(p.split("/")[-1])
            check_font(f, labels[-1], bad)
    total = len(labels)
    every = {n: v for n, v in bad.items() if len({b[0] for b in v}) == total}
    some = {n: v for n, v in bad.items() if n not in every}
    print(f"instances checked: {total}")
    print(f"glyphs off a line in EVERY instance: {len(every)}")
    for n, v in sorted(every.items())[:60]:
        print(f"   {n}: {v[0][1]} {v[0][2]} ({v[0][3]:+} past the line) ...")
    print(f"glyphs off a line in SOME instances only (designed heights that pass near a line): {len(some)}")
    print("   " + " ".join(sorted(some))[:3000])
    return len(every)


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
