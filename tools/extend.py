"""Extend AE Sans with new characters, built from existing DM Sans parts.

Every new glyph is built separately in each master from that master's own
outlines and measurements, so the variable font interpolates. Geometry is
built in de-slanted space and sheared for the italic.

Usage: python3 extend.py <in.glyphs> <out.glyphs> <newglyphs.txt>
"""
import copy
import math
import sys
import unicodedata

import glyphsets
import glyphsLib
from glyphsLib.classes import GSAnchor, GSComponent, GSGlyph, GSLayer, GSNode, GSPath
from glyphsLib.types import Point

# ---------------------------------------------------------------- context


class Ctx:
    """Per-master measurements and helpers."""

    def __init__(self, font, master):
        self.font, self.m, self.mid = font, master, master.id
        self.t = math.tan(math.radians(master.italicAngle or 0))
        self.xh, self.cap = master.xHeight, master.capHeight
        # DM Sans Italic is slanted about half the x-height; working space is
        # the upright-equivalent, so de-slanting also removes this offset.
        self.ish = -self.xh / 2 * self.t
        self.asc, self.desc = master.ascender, master.descender
        self.stem_lc = self.width("l")
        self.stem_uc = self.width("I")
        self.bar = self.height("minus")  # horizontal stroke thickness
        self.mark_t = self.width("quotesingle") * 0.72
        self.below_top = self.bbox("commaaccentcomb")[3]  # top of below-marks

    # geometry of existing glyphs (de-slanted)
    def layer(self, name):
        return GLYPH[name].layers[self.mid]

    def pts(self, name):
        key = (self.mid, name)
        if key in PTS:
            return PTS[key]
        out = []
        for p in all_paths(self, name):
            out += [(n.position.x - n.position.y * self.t - self.ish, n.position.y) for n in p.nodes]
        PTS[key] = out
        return out

    def pts_on(self, name):
        out = []
        for p in all_paths(self, name):
            out += [(n.position.x - n.position.y * self.t - self.ish, n.position.y) for n in p.nodes if n.type != "offcurve"]
        return out

    def bbox(self, name):
        pts = self.pts(name)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def width(self, name):
        b = self.bbox(name)
        return b[2] - b[0]

    def height(self, name):
        b = self.bbox(name)
        return b[3] - b[1]

    def adv(self, name):
        return self.layer(name).width

    def sl(self, x, y):
        return (x + y * self.t + self.ish, y)


def all_paths(ctx, name, transform=(1, 0, 0, 1, 0, 0)):
    """Decomposed paths of a glyph in this master (slanted space)."""
    L = GLYPH[name].layers[ctx.mid]
    out = []
    for p in L.paths:
        q = clone_path(p)
        for n in q.nodes:
            n.position = Point(*apply(transform, n.position.x, n.position.y))
        out.append(q)
    for c in L.components:
        tr = compose(transform, tuple(c.transform))
        out += all_paths(ctx, c.name, tr)
    return out


def clone_path(p):
    """Copy a path without its parent links (deepcopy would copy the font)."""
    q = GSPath()
    q.closed = p.closed
    q.nodes = [GSNode(Point(n.position.x, n.position.y), nodetype=n.type, smooth=n.smooth) for n in p.nodes]
    return q


def apply(tr, x, y):
    a, b, c, d, tx, ty = tr
    return (a * x + c * y + tx, b * x + d * y + ty)


def compose(outer, inner):
    a1, b1, c1, d1, tx1, ty1 = outer
    a2, b2, c2, d2, tx2, ty2 = inner
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * tx2 + c1 * ty2 + tx1,
        b1 * tx2 + d1 * ty2 + ty1,
    )


# ---------------------------------------------------------------- drawing


def mkpath(ctx, pts):
    """pts: list of (x, y, type) in de-slanted space; closed path, made CCW."""
    p = GSPath()
    p.closed = True
    p.nodes = [GSNode(Point(*ctx.sl(x, y)), nodetype=t) for x, y, t in pts]
    on = [(n.position.x, n.position.y) for n in p.nodes]
    area = sum(on[i - 1][0] * on[i][1] - on[i][0] * on[i - 1][1] for i in range(len(on)))
    return p, area


def ccw(ctx, pts, outer=True):
    p, area = mkpath(ctx, pts)
    if (area > 0) != outer:
        p, _ = mkpath(ctx, reverse_pts(pts))
    return p


def reverse_pts(pts):
    """Reverse a closed node list keeping segment types valid."""
    # rotate so list starts with an on-curve node, then reverse segments
    segs, cur = [], []
    start = next(i for i, p in enumerate(pts) if p[2] != "offcurve")
    seq = pts[start + 1 :] + pts[: start + 1]
    for p in seq:
        cur.append(p)
        if p[2] != "offcurve":
            segs.append(cur)
            cur = []
    first = pts[start]
    out, prev = [], first
    nodes = [first] + [s[-1] for s in segs]
    # nodes[i] -> nodes[i+1] uses segs[i]
    rev = []
    for i in range(len(segs) - 1, -1, -1):
        s = segs[i]
        frm = nodes[i]
        offs = s[:-1][::-1]
        typ = s[-1][2]
        rev.append(offs + [(frm[0], frm[1], typ)])
    for s in rev:
        out += s
    return out


def rect(ctx, x0, y0, x1, y1, outer=True):
    return ccw(ctx, [(x0, y0, "line"), (x1, y0, "line"), (x1, y1, "line"), (x0, y1, "line")], outer)


def poly(ctx, pts, outer=True):
    return ccw(ctx, [(x, y, "line") for x, y in pts], outer)


def arc_pts(cx, cy, r, a0, a1, first=True):
    """Cubic approximation of a circular arc from a0 to a1 (degrees)."""
    n = max(1, math.ceil(abs(a1 - a0) / 90))
    da = math.radians((a1 - a0) / n)
    k = 4 / 3 * math.tan(da / 4)
    out = []
    a = math.radians(a0)
    if first:
        out.append((cx + r * math.cos(a), cy + r * math.sin(a), "line"))
    for _ in range(n):
        b = a + da
        p0 = (cx + r * math.cos(a), cy + r * math.sin(a))
        p3 = (cx + r * math.cos(b), cy + r * math.sin(b))
        out.append((p0[0] - k * r * math.sin(a), p0[1] + k * r * math.cos(a), "offcurve"))
        out.append((p3[0] + k * r * math.sin(b), p3[1] - k * r * math.cos(b), "offcurve"))
        out.append((p3[0], p3[1], "curve"))
        a = b
    return out


def arc_stroke(ctx, cx, cy, r, thick, a0, a1):
    outer = arc_pts(cx, cy, r + thick / 2, a0, a1)
    inner = arc_pts(cx, cy, r - thick / 2, a1, a0)
    pts = outer + inner
    return ccw(ctx, pts)


def ellipse(ctx, cx, cy, rx, ry, outer=True):
    pts = arc_pts(0, 0, 1, 0, 360)[:-1]
    pts = [(cx + x * rx, cy + y * ry, t) for x, y, t in pts]
    pts[0] = (pts[0][0], pts[0][1], "curve")
    return ccw(ctx, pts, outer)


def comp(name, tr=(1, 0, 0, 1, 0, 0)):
    c = GSComponent(name)
    c.transform = list(tr)
    return c


def shift(ctx, dx, dy):
    """Translation in de-slanted space expressed in slanted space."""
    return (1, 0, 0, 1, dx + dy * ctx.t, dy)


def mirror_x(ctx, axis_x):
    """Mirror about vertical (italic: slanted) axis at de-slanted x=axis_x."""
    return (-1, 0, 2 * ctx.t, 1, 2 * (axis_x + ctx.ish), 0)


def rotate180(ctx, cx, cy):
    """Rotate 180 degrees about de-slanted point (cx, cy)."""
    sx, sy = ctx.sl(cx, cy)
    return (-1, 0, 0, -1, 2 * sx, 2 * sy)


# ---------------------------------------------------------------- glyph registry

NEW = []  # names of glyphs added


NICE = {}


def nice_name(cp):
    if cp not in NICE:
        NICE[cp] = _nice_name(cp)
    return NICE[cp]


def _nice_name(cp):
    try:
        from glyphsLib.glyphdata import get_glyph

        g = get_glyph(chr(cp))
        if g and g.name and g.name.isascii() and g.name.replace(".", "").replace("_", "").isalnum() \
                and not g.name.startswith("uni") and g.name not in FONT_NAMES:
            return g.name
    except Exception:
        pass
    return f"uni{cp:04X}"


FONT_NAMES = set()


