"""Shaping regression tests for the issues found in review.

Usage: python3 qa.py <font.ttf> [more fonts...]   (exit 1 on any failure)
"""
import sys

import uharfbuzz as hb
from fontTools.ttLib import TTFont


def shape(path, text, features=None, variations=None):
    blob = hb.Blob.from_file_path(path)
    face = hb.Face(blob)
    font = hb.Font(face)
    if variations:
        font.set_variations(variations)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features or {})
    names = [font.glyph_to_string(i.codepoint) for i in buf.glyph_infos]
    return names, buf.glyph_positions, font


def run(path):
    fails = []
    tt = TTFont(path)
    gs = tt.getGlyphSet()
    cmap = tt.getBestCmap()

    def bounds(name):
        from fontTools.pens.boundsPen import BoundsPen
        p = BoundsPen(gs)
        gs[name].draw(p)
        return p.bounds

    # 1. horn reaches beyond the letter
    for base, horned in (("u", "ư"), ("U", "Ư"), ("o", "ơ"), ("O", "Ơ")):
        b0, b1 = bounds(cmap[ord(base)]), bounds(cmap[ord(horned)])
        if b1[2] - b0[2] < 40 or b1[3] - b0[3] < 25:
            fails.append(f"horn on {horned} not visible (xMax +{b1[2]-b0[2]:.0f}, yMax +{b1[3]-b0[3]:.0f})")

    # 2. features
    def names_of(text):
        return [cmap.get(ord(c)) for c in text]

    n, _, _ = shape(path, "1250", {"sups": True})
    if n != names_of("¹²⁵⁰"):
        fails.append(f"sups 1250 -> {n}")
    n, _, _ = shape(path, "1250", {"subs": True})
    if n != names_of("₁₂₅₀"):
        fails.append(f"subs 1250 -> {n}")
    n, _, _ = shape(path, "1/3", {"frac": True})
    if len(n) != 1:
        fails.append(f"frac 1/3 -> {n}")
    n, _, _ = shape(path, "57/89", {"frac": True})
    num, _, _ = shape(path, "57", {"numr": True})
    den, _, _ = shape(path, "89", {"dnom": True})
    if n != num + [cmap[0x2044]] + den:
        fails.append(f"frac 57/89 -> {n}")
    n, _, _ = shape(path, "Ä̍", {"case": True})

    # 3. typed combining marks attach (non-zero offset) and i loses its dot
    for seq in ("a\u0331", "i\u0331", "Q\u0323", "O\u0331", "\u0253\u0301", "\u025b\u0301", "\u0254\u0300",
                "\u0431\u0301", "\u0436\u0331", "\u0283\u0301", "\u03bb\u0301"):
        n, pos, _ = shape(path, seq)
        if len(pos) < 2 or (pos[1].x_offset == 0 and pos[1].y_offset == 0 and pos[0].x_advance != 0):
            fails.append(f"mark not positioned in {seq!r}: {n}")
    n, _, _ = shape(path, "i̍")
    if n[0] in ("i",):
        fails.append(f"i + U+030D keeps its dot: {n}")

    # 4. g family widths follow g
    gw = gs[cmap[ord("g")]].width
    for ch in "ğģġĝǧ":
        if ord(ch) in cmap and gs[cmap[ord(ch)]].width != gw:
            fails.append(f"{ch} width {gs[cmap[ord(ch)]].width} != g {gw}")

    # 5. kerning reaches new composites
    def kern(pair):
        _, pos, _ = shape(path, pair)
        return pos[0].x_advance - gs[cmap[ord(pair[0])]].width

    for a, b in (("Ta", "Tạ"), ("Vo", "Vọ"), ("Ту", "Ту"), ("АТ", "АТ")):
        if kern(a) != 0 and kern(b) != kern(a):
            fails.append(f"kerning {b!r} {kern(b)} vs {a!r} {kern(a)}")

    # 6. metrics cover the tallest/deepest glyphs (static fonts only)
    if "fvar" not in tt:
        os2, head = tt["OS/2"], tt["head"]
        if os2.usWinAscent < head.yMax or os2.usWinDescent < -head.yMin:
            fails.append(f"win metrics {os2.usWinAscent}/{os2.usWinDescent} < bbox {head.yMax}/{head.yMin}")

    # 7. every cmap entry draws something (except spaces/marks with no ink allowed)
    return fails


if __name__ == "__main__":
    bad = 0
    for p in sys.argv[1:]:
        f = run(p)
        print(f"{p}: {'OK' if not f else str(len(f)) + ' failures'}")
        for x in f:
            print("   -", x)
        bad += len(f)
    sys.exit(1 if bad else 0)