def add_glyph(font, name, cp, build, cat=None):
    """build(ctx) -> dict(width, paths=[], comps=[], anchors={})."""
    if name in GLYPH or (cp is not None and cp in CPS):
        return
    results = {}
    for m in font.masters:
        ctx = CTX[m.id]
        r = build(ctx)
        if r is None:
            return
        results[m.id] = r
    for mid_, r in results.items():
        for p in r.get("paths", []):
            nodes = p.nodes
            for i, nd in enumerate(nodes):
                q = nodes[i - 1]
                if nd.type != "offcurve" and q.type != "offcurve" and abs(q.position.x - nd.position.x) < 1 and abs(q.position.y - nd.position.y) < 1:
                    DEGENERATE.append(name)
    g = GSGlyph(name)
    if cp is not None:
        g.unicode = f"{cp:04X}"
        CPS.add(cp)
        uc = unicodedata.category(chr(cp))
        if not cat and uc[0] == "L":
            cat = ("Letter", {"Lu": "Uppercase", "Ll": "Lowercase"}.get(uc, None))
        if not cat and uc[0] == "M":
            cat = ("Mark", "Nonspacing")
    elif name.endswith(".case") and "comb" in name:
        cat = ("Mark", "Nonspacing")
    if cat:
        g.category, g.subCategory = cat
    font.glyphs.append(g)
    for m in font.masters:
        r = results[m.id]
        L = GSLayer()
        L.layerId = L.associatedMasterId = m.id
        L.name = m.name
        L.width = round(r["width"])
        L.paths = r.get("paths", [])
        L.components = r.get("comps", [])
        for an, (x, y) in r.get("anchors", {}).items():
            L.anchors.append(GSAnchor(an, Point(*CTX[m.id].sl(x, y))))
        g.layers.append(L)
    FONT_NAMES.add(name)
    GLYPH[name] = g
    NEW.append(name)


CTX = {}
CPS = set()
KERNLIKE = {}  # glyph -> (left-side reference glyph, right-side reference glyph)
DEGENERATE = []
GLYPH = {}
PTS = {}

# ---------------------------------------------------------------- anchors


def anchor(ctx, name, an):
    """Anchor position (de-slanted) with bbox fallback."""
    L = ctx.layer(name)
    for a in L.anchors:
        if a.name == an:
            return ((a.position.x - a.position.y * ctx.t - ctx.ish), a.position.y)
    x0, y0, x1, y1 = ctx.bbox(name)
    cx = (x0 + x1) / 2
    if an == "top":
        return (cx, top_line(ctx, y1))
    if an == "bottom":
        return (cx, 0)
    if an == "_top":
        return (cx, ctx.xh)
    if an == "_bottom":
        return (cx, 0)
    if an == "ogonek":
        return (cx + (x1 - x0) * 0.12, 0)
    if an == "center":
        return (cx, (y0 + y1) / 2)
    raise KeyError(an)


def top_line(ctx, y1):
    for v in (ctx.xh, ctx.cap, ctx.asc):
        if abs(y1 - v) <= 16:
            return v
    return y1


def mark_top(ctx, mark):
    """Where the next stacked mark attaches."""
    L = ctx.layer(mark)
    for a in L.anchors:
        if a.name == "top":
            return ((a.position.x - a.position.y * ctx.t - ctx.ish), a.position.y)
    x0, y0, x1, y1 = ctx.bbox(mark)
    _x, _y = anchor(ctx, mark, "_top")
    return (_x, y1)


# ---------------------------------------------------------------- marks


def build_marks(font):
    def below_from(above):
        def b(ctx):
            x0, y0, x1, y1 = ctx.bbox(above)
            ax, ay = anchor(ctx, above, "_top")
            dy = ctx.below_top - y1
            return dict(
                width=ctx.adv(above),
                comps=[comp(above, shift(ctx, 0, dy))],
                anchors={"_bottom": (ax, 0)},
            )

        return b

    for name, cp, src in [
        ("dotbelowcomb", 0x0323, "dotaccentcomb"),
        ("dieresisbelowcomb", 0x0324, "dieresiscomb"),
        ("ringbelowcomb", 0x0325, "ringcomb"),
        ("circumflexbelowcomb", 0x032D, "circumflexcomb"),
        ("brevebelowcomb", 0x032E, "brevecomb"),
        ("tildebelowcomb", 0x0330, "tildecomb"),
        ("macronbelowcomb", 0x0331, "macroncomb"),
    ]:
        add_glyph(font, name, cp, below_from(src), ("Mark", "Nonspacing"))

    def inv_breve(src, below):
        def b(ctx):
            x0, y0, x1, y1 = ctx.bbox(src)
            ax, ay = anchor(ctx, src, "_top")
            tr = rotate180(ctx, (x0 + x1) / 2, (y0 + y1) / 2)
            if below:
                tr = compose(shift(ctx, 0, ctx.below_top - y1), tr)
                return dict(width=ctx.adv(src), comps=[comp(src, tr)], anchors={"_bottom": (ax, 0)})
            return dict(width=ctx.adv(src), comps=[comp(src, tr)], anchors={"_top": (ax, ay)})

        return b

    add_glyph(font, "breveinvertedcomb", 0x0311, inv_breve("brevecomb", False), ("Mark", "Nonspacing"))
    add_glyph(font, "breveinvertedcomb.case", None, inv_breve("brevecomb.case", False), ("Mark", "Nonspacing"))
    add_glyph(font, "breveinvertedbelowcomb", 0x032F, inv_breve("brevecomb", True), ("Mark", "Nonspacing"))

    def dblgrave(src):
        def b(ctx):
            w = ctx.adv(src)
            ax, ay = anchor(ctx, src, "_top")
            gap = w * 0.62
            return dict(
                width=w + gap,
                comps=[comp(src, shift(ctx, 0, 0)), comp(src, shift(ctx, gap, 0))],
                anchors={"_top": (ax + gap / 2, ay)},
            )

        return b

    add_glyph(font, "dblgravecomb", 0x030F, dblgrave("gravecomb"), ("Mark", "Nonspacing"))
    add_glyph(font, "dblgravecomb.case", None, dblgrave("gravecomb.case"), ("Mark", "Nonspacing"))

    def vline(case, below):
        def b(ctx):
            t = ctx.mark_t
            h = 170
            w = t + 60
            if below:
                y1 = ctx.below_top
                return dict(width=w, paths=[rect(ctx, 30, y1 - h, 30 + t, y1)], anchors={"_bottom": (30 + t / 2, 0)})
            base = ctx.cap if case else ctx.xh
            y0 = base + 50
            return dict(width=w, paths=[rect(ctx, 30, y0, 30 + t, y0 + h)], anchors={"_top": (30 + t / 2, base)})

        return b

    add_glyph(font, "verticallineabovecomb", 0x030D, vline(False, False), ("Mark", "Nonspacing"))
    add_glyph(font, "verticallineabovecomb.case", None, vline(True, False), ("Mark", "Nonspacing"))
    add_glyph(font, "verticallinebelowcomb", 0x0329, vline(False, True), ("Mark", "Nonspacing"))

    def comma_above(right):
        def b(ctx):
            src = "commaturnedabovecomb"
            x0, y0, x1, y1 = ctx.bbox(src)
            ax, ay = anchor(ctx, src, "_top")
            tr = rotate180(ctx, (x0 + x1) / 2, (y0 + y1) / 2)
            a = (ax - 180, ay) if right else (ax, ay)
            return dict(width=ctx.adv(src), comps=[comp(src, tr)], anchors={"_top": a})

        return b

    add_glyph(font, "commaabovecomb", 0x0313, comma_above(False), ("Mark", "Nonspacing"))
    add_glyph(font, "commaaboverightcomb", 0x0315, comma_above(True), ("Mark", "Nonspacing"))

    def dot_right(ctx):
        ax, ay = anchor(ctx, "dotaccentcomb", "_top")
        return dict(width=ctx.adv("dotaccentcomb"), comps=[comp("dotaccentcomb")], anchors={"_top": (ax - 190, ay)})

    add_glyph(font, "dotaboverightcomb", 0x0358, dot_right, ("Mark", "Nonspacing"))

    def lowline(ctx):
        t = ctx.bar * 0.8
        y1 = ctx.below_top - 10
        return dict(width=500, paths=[rect(ctx, 0, y1 - t, 500, y1)], anchors={"_bottom": (250, 0)})

    add_glyph(font, "lowlinecomb", 0x0332, lowline, ("Mark", "Nonspacing"))

    def strokeshort(ctx):
        t = ctx.bar * 0.85
        y = ctx.xh / 2
        return dict(width=300, paths=[rect(ctx, 0, y - t / 2, 300, y + t / 2)], anchors={"_center": (150, ctx.xh / 2)})

    add_glyph(font, "strokeshortcomb", 0x0335, strokeshort, ("Mark", "Nonspacing"))

    # hook above (Vietnamese): small question-mark curl
    def hook(case):
        def b(ctx):
            t = ctx.mark_t * 0.92
            base = ctx.cap if case else ctx.xh
            r = 52 + t * 0.15
            cx = 90
            cy = base + 60 + t + r + 8
            p1 = arc_stroke(ctx, cx, cy, r, t, 180, -90)
            tail = rect(ctx, cx - t / 2, base + 60, cx + t / 2, cy - r + t / 2)
            return dict(width=180, paths=[p1, tail], anchors={"_top": (cx, base), "top": (cx, cy + r + t / 2)})

        return b

    add_glyph(font, "hookabovecomb", 0x0309, hook(False), ("Mark", "Nonspacing"))
    add_glyph(font, "hookabovecomb.case", None, hook(True), ("Mark", "Nonspacing"))

    # horn: short stroke rising from the top right of o/u
    def horn(ctx):
        t = ctx.stem_lc * 0.82
        r = 62 + t * 0.45
        # root at the origin, leaves horizontally to the right, ends pointing up
        return dict(width=0, paths=[arc_stroke(ctx, 0, r, r, t, -100, 40)], anchors={"_topright": (0, 0)})

    add_glyph(font, "horncomb", 0x031B, horn, ("Mark", "Nonspacing"))


# ---------------------------------------------------------------- composites

COMBINING = {
    0x0300: "gravecomb", 0x0301: "acutecomb", 0x0302: "circumflexcomb", 0x0303: "tildecomb",
    0x0304: "macroncomb", 0x0306: "brevecomb", 0x0307: "dotaccentcomb", 0x0308: "dieresiscomb",
    0x0309: "hookabovecomb", 0x030A: "ringcomb", 0x030B: "hungarumlautcomb", 0x030C: "caroncomb",
    0x030D: "verticallineabovecomb", 0x030F: "dblgravecomb", 0x0311: "breveinvertedcomb",
    0x0313: "commaabovecomb", 0x031B: "horncomb", 0x0323: "dotbelowcomb", 0x0324: "dieresisbelowcomb",
    0x0325: "ringbelowcomb", 0x0326: "commaaccentcomb", 0x0327: "cedillacomb", 0x0328: "ogonekcomb",
    0x0329: "verticallinebelowcomb", 0x032D: "circumflexbelowcomb", 0x032E: "brevebelowcomb",
    0x0330: "tildebelowcomb", 0x0331: "macronbelowcomb",
}
BELOW = {0x0323, 0x0324, 0x0325, 0x0326, 0x0327, 0x0329, 0x032D, 0x032E, 0x0330, 0x0331}


def cmap_names(font):
    return {int(g.unicode, 16): g.name for g in GLYPH.values() if g.unicode}


def decompose(cp, cmap):
    d = unicodedata.decomposition(chr(cp))
    if not d or d.startswith("<"):
        return None
    parts = [int(x, 16) for x in d.split()]
    if parts[0] not in cmap:
        sub = decompose(parts[0], cmap)
        if not sub:
            return None
        parts = sub + parts[1:]
    return parts


def build_composite(font, cp, cmap):
    parts = decompose(cp, cmap)
    if not parts or parts[0] not in cmap:
        return False
    base = cmap[parts[0]]
    marks = parts[1:]
    if any(m not in COMBINING for m in marks):
        return False
    upper = chr(parts[0]).isupper()
    if base in ("i", "j") and any(m not in BELOW for m in marks):
        base = {"i": "idotless", "j": "jdotless"}[base]
        if base not in GLYPH:
            base = {"idotless": "dotlessi", "jdotless": "dotlessj"}[base]
    names = []
    for m in marks:
        n = COMBINING[m]
        if upper and m not in BELOW and n + ".case" in GLYPH:
            n += ".case"
        names.append(n)
    if any(n not in GLYPH for n in names):
        return False

    def b(ctx):
        comps = [comp(base)]
        width = ctx.adv(base)
        top = anchor(ctx, base, "top")
        bottom = anchor(ctx, base, "bottom")
        for m, n in zip(marks, names):
            if m == 0x031B:  # horn: root inside the top-right of the bowl/stem
                x0, y0, x1, y1 = ctx.bbox(base)
                t = ctx.stem_lc * 0.82
                r = 62 + t * 0.45
                hgt = ctx.cap if upper else ctx.xh
                round_ = base[0] in "Oo"
                hx = x1 - (t * 0.9 if round_ else t * 0.55)
                hy = hgt * ((0.9 if upper else 0.86) if round_ else 0.9)
                comps.append(comp(n, shift(ctx, hx, hy)))
                reach = hx + r + t / 2
                width = max(width, reach + (ctx.adv(base) - x1) * 0.6)
                continue
            if m == 0x0328:
                ax, ay = anchor(ctx, base, "ogonek")
                mx, my = anchor(ctx, n, "_bottom") if any(a.name == "_bottom" for a in ctx.layer(n).anchors) else (0, 0)
                comps.append(comp(n, shift(ctx, ax - mx - (ctx.bbox(n)[2] - mx) * 0.5, ay - my)))
                continue
            if m in BELOW:
                mx, my = anchor(ctx, n, "_bottom")
                comps.append(comp(n, shift(ctx, bottom[0] - mx, bottom[1] - my)))
                bottom = (bottom[0], bottom[1] - (ctx.below_top - ctx.bbox(n)[1]) - 40)
                continue
            mx, my = anchor(ctx, n, "_top")
            dx, dy = top[0] - mx, top[1] - my
            comps.append(comp(n, shift(ctx, dx, dy)))
            nx, ny = mark_top(ctx, n)
            top = (nx + dx, ny + dy + 20)
        return dict(width=width, comps=comps, anchors={"top": top, "bottom": bottom})

    add_glyph(font, nice_name(cp), cp, b)
    return True


# ---------------------------------------------------------------- special letters


def bar_through(base, ypos, x0f, x1f, thick=1.0, ref="stem"):
    """Base glyph plus a horizontal bar. ypos: absolute or callable(ctx)."""

    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        y = ypos(ctx) if callable(ypos) else ypos
        t = ctx.bar * thick
        x0, x1 = x0f(ctx, X0, X1), x1f(ctx, X0, X1)
        extra = max(0, x1 - X1 - (ctx.adv(base) - X1) + 20)
        lsb_extra = max(0, -x0 + 15)
        comps = [comp(base, shift(ctx, lsb_extra, 0))]
        paths = [rect(ctx, x0 + lsb_extra, y - t / 2, x1 + lsb_extra, y + t / 2)]
        return dict(width=ctx.adv(base) + extra + lsb_extra, comps=comps, paths=paths)

    return b


def stem_bar(base, ypos, reach=0.55, thick=0.9):
    """Short bar across the left stem (ƀ, Ƀ, Ᵽ, ɨ ...)."""

    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        stem = ctx.stem_uc if base[0].isupper() else ctx.stem_lc
        cx = X0 + stem / 2
        half = stem / 2 + ctx.stem_lc * reach + 40
        x0 = cx - half
        lsb = max(0, 15 - x0)
        y = ypos(ctx) if callable(ypos) else ypos
        t = ctx.bar * thick
        return dict(
            width=ctx.adv(base) + lsb,
            comps=[comp(base, shift(ctx, lsb, 0))],
            paths=[rect(ctx, x0 + lsb, y - t / 2, cx + half + lsb, y + t / 2)],
        )

    return b


def centred_bar(base, ypos, half_w, thick=0.9):
    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        cx = (X0 + X1) / 2
        hw = half_w(ctx, X0, X1) if callable(half_w) else half_w
        lsb = max(0, 15 - (cx - hw))
        y = ypos(ctx) if callable(ypos) else ypos
        t = ctx.bar * thick
        w = max(ctx.adv(base), cx + hw + 15) + lsb
        return dict(width=w, comps=[comp(base, shift(ctx, lsb, 0))], paths=[rect(ctx, cx - hw + lsb, y - t / 2, cx + hw + lsb, y + t / 2)])

    return b


def diag_stroke(base, top_y=None):
    """Diagonal stroke from bottom-left to top-right through the glyph."""

    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        t = ctx.bar * 0.95
        yb, yt = Y0 - 40, (top_y(ctx) if top_y else Y1 + 40)
        xb, xt = X0 + (X1 - X0) * 0.12, X1 - (X1 - X0) * 0.12
        dx, dy = xt - xb, yt - yb
        L = math.hypot(dx, dy)
        hx = t / 2 * dy / L / (dy / L)  # horizontal half thickness
        hx = t / 2 / (dy / L)
        return dict(
            width=ctx.adv(base),
            comps=[comp(base)],
            paths=[poly(ctx, [(xb - hx, yb), (xb + hx, yb), (xt + hx, yt), (xt - hx, yt)])],
        )

    return b


def transformed(base, kind, about="x"):
    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        w = ctx.adv(base)
        if kind == "mirror":
            tr = mirror_x(ctx, w / 2)
        else:
            cy = {"x": ctx.xh / 2, "cap": ctx.cap / 2}[about]
            tr = rotate180(ctx, w / 2, cy)
        return dict(width=w, comps=[comp(base, tr)])

    return b


def alias(base, dx=0, dy=0, extra_w=0):
    def b(ctx):
        return dict(width=ctx.adv(base) + extra_w, comps=[comp(base, shift(ctx, dx, dy))])

    return b


def truncate_stem(ctx, name, y_from, y_to, xmin=None, xmax=None):
    """Decomposed outline of `name` with nodes at y_from moved to y_to."""
    paths = all_paths(ctx, name)
    for p in paths:
        for n in p.nodes:
            x, y = (n.position.x - n.position.y * ctx.t - ctx.ish), n.position.y
            if abs(y - y_from) < 1 and (xmin is None or xmin - 1 <= x <= xmax + 1):
                n.position = Point(*ctx.sl(x, y_to))
    return paths


def stem_hook(base, where, curl):
    """Lowercase letter whose stem ends in a hook (ɓ ɗ ƙ ɦ ƥ ƭ ɲ Ƒ Ɲ).
    where: 'top-left', 'top-right' stem; 'bottom-left' stem. curl: 'right'/'left'."""

    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        stem = ctx.stem_uc if base[0].isupper() else ctx.stem_lc
        sx0 = X0 if "left" in where else X1 - stem
        sx1 = sx0 + stem
        r = max(70, stem * 1.05)
        t = stem
        if where.startswith("top"):
            # highest y with two on-curve nodes in the stem region = stem top
            on = [p_ for p_ in ctx.pts_on(base)]
            span = max(stem * 2.6, (X1 - X0) * 0.45)
            region = (lambda x: x < X0 + span) if "left" in where else (lambda x: x > X1 - span)
            levels = {}
            for x, y in on:
                if region(x):
                    levels.setdefault(round(y), []).append(x)
            y_from = max(y for y, xs in levels.items() if len(xs) >= 2)
            sx0, sx1 = min(levels[y_from]), max(levels[y_from])
            stem = sx1 - sx0
            t = stem
            scx = (sx0 + sx1) / 2
            top = ctx.asc
            cy = top - r - t / 2
            paths = truncate_stem(ctx, base, y_from, cy + 3, sx0, sx1)
            if curl == "right":
                paths.append(arc_stroke(ctx, scx + r, cy, r, t, 180, 35))
            else:
                paths.append(arc_stroke(ctx, scx - r, cy, r, t, 0, 145))
            reach = scx + r + r * 0.82 + t / 2 if curl == "right" else 0
            w = max(ctx.adv(base), reach + 30)
            return dict(width=w, paths=paths)
        # bottom-left: stem extends down and curls left like j
        scx = (sx0 + sx1) / 2
        y_from = 0
        bot = ctx.desc + 10
        cy = bot + r + t / 2
        paths = truncate_stem(ctx, base, y_from, cy - 3, sx0, sx1)
        paths.append(arc_stroke(ctx, scx - r, cy, r, t, 0, -145))
        lsb = max(0, 20 - (scx - r - r * 0.82 - t / 2))
        for p in paths:
            for n in p.nodes:
                n.position = Point(n.position.x + lsb, n.position.y)
        return dict(width=ctx.adv(base) + lsb, paths=paths)

    return b


def scaled(src, scale, y_base, stem_ratio, x_pad=0.0):
    """Glyph scaled down with weight compensation (superiors, modifiers)."""

    def b(ctx):
        paths = interpolate_heavier(ctx, src, stem_ratio / scale)
        if paths is None:
            return None
        x0, y0, x1, y1 = ctx.bbox(src)
        sb_l = x0 * scale
        out = []
        for p in paths:
            q = clone_path(p)
            for n in q.nodes:
                X, Y = (n.position.x - n.position.y * ctx.t - ctx.ish), n.position.y
                X, Y = X * scale, Y * scale + y_base(ctx)
                n.position = Point(*ctx.sl(X, Y))
            out.append(q)
        return dict(width=ctx.adv(src) * scale + x_pad, paths=out)

    return b


def interpolate_heavier(ctx, name, factor):
    """Paths of `name` interpolated along weight so stems are `factor` x this master's."""
    font = ctx.font
    row = [m for m in font.masters if m.axes[0] == ctx.m.axes[0]]
    row.sort(key=lambda m: m.axes[1])
    ws = [m.axes[1] for m in row]
    stems = [CTX[m.id].stem_lc for m in row]
    target = ctx.stem_lc * factor
    # piecewise-linear inverse of stem(w), extrapolating past the ends
    for i in range(len(row) - 1):
        if stems[i] <= target <= stems[i + 1] or i == len(row) - 2:
            s0, s1, w0, w1 = stems[i], stems[i + 1], ws[i], ws[i + 1]
            break
    if target < stems[0]:
        s0, s1, w0, w1 = stems[0], stems[1], ws[0], ws[1]
    w = w0 + (target - s0) * (w1 - w0) / (s1 - s0)
    # limited extrapolation: far past the heaviest master outlines collapse
    w = max(ws[0], min(w, ws[-1] + 0.15 * (ws[-1] - ws[-2])))
    # pick bracketing masters for w
    for i in range(len(row) - 1):
        if w <= ws[i + 1] or i == len(row) - 2:
            a, bm = row[i], row[i + 1]
            break
    f = (w - a.axes[1]) / (bm.axes[1] - a.axes[1])
    pa = all_paths(CTX[a.id], name)
    pb = all_paths(CTX[bm.id], name)
    if [len(p.nodes) for p in pa] != [len(p.nodes) for p in pb]:
        return None
    out = []
    for p, q in zip(pa, pb):
        r = clone_path(p)
        for n, nb in zip(r.nodes, q.nodes):
            n.position = Point(
                n.position.x + (nb.position.x - n.position.x) * f,
                n.position.y + (nb.position.y - n.position.y) * f,
            )
        out.append(r)
    return out


def glottal(ctx):
    # question mark without its dot
    paths = [clone_path(p) for p in ctx.layer("question").paths]
    return dict(width=ctx.adv("question"), paths=paths)


def shapes(font):
    def sq(size, filled, dy=0):
        def b(ctx):
            s = size
            y0 = (ctx.xh - s) / 2 + dy
            x0 = 60
            ps = [rect(ctx, x0, y0, x0 + s, y0 + s)]
            if not filled:
                t = ctx.stem_lc * 0.7
                ps.append(rect(ctx, x0 + t, y0 + t, x0 + s - t, y0 + s - t, outer=False))
            return dict(width=s + 120, paths=ps)

        return b

    def tri(size, filled, direction):
        def b(ctx):
            s = size
            cx, cy = 60 + s / 2, ctx.xh / 2
            h = s * 0.9
            base = {
                "up": [(cx - s / 2, cy - h / 2), (cx + s / 2, cy - h / 2), (cx, cy + h / 2)],
                "down": [(cx - s / 2, cy + h / 2), (cx, cy - h / 2), (cx + s / 2, cy + h / 2)],
                "right": [(cx - h / 2, cy - s / 2), (cx + h / 2, cy), (cx - h / 2, cy + s / 2)],
                "left": [(cx + h / 2, cy - s / 2), (cx + h / 2, cy + s / 2), (cx - h / 2, cy)],
            }[direction]
            ps = [poly(ctx, base)]
            if not filled:
                t = ctx.stem_lc * 0.7
                # inset towards centroid
                gx, gy = sum(p[0] for p in base) / 3, sum(p[1] for p in base) / 3
                k = 1 - 2.2 * t / s
                inner = [(gx + (x - gx) * k, gy + (y - gy) * k) for x, y in base]
                ps.append(poly(ctx, inner, outer=False))
            return dict(width=s + 120, paths=ps)

        return b

    def circ(size, filled):
        def b(ctx):
            r = size / 2
            cx, cy = 60 + r, ctx.xh / 2
            ps = [ellipse(ctx, cx, cy, r, r)]
            if not filled:
                t = ctx.stem_lc * 0.7
                ps.append(ellipse(ctx, cx, cy, r - t, r - t, outer=False))
            return dict(width=size + 120, paths=ps)

        return b

    def diamond(size, filled):
        def b(ctx):
            r = size / 2
            cx, cy = 60 + r, ctx.xh / 2
            base = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            ps = [poly(ctx, base)]
            if not filled:
                t = ctx.stem_lc * 0.7 * 1.41
                k = 1 - t / r
                ps.append(poly(ctx, [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in base], outer=False))
            return dict(width=size + 120, paths=ps)

        return b

    big, small = 560, 330
    items = [
        (0x25A0, sq(big, True)), (0x25A1, sq(big, False)), (0x25AA, sq(small, True)), (0x25AB, sq(small, False)),
        (0x25B2, tri(big, True, "up")), (0x25B3, tri(big, False, "up")), (0x25B4, tri(small, True, "up")), (0x25B5, tri(small, False, "up")),
        (0x25B6, tri(big, True, "right")), (0x25B7, tri(big, False, "right")), (0x25B8, tri(small, True, "right")), (0x25B9, tri(small, False, "right")),
        (0x25BC, tri(big, True, "down")), (0x25BD, tri(big, False, "down")), (0x25BE, tri(small, True, "down")), (0x25BF, tri(small, False, "down")),
        (0x25C0, tri(big, True, "left")), (0x25C1, tri(big, False, "left")), (0x25C2, tri(small, True, "left")), (0x25C3, tri(small, False, "left")),
        (0x25C6, diamond(big, True)), (0x25C7, diamond(big, False)),
        (0x25CB, circ(big, False)), (0x25CF, circ(big, True)), (0x25E6, circ(small * 0.8, False)),
    ]
    for cp, fn in items:
        add_glyph(font, nice_name(cp), cp, fn, ("Symbol", "Geometry"))

    def emptyset(ctx):
        r = 270
        cx, cy = 60 + r + 20, ctx.cap / 2
        t = ctx.stem_lc * 0.95
        ps = [ellipse(ctx, cx, cy, r, r), ellipse(ctx, cx, cy, r - t, r - t, outer=False)]
        yb, yt = cy - r - 60, cy + r + 60
        xb, xt = cx - r * 0.75, cx + r * 0.75
        L = math.hypot(xt - xb, yt - yb)
        hx = t / 2 / ((yt - yb) / L)
        ps.append(poly(ctx, [(xb - hx, yb), (xb + hx, yb), (xt + hx, yt), (xt - hx, yt)]))
        return dict(width=2 * r + 160, paths=ps)

    add_glyph(font, "emptyset", 0x2205, emptyset, ("Symbol", "Math"))

    def angle(left):
        def b(ctx):
            x0, y0, x1, y1 = ctx.bbox("parenleft")
            t = ctx.stem_lc * 0.95
            h = y1 - y0
            depth = h * 0.27
            xa, xb = 80, 80 + depth
            pts_l = [(xb, y1), (xa, (y0 + y1) / 2), (xb, y0)]
            hx = t / 2 / math.cos(math.atan2(depth, h / 2))
            outer = [(xb + hx * 0.0, y1), (xb - 2 * hx, y1), (xa - hx * 0.0 - 0, (y0 + y1) / 2), (xb - 2 * hx, y0), (xb, y0), (xa + 2 * hx, (y0 + y1) / 2)]
            if not left:
                w = depth + 160 + 2 * hx
                outer = [(w - x, y) for x, y in outer]
            return dict(width=depth + 160 + 2 * hx, paths=[poly(ctx, outer)])

        return b

    add_glyph(font, "angleleft", 0x27E8, angle(True), ("Punctuation", "Parenthesis"))
    add_glyph(font, "angleright", 0x27E9, angle(False), ("Punctuation", "Parenthesis"))


def build_specials(font):
    xh = lambda f: (lambda c: c.xh * f)
    cap = lambda f: (lambda c: c.cap * f)
    asc = lambda f: (lambda c: c.asc * f)

    # mirrored / turned
    for cp, base, kind, about in [
        (0x0186, "C", "mirror", None), (0x0254, "c", "mirror", None), (0x018E, "E", "mirror", None),
        (0x01DD, "e", "rotate", "x"), (0x0250, "a", "rotate", "x"), (0x2C6F, "A", "rotate", "cap"),
        (0x028C, "v", "rotate", "x"), (0x0245, "V", "rotate", "cap"), (0x026F, "m", "rotate", "x"),
        (0x019C, "M", "rotate", "cap"), (0x0265, "h", "rotate", "x"), (0x2144, "Y", "rotate", "cap"),
    ]:
        add_glyph(font, nice_name(cp), cp, transformed(base, kind, about))
    add_glyph(font, nice_name(0x0251), 0x0251, alias("a.ss02"))

    # glottal stops
    add_glyph(font, "glottalstop", 0x0294, glottal)
    add_glyph(font, "Glottalstop", 0x0241, alias("glottalstop"))
    add_glyph(font, "glottalstopreversed", 0x0295, transformed("glottalstop", "mirror"))
    add_glyph(font, "glottalstopsmall", 0x0242, scaled("glottalstop", 0.74, lambda c: 0, 1.0, 10))

    # clicks and modifier punctuation
    add_glyph(font, "clickdental", 0x01C0, alias("l"))
    add_glyph(font, "clicklateral", 0x01C1, lambda c: dict(width=c.adv("l") * 2 - 70, comps=[comp("l"), comp("l", shift(c, c.adv("l") - 70, 0))]))
    add_glyph(font, "clickalveolar", 0x01C2, (lambda c: dict(
        width=c.adv("l") + 160,
        comps=[comp("l", shift(c, 80, 0))],
        paths=[rect(c, 30, c.cap * 0.36 - c.bar / 2, c.adv("l") + 130, c.cap * 0.36 + c.bar / 2),
               rect(c, 30, c.cap * 0.6 - c.bar / 2, c.adv("l") + 130, c.cap * 0.6 + c.bar / 2)])))
    add_glyph(font, "clickretroflex", 0x01C3, alias("exclam"))
    add_glyph(font, "primemod", 0x02B9, lambda c: dict(width=c.adv("quotesingle"), comps=[comp("quotesingle", (1, 0, 0.26, 1, -150, 0))]))
    add_glyph(font, "prime", 0x2032, alias("primemod"))
    add_glyph(font, "second", 0x2033, lambda c: dict(width=c.adv("quotesingle") * 1.7, comps=[comp("primemod"), comp("primemod", shift(c, c.adv("quotesingle") * 0.7, 0))]))
    add_glyph(font, "dblverticalbar", 0x2016, lambda c: dict(width=c.adv("bar") * 1.6, comps=[comp("bar"), comp("bar", shift(c, c.adv("bar") * 0.6, 0))]))
    add_glyph(font, "verticallinemod", 0x02C8, lambda c: dict(width=c.mark_t + 120, paths=[rect(c, 60, c.cap - 170, 60 + c.mark_t, c.asc + 20)]))
    add_glyph(font, "minusmod", 0x02D7, alias("minus"))
    add_glyph(font, "commaturnedmod", 0x02BB, alias("quoteleft"))
    add_glyph(font, "apostrophemod", 0x02BC, alias("quoteright"))
    add_glyph(font, "dblapostrophemod", 0x02EE, alias("quotedblright"))
    add_glyph(font, "colonmod", 0xA789, alias("colon"))
    add_glyph(font, "equalmod", 0xA78A, alias("equal"))
    add_glyph(font, "Saltillo", 0xA78B, alias("quotesingle"))
    add_glyph(font, "saltillo", 0xA78C, alias("quotesingle"))

    # small capital I
    def small_I(height):
        def b(ctx):
            s = ctx.stem_lc
            H = height(ctx)
            w = s + 2 * 95
            t = ctx.bar * 0.95
            x = 40
            return dict(width=w + 80, paths=[rect(ctx, x + 95, 0, x + 95 + s, H), rect(ctx, x, 0, x + w, t), rect(ctx, x, H - t, x + w, H)])

        return b

    add_glyph(font, "Ismall", 0x026A, small_I(lambda c: c.xh))
    add_glyph(font, "Ismallcap", 0xA7AE, small_I(lambda c: c.cap))

    # kra: k with ascender cut to x-height
    def kra(ctx):
        X0, Y0, X1, Y1 = ctx.bbox("k")
        return dict(width=ctx.adv("k"), paths=truncate_stem(ctx, "k", Y1, ctx.xh, X0, X0 + ctx.stem_lc))

    add_glyph(font, "kgreenlandic", 0x0138, kra)

    # barred letters
    mid = lambda f: (lambda c, X0, X1: X0 + (X1 - X0) * f)
    add_glyph(font, "Tbar", 0x0166, centred_bar("T", cap(0.48), lambda c, a, b: c.stem_uc / 2 + 140))
    add_glyph(font, "tbar", 0x0167, stem_bar("t", xh(0.42), reach=0.9))
    add_glyph(font, "bstroke", 0x0180, stem_bar("b", asc(0.8), reach=1.0))
    add_glyph(font, "Bstroke", 0x0243, stem_bar("B", cap(0.5), reach=0.8))
    add_glyph(font, "Istroke", 0x0197, centred_bar("I", cap(0.5), lambda c, a, b: c.stem_uc / 2 + 120))
    add_glyph(font, "istroke", 0x0268, centred_bar("i", xh(0.5), lambda c, a, b: c.stem_lc / 2 + 110))
    add_glyph(font, "Lbar", 0x023D, stem_bar("L", cap(0.5), reach=0.8))
    add_glyph(font, "lbar", 0x019A, centred_bar("l", asc(0.5), lambda c, a, b: c.stem_lc / 2 + 110))
    add_glyph(font, "Dstrokeshort", 0xA7C7, stem_bar("D", cap(0.5), reach=0.5))
    add_glyph(font, "dstrokeshort", 0xA7C8, lambda c: stem_bar_right(c, "d", c.xh * 0.5))
    add_glyph(font, "Gstroke", 0x01E4, lambda c: right_bar(c, "G", c.cap * 0.26))
    add_glyph(font, "gstroke", 0x01E5, lambda c: right_bar(c, "g", -c.xh * 0.16))
    add_glyph(font, "obarred", 0x0275, inner_bar("o"))
    add_glyph(font, "Obarred", 0x019F, inner_bar("O"))
    add_glyph(font, "Pstroke", 0x2C63, stem_bar("P", cap(0.7), reach=0.8))
    add_glyph(font, "pstroke", 0x1D7D, stem_bar("p", xh(-0.2), reach=1.0))
    add_glyph(font, "Jstroke", 0x0248, lambda c: stem_bar_right(c, "J", c.cap * 0.5))
    add_glyph(font, "jstroke", 0x0249, centred_bar("j", xh(0.45), lambda c, a, b: c.stem_lc / 2 + 110))
    add_glyph(font, "Rstroke", 0x024C, stem_bar("R", cap(0.28), reach=0.8))
    add_glyph(font, "rstroke", 0x024D, stem_bar("r", xh(0.42), reach=0.9))
    add_glyph(font, "Ubar", 0x0244, centred_bar("U", cap(0.42), lambda c, a, b: (b - a) / 2 + 60))
    add_glyph(font, "ubar", 0x0289, centred_bar("u", xh(0.45), lambda c, a, b: (b - a) / 2 + 55))
    add_glyph(font, "Astroke", 0x023A, diag_stroke("A"))
    add_glyph(font, "astroke", 0x2C65, diag_stroke("a"))
    add_glyph(font, "Cstroke", 0x023B, diag_stroke("C"))
    add_glyph(font, "cstroke", 0x023C, diag_stroke("c"))
    add_glyph(font, "Tdiagonalstroke", 0x023E, diag_stroke("T"))
    add_glyph(font, "tdiagonalstroke", 0x2C66, diag_stroke("t"))

    # hooks on stems
    for cp, base, where, curl in [
        (0x0253, "b", "top-left", "right"), (0x0257, "d", "top-right", "right"), (0x0199, "k", "top-left", "right"),
        (0x0266, "h", "top-left", "right"), (0x01A5, "p", "top-left", "right"), (0x01AD, "t", "top-left", "right"),
        (0x0272, "n", "bottom-left", "left"), (0x019D, "N", "bottom-left", "left"), (0x0191, "F", "bottom-left", "left"),
    ]:
        add_glyph(font, nice_name(cp), cp, stem_hook(base, where, curl))

    # superscript / subscript figures and modifier letters
    sup_base = lambda c: c.bbox("onesuperior")[1] - c.bbox("one")[1] * 0.5
    ratio = SUP_STEM_RATIO
    s = SUP_SCALE
    for i, n in enumerate(["zero", "five", "six", "seven", "eight", "nine"]):
        cp = 0x2070 if n == "zero" else 0x2075 + i - 1
        add_glyph(font, n + "superior", cp, scaled(n, s, sup_base, ratio, 0))
    sub_base = lambda c: -c.cap * 0.18
    for i, n in enumerate(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]):
        add_glyph(font, n + "inferior", 0x2080 + i, scaled(n, s, sub_base, ratio, 0))
    for n in ["five", "six", "seven", "eight", "nine", "zero"]:
        add_glyph(font, n + ".numr", None, alias(n + "superior"))
        add_glyph(font, n + ".dnom", None, lambda c, n=n: dict(width=c.adv(n + "superior"), comps=[comp(n + "superior", shift(c, 0, -c.bbox("onesuperior")[1]))]))

    def frac(num, den):
        def b(ctx):
            L = ctx.layer("onehalf")
            offs = [tuple(cc.transform) for cc in L.components]
            fx, dx = offs[1][4], offs[2][4]
            fx = fx - offs[0][4]
            return dict(
                width=ctx.adv("onehalf") - ctx.adv("two.dnom") + ctx.adv(den),
                comps=[comp(num), comp("fraction", shift(ctx, fx + (ctx.adv(num) - ctx.adv("one.numr")), 0)),
                       comp(den, shift(ctx, dx + (ctx.adv(num) - ctx.adv("one.numr")), 0))],
            )

        return b

    add_glyph(font, "onethird", 0x2153, frac("one.numr", "three.dnom"))
    add_glyph(font, "twothirds", 0x2154, frac("two.numr", "three.dnom"))

    mod_s = 0.62
    mod_base = lambda c: c.bbox("onesuperior")[1] + 10
    for cp, src in [(0x2071, "i"), (0x207F, "n"), (0x1D43, "a"), (0x1D49, "e"),
                    (0x1D52, "o"), (0x1D58, "u"), (0x02B7, "w"), (0x02B8, "y"), (0x1DBB, "z"), (0x1D3A, "N"),
                    (0x1D53, nice_name(0x0254)), (0x1DA4, "istroke"), (0x1DB6, "ubar")]:
        sc = mod_s * (0.72 if src == "N" else 1)
        yb = mod_base if src not in ("y",) else (lambda c: c.bbox("onesuperior")[1] + 10 + (-c.desc) * mod_s * 0.62)
        if src in GLYPH:
            add_glyph(font, nice_name(cp), cp, scaled(src, sc, yb, ratio * 0.95, 20))
    add_glyph(font, nice_name(0x02C0), 0x02C0, scaled("glottalstop", 0.55, lambda c: c.bbox("onesuperior")[1], ratio, 10))
    add_glyph(font, nice_name(0x02C1), 0x02C1, transformed(nice_name(0x02C0), "mirror"))
    add_glyph(font, nice_name(0x02E4), 0x02E4, alias(nice_name(0x02C1)))

    # numero
    def numero(ctx):
        wN = ctx.adv("N")
        ox0, oy0, ox1, oy1 = ctx.bbox("ordmasculine")
        dy = ctx.cap - oy1
        return dict(width=wN + (ox1 - ox0) + 40, comps=[comp("N"), comp("ordmasculine", shift(ctx, wN - ox0 - 10, dy))])

    add_glyph(font, "numero", 0x2116, numero)

    # currency signs: letter + bars
    def bars(base, ys, kind="h", reach=1.0, thick=0.85, extend=60):
        def b(ctx):
            X0, Y0, X1, Y1 = ctx.bbox(base)
            t = ctx.bar * thick
            lsb = max(0, extend - X0 + 15) if kind == "h" else 0
            paths = []
            for y in ys(ctx):
                if kind == "h":
                    paths.append(rect(ctx, X0 - extend + lsb, y - t / 2, X1 + extend + lsb, y + t / 2))
                else:
                    x = y
                    st = ctx.stem_uc * 0.6
                    paths.append(rect(ctx, x - st / 2 + lsb, Y0 - 90, x + st / 2 + lsb, Y1 + 90))
            w = ctx.adv(base) + (2 * lsb if kind == "h" else 0)
            return dict(width=w, comps=[comp(base, shift(ctx, lsb, 0))], paths=paths)

        return b

    add_glyph(font, "naira", 0x20A6, bars("N", lambda c: [c.cap * 0.36, c.cap * 0.62]))
    add_glyph(font, "won", 0x20A9, bars("W", lambda c: [c.cap * 0.36, c.cap * 0.62]))
    add_glyph(font, "peso", 0x20B1, bars("P", lambda c: [c.cap * 0.58, c.cap * 0.8], extend=40))
    add_glyph(font, "kip", 0x20AD, bars("K", lambda c: [c.cap * 0.5], extend=40))
    add_glyph(font, "tugrik", 0x20AE, lambda c: tugrik(c))
    def tenge(c):
        X0, Y0, X1, Y1 = c.bbox("T")
        drop = c.bar * 1.9
        paths = [p for p in all_paths(c, "T")]
        for p in paths:
            for n in p.nodes:
                x, y = n.position.x - n.position.y * c.t - c.ish, n.position.y
                if y > c.cap - c.bar * 1.5:
                    n.position = Point(*c.sl(x, y - drop))
        stem = [q for q in c.pts_on("T") if q[1] < 1]
        sx0, sx1 = min(q[0] for q in stem), max(q[0] for q in stem)
        paths.append(rect(c, sx0, c.cap - drop - 5, sx1, c.cap - c.bar + 2))
        paths.append(rect(c, X0, c.cap - c.bar, X1, c.cap))
        return dict(width=c.adv("T"), paths=paths)

    add_glyph(font, "tenge", 0x20B8, tenge)
    add_glyph(font, "guarani", 0x20B2, vstroke("G"))
    add_glyph(font, "cedi", 0x20B5, vstroke("C"))
    add_glyph(font, "colonsign", 0x20A1, vstroke("C", two=True))
    add_glyph(font, "bitcoin", 0x20BF, vstroke("B", two=True, short=True))
    add_glyph(font, "baht", 0x0E3F, vstroke("B"))
    add_glyph(font, "hryvnia", 0x20B4, bars("S", lambda c: [c.cap * 0.38, c.cap * 0.6], extend=30))
    add_glyph(font, "dong", 0x20AB, lambda c: dict(width=c.adv("dcroat"), comps=[comp("dcroat", shift(c, 0, c.bar * 1.8))],
                                                   paths=[rect(c, c.bbox("dcroat")[0] + 10, -c.bar * 0.2, c.bbox("dcroat")[2] - 10, c.bar * 0.75)]))

    def manat(ctx):
        u = nice_name(0x028C)
        w = ctx.adv("n")
        X0, Y0, X1, Y1 = ctx.bbox("u")
        tr = rotate180(ctx, ctx.adv("u") / 2, ctx.xh * 0.5 + 60)
        cx = ctx.adv("u") / 2
        s = ctx.stem_lc * 0.6
        return dict(width=ctx.adv("u"), comps=[comp("u", tr)], paths=[rect(ctx, cx - s / 2, ctx.xh * 0.25, cx + s / 2, ctx.xh + 190)])

    add_glyph(font, "manat", 0x20BC, manat)

    shapes(font)


def stem_bar_right(ctx, base, y):
    X0, Y0, X1, Y1 = ctx.bbox(base)
    stem = ctx.stem_uc if base[0].isupper() else ctx.stem_lc
    cx = X1 - stem / 2
    half = stem / 2 + ctx.stem_lc * 0.7 + 40
    t = ctx.bar * 0.9
    w = max(ctx.adv(base), cx + half + 20)
    return dict(width=w, comps=[comp(base)], paths=[rect(ctx, cx - half, y - t / 2, cx + half, y + t / 2)])


def right_bar(ctx, base, y):
    X0, Y0, X1, Y1 = ctx.bbox(base)
    t = ctx.bar * 0.9
    x0 = X1 - (X1 - X0) * 0.42
    x1 = X1 + 70
    return dict(width=ctx.adv(base) + 50, comps=[comp(base)], paths=[rect(ctx, x0, y - t / 2, x1, y + t / 2)])


def inner_bar(base):
    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        t = ctx.bar * 0.9
        y = (Y0 + Y1) / 2
        inset = (ctx.stem_uc if base.isupper() else ctx.stem_lc) * 0.5
        return dict(width=ctx.adv(base), comps=[comp(base)], paths=[rect(ctx, X0 + inset, y - t / 2, X1 - inset, y + t / 2)])

    return b


def vstroke(base, two=False, short=False):
    def b(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        st = ctx.stem_uc * 0.55
        xs = [(X0 + X1) / 2] if not two else [X0 + (X1 - X0) * 0.36, X0 + (X1 - X0) * 0.62]
        if base == "B":
            xs = [X0 + ctx.stem_uc + (X1 - X0) * 0.12] if not two else [X0 + ctx.stem_uc * 0.5 + 40, X0 + ctx.stem_uc + (X1 - X0) * 0.2]
        paths = []
        for x in xs:
            if short:
                paths.append(rect(ctx, x - st / 2, Y0 - 100, x + st / 2, Y0 + 20))
                paths.append(rect(ctx, x - st / 2, Y1 - 20, x + st / 2, Y1 + 100))
            else:
                paths.append(rect(ctx, x - st / 2, Y0 - 100, x + st / 2, Y1 + 100))
        return dict(width=ctx.adv(base), comps=[comp(base)], paths=paths)

    return b


def tugrik(ctx):
    X0, Y0, X1, Y1 = ctx.bbox("T")
    cx = (X0 + X1) / 2
    t = ctx.bar * 0.85
    hw = ctx.stem_uc / 2 + 150
    paths = []
    for y in (ctx.cap * 0.5, ctx.cap * 0.3):
        y0, y1 = y - 50, y + 50
        paths.append(poly(ctx, [(cx - hw, y0 - t / 2), (cx + hw, y1 - t / 2), (cx + hw, y1 + t / 2), (cx - hw, y0 + t / 2)]))
    return dict(width=ctx.adv("T"), comps=[comp("T")], paths=paths)


SUP_SCALE = 0.5
SUP_STEM_RATIO = 0.8
TARGET_SETS = ["GF_Latin_Plus", "GF_Latin_Vietnamese", "GF_Latin_African", "GF_Latin_PriAfrican", "GF_Latin_Beyond",
               "GF_TransLatin_Pinyin", "GF_Cyrillic_Core", "GF_Cyrillic_Plus", "GF_Cyrillic_Pro", "GF_Greek_Core",
               "GF_Greek_Plus", "GF_Phonetics_IPAStandard", "GF_Phonetics_IPAHistorical", "GF_Phonetics_APA",
               "GF_Phonetics_SinoExt", "GF_Phonetics_DisorderedSpeech", "GF_TransLatin_Arabic", "GF_Cyrillic_Historical"]

# ---------------------------------------------------------------- main


def calibrate(font):
    """Superior scale and stem ratio from DM Sans' own one / onesuperior."""
    global SUP_SCALE, SUP_STEM_RATIO
    ctx = CTX[[m for m in font.masters if m.axes == [100, 84]][0].id]
    SUP_SCALE = ctx.height("onesuperior") / ctx.height("one")

    def stem(name):
        L = ctx.layer(name)
        xs = sorted(
            {round(n.position.x) for p in L.paths for i, n in enumerate(p.nodes)
             if n.type == "line" and abs(p.nodes[i - 1].position.x - n.position.x) < 1
             and abs(p.nodes[i - 1].position.y - n.position.y) > 100 * (0.5 if "sup" in name else 1)}
        )
        return xs[-1] - xs[-2] if len(xs) >= 2 else None

    a, b = stem("one"), stem("onesuperior")
    if a and b:
        SUP_STEM_RATIO = b / a
    print(f"superior scale {SUP_SCALE:.3f}, stem ratio {SUP_STEM_RATIO:.3f}")


# ---------------------------------------------------------------- post-processing


def add_missing_anchors(font):
    """Give every letter and mark the anchors typed combining marks need.
    DM Sans leaves many out (a, A, O, i, b, f ...), so marks typed after them
    were not positioned. Composites get anchors from their components."""
    n_added = 0
    for g in list(GLYPH.values()):
        if not g.unicode and not (g.name.split(".")[0] in GLYPH and GLYPH[g.name.split(".")[0]].unicode):
            continue
        cp = int(g.unicode, 16) if g.unicode else int(GLYPH[g.name.split(".")[0]].unicode, 16)
        cat = unicodedata.category(chr(cp))
        is_letter = cat[0] == "L" or cp == 0x25CC
        is_mark = cat == "Mn"
        if not (is_letter or is_mark):
            continue
        for m in font.masters:
            ctx = CTX[m.id]
            L = g.layers[m.id]
            if L.components and not L.paths:
                continue  # composites: anchors propagate from components
            have = {a.name for a in L.anchors}
            try:
                x0, y0, x1, y1 = ctx.bbox(g.name)
            except (KeyError, ValueError):
                continue
            cx = (x0 + x1) / 2
            want = {}
            if is_letter:
                if "top" not in have:
                    want["top"] = (cx, top_line(ctx, y1))
                if "bottom" not in have:
                    want["bottom"] = (cx, 0)
            elif is_mark:
                if "_top" in have and "top" not in have:
                    want["top"] = (anchor(ctx, g.name, "_top")[0], y1 + 20)
                if "_bottom" in have and "bottom" not in have:
                    want["bottom"] = (anchor(ctx, g.name, "_bottom")[0], y0 - 20)
            for an, (x, y) in want.items():
                L.anchors.append(GSAnchor(an, Point(*ctx.sl(x, y))))
                n_added += 1
    PTS.clear()
    return n_added


def rebuild_mark_composites(font, names):
    """Recompute width and accent offsets of existing composites (used for the
    g family after the g/g.ss03 swap)."""
    for name in names:
        g = GLYPH.get(name)
        if not g:
            continue
        for m in font.masters:
            ctx = CTX[m.id]
            L = g.layers[m.id]
            comps = list(L.components)
            if not comps:
                continue
            base = comps[0].name
            L.width = ctx.adv(base)
            top, bottom = anchor(ctx, base, "top"), anchor(ctx, base, "bottom")
            for c in comps[1:]:
                mk = c.name
                anchors_ = {a.name for a in ctx.layer(mk).anchors}
                if "_top" in anchors_:
                    mx, my = anchor(ctx, mk, "_top")
                    c.transform = list(shift(ctx, top[0] - mx, top[1] - my))
                elif "_bottom" in anchors_:
                    mx, my = anchor(ctx, mk, "_bottom")
                    c.transform = list(shift(ctx, bottom[0] - mx, bottom[1] - my))
    PTS.clear()


ALT_BASES = {"a": "ss02", "g": "ss03", "u": "ss04", "y": "ss05"}


def build_alternates(font):
    """For every accented a/g/u/y (DM's or new) without an ssNN twin, build one
    on the alternate base, so the stylistic sets cover them all."""
    made = {}
    for g in list(GLYPH.values()):
        for base, ss in ALT_BASES.items():
            alt = f"{g.name}.{ss}"
            L0 = g.layers[font.masters[0].id]
            if not L0.components or L0.components[0].name != base or alt in GLYPH or "." in g.name:
                continue

            def b(ctx, g=g, base=base, ss=ss):
                L = g.layers[ctx.mid]
                comps = [comp(f"{base}.{ss}")]
                dx = ctx.adv(f"{base}.{ss}") - ctx.adv(base)
                bt, at = anchor(ctx, base, "top"), anchor(ctx, f"{base}.{ss}", "top")
                bb, ab = anchor(ctx, base, "bottom"), anchor(ctx, f"{base}.{ss}", "bottom")
                for c in list(L.components)[1:]:
                    below = any(a.name == "_bottom" for a in ctx.layer(c.name).anchors)
                    ref, new = (bb, ab) if below else (bt, at)
                    comps.append(comp(c.name, compose(shift(ctx, new[0] - ref[0], new[1] - ref[1]), tuple(c.transform))))
                return dict(width=ctx.adv(base) + dx, comps=comps)

            add_glyph(font, alt, None, b)
            made.setdefault(ss, []).append((g.name, alt))
    return made


def dotted_circle(font):
    def b(ctx):
        r, dot = 230, ctx.stem_lc * 0.42 + 14
        cx, cy = 60 + r, ctx.xh / 2
        paths = []
        for i in range(12):
            a = math.radians(i * 30)
            paths.append(ellipse(ctx, cx + r * math.cos(a) * 0.9, cy + r * math.sin(a) * 0.9, dot / 2, dot / 2))
        return dict(width=2 * r + 120, paths=paths, anchors={"top": (cx, ctx.xh), "bottom": (cx, 0)})

    add_glyph(font, "dottedCircle", 0x25CC, b)


def assign_kerning(font, base_names):
    """New glyphs inherit kerning groups from their base letter (composites and
    aliases) or from a visually similar Latin letter (KERNLIKE)."""
    def root(name, depth=0):
        g = GLYPH.get(name)
        if g is None or depth > 6:
            return None
        if g.leftKerningGroup or g.rightKerningGroup or name in base_names:
            return name
        L = g.layers[font.masters[0].id]
        # only inherit through plain composites: no extra outlines, and the base
        # neither mirrored nor rotated (Λ = turned V must not kern like V)
        if L.components and not L.paths:
            a, b, c, d = tuple(L.components[0].transform)[:4]
            if (a, b, c, d) == (1, 0, 0, 1):
                return root(L.components[0].name, depth + 1)
        return None

    n = 0
    for name in NEW:
        g = GLYPH[name]
        if g.leftKerningGroup or g.rightKerningGroup:
            continue
        if name in KERNLIKE:
            lref, rref = KERNLIKE[name]
        else:
            lref = rref = root(name)
        lg = GLYPH.get(lref) if lref else None
        rg = GLYPH.get(rref) if rref else None
        if lg is not None and lg.leftKerningGroup:
            g.leftKerningGroup = lg.leftKerningGroup
            n += 1
        if rg is not None and rg.rightKerningGroup:
            g.rightKerningGroup = rg.rightKerningGroup
    return n


def propagate_kerning_exceptions(font, base_names):
    """Glyph-specific kerning pairs on a base letter (e.g. T + a) also apply to
    new glyphs built on it (T + ạ, Т + а)."""
    derived = {}
    for name in NEW:
        L = GLYPH[name].layers[font.masters[0].id]
        if L.components and not L.paths and tuple(L.components[0].transform)[:4] == (1, 0, 0, 1):
            b = L.components[0].name
            depth = 0
            while b not in base_names and depth < 6:
                Lb = GLYPH[b].layers[font.masters[0].id]
                if not (Lb.components and not Lb.paths):
                    break
                b = Lb.components[0].name
                depth += 1
            if b in base_names:
                derived.setdefault(b, []).append(name)
    added = 0
    for mid, d in font.kerning.items():
        pairs = [(l, r, v) for l in list(d) for r, v in list(d[l].items())]
        for l, r, v in pairs:
            for nl in ([l] + derived.get(l, [])) if not l.startswith("@") else [l]:
                for nr in ([r] + derived.get(r, [])) if not r.startswith("@") else [r]:
                    if (nl, nr) == (l, r):
                        continue
                    row = d.setdefault(nl, {})
                    if nr not in row:
                        row[nr] = v
                        added += 1
    return added


def regen_features(font, alternates):
    from glyphsLib.classes import GSFeature

    feats = {f.name: f for f in font.features}

    def set_code(name, code, after=None):
        if name in feats:
            feats[name].code = code
            feats[name].automatic = False
        else:
            f = GSFeature(name=name, code=code)
            idx = len(font.features)
            if after and after in feats:
                idx = list(font.features).index(feats[after]) + 1
            font.features.insert(idx, f)
            feats[name] = f

    figs = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    sup = [(f, f + "superior") for f in figs if f + "superior" in GLYPH]
    inf = [(f, f + "inferior") for f in figs if f + "inferior" in GLYPH]
    set_code("sups", "\n".join(f"sub {a} by {b};" for a, b in sup))
    set_code("subs", "\n".join(f"sub {a} by {b};" for a, b in inf), after="sups")
    set_code("sinf", "\n".join(f"sub {a} by {b};" for a, b in inf), after="subs")
    numr = [f for f in figs if f + ".numr" in GLYPH and f + ".dnom" in GLYPH]
    set_code("numr", "\n".join(f"sub {f} by {f}.numr;" for f in numr))
    set_code("dnom", "\n".join(f"sub {f} by {f}.dnom;" for f in numr))
    F = " ".join(numr)
    N_ = " ".join(f + ".numr" for f in numr)
    D_ = " ".join(f + ".dnom" for f in numr)
    ligs = [("one slash four", "onequarter"), ("one slash two", "onehalf"), ("three slash four", "threequarters"),
            ("one slash three", "onethird"), ("two slash three", "twothirds")]
    lig_code = "\n".join(f"\tsub {a} by {b};" for a, b in ligs if b in GLYPH)
    set_code("frac", f"""lookup FRAC_LIGATURES {{
{lig_code}
}} FRAC_LIGATURES;
lookup FRAC_BAR {{
\tsub slash by fraction;
}} FRAC_BAR;
lookup FRAC_NUMR {{
\tsub [{F}] by [{N_}];
}} FRAC_NUMR;
lookup FRAC_DNOM {{
\tsub fraction [{N_}]' by [{D_}];
\tsub [{D_}] [{N_}]' by [{D_}];
}} FRAC_DNOM;""")

    case = [g.name[:-5] for g in GLYPH.values() if g.name.endswith(".case") and g.name[:-5] in GLYPH]
    set_code("case", "\n".join(f"sub {n} by {n}.case;" for n in sorted(case)))

    top_marks = sorted(n for n in GLYPH if (n.endswith("comb") or n == "horncomb") and "below" not in n
                       and any(a.name == "_top" for a in GLYPH[n].layers[font.masters[0].id].anchors))
    non_top = sorted(n for n in GLYPH if n.endswith("comb") and n not in top_marks)
    idot = "idotless" if "idotless" in GLYPH else "dotlessi"
    jdot = "jdotless" if "jdotless" in GLYPH else "dotlessj"
    set_code("ccmp", f"""lookup ccmp_Other_1 {{
\t@CombiningTopAccents = [{' '.join(top_marks)}];
\t@CombiningNonTopAccents = [{' '.join(non_top)}];
\tsub [i j]' @CombiningTopAccents by [{idot} {jdot}];
\tsub [i j]' @CombiningNonTopAccents @CombiningTopAccents by [{idot} {jdot}];
\tsub iogonek' @CombiningTopAccents by {idot} ogonekcomb;
}} ccmp_Other_1;

lookup ccmp_latn_1 {{
\tsub fi by f i;
\tsub fl by f l;
}} ccmp_latn_1;

script latn;
lookup ccmp_latn_1;""")

    for ss, pairs in alternates.items():
        f = feats.get(ss)
        if f is None:
            continue
        existing = f.code.rstrip()
        add = "\n".join(f"sub {a} by {b};" for a, b in pairs if f"sub {a} by" not in existing)
        f.code = existing + ("\n" + add if add else "")
        f.automatic = False

    aalt = feats.get("aalt")
    if aalt is not None:
        lines = aalt.code.splitlines()
        for extra in ("subs", "sinf"):
            if f"feature {extra};" not in aalt.code:
                lines.insert(2, f"feature {extra};")
        aalt.code = "\n".join(lines)

    pre = font.featurePrefixes[0]
    for ls in ("languagesystem cyrl dflt;", "languagesystem grek dflt;"):
        if ls not in pre.code:
            pre.code = pre.code.replace("languagesystem latn dflt;", ls + "\nlanguagesystem latn dflt;")


def main(src, dst, listfile):
    font = glyphsLib.GSFont(src)
    FONT_NAMES.update(g.name for g in font.glyphs)
    GLYPH.update({g.name: g for g in font.glyphs})
    for m in font.masters:
        CTX[m.id] = Ctx(font, m)
    calibrate(font)
    CPS.update(int(g.unicode, 16) for g in font.glyphs if g.unicode)
    base_names = set(GLYPH)
    before = len(font.glyphs)
    # g family composites follow the swapped (single-storey) g
    rebuild_mark_composites(font, [n for n in GLYPH if n.startswith("g") and n[1:].split(".")[0] in
                                   ("breve", "commaaccent", "dotaccent", "circumflex", "caron", "macron")])
    for n in ("gbreve", "gcommaaccent", "gdotaccent"):
        if n in GLYPH:
            GLYPH[n].leftKerningGroup, GLYPH[n].rightKerningGroup = GLYPH["g"].leftKerningGroup, GLYPH["g"].rightKerningGroup
        if n + ".ss03" in GLYPH:
            GLYPH[n + ".ss03"].leftKerningGroup, GLYPH[n + ".ss03"].rightKerningGroup = GLYPH["g.ss03"].leftKerningGroup, GLYPH["g.ss03"].rightKerningGroup
    build_marks(font)
    build_specials(font)
    sys.modules.setdefault("extend", sys.modules[__name__])  # helpers share this module's state
    import cyrillic
    import greek
    import latin_more
    import ipa
    import extra

    extra.italic_defaults(font)  # cursive Cyrillic italic forms (italic only)
    cyrillic.build(font)
    greek.build(font)
    latin_more.build(font)
    ipa.build(font)
    extra.build(font)
    dotted_circle(font)
    cmap = cmap_names(font)
    targets = set()
    try:
        import glyphsets

        for gs in TARGET_SETS:
            targets |= set(glyphsets.unicodes_per_glyphset(gs))
    except Exception as e:
        raise SystemExit(f"glyphsets unavailable: {e}")
    # also every precomposed Latin letter whose parts exist
    for cp in list(range(0x00C0, 0x0250)) + list(range(0x1E00, 0x1F00)) + list(range(0x0370, 0x0530)) + list(range(0x1F00, 0x2000)):
        targets.add(cp)
    made = 0
    for cp in sorted(targets):
        if cp in cmap:
            continue
        if build_composite(font, cp, cmap):
            made += 1
            cmap[cp] = NEW[-1]
    greek.accented_upper(font)
    for cp in sorted(targets):  # second pass: Greek capitals done above may unlock more
        if cp not in cmap and build_composite(font, cp, cmap):
            made += 1
            cmap[cp] = NEW[-1]
    locl_forms = extra.local_forms(font)
    alts = build_alternates(font)
    n_anchor = add_missing_anchors(font)
    n_kern = assign_kerning(font, base_names)
    n_exc = propagate_kerning_exceptions(font, base_names)
    print(f"kerning exceptions propagated {n_exc}")
    regen_features(font, alts)
    extra.add_locl(font, locl_forms)
    print(f"anchors added {n_anchor}, kerning groups assigned {n_kern}, alternates {sum(len(v) for v in alts.values())}")
    missing = sorted(targets - set(cmap_names(font)))
    want = set()
    for gs in TARGET_SETS:
        want |= set(glyphsets.unicodes_per_glyphset(gs))
    still = sorted(want - set(cmap_names(font)))
    print(f"target sets still missing {len(still)}: {''.join(chr(c) for c in still)}")
    if DEGENERATE:
        print("WARNING degenerate segments in:", sorted(set(DEGENERATE)))
    font.save(dst)
    with open(listfile, "w") as fh:
        fh.write("\n".join(NEW))
    print(f"added {len(font.glyphs) - before} glyphs ({made} composites) -> {dst}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
