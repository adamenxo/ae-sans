"""Derive AE Sans from the DM Sans upright source.

Changes (applied identically to all masters so interpolation stays compatible):
  1. Straighten the angled spur where a stem meets x-height or baseline
     (a b d m n p q r u, eng, micro, ordfeminine, a.ss02, ae.ss02, g.ss03).
  2. Square off the slanted top of t.
  3. Fill the notch where the left arm of y meets the descender.
  4. Make the single-storey g the default; the double-storey g moves to ss03.
  5. Rename the family to AE Sans (OFL 1.1 derivative, original copyright kept).

Usage: python3 make_ae_sans.py <DMSans.glyphs> <AESans.glyphs>
"""
import copy
import math
import sys

import glyphsLib


def tan_angle(font, layer):
    m = font.masters[layer.associatedMasterId]
    return math.tan(math.radians(m.italicAngle or 0))

# (glyph, path index, junction node J, end node E): E.x is set to J.x so the
# J->E edge becomes vertical. Indices come from the DM Sans v4 source.
STRAIGHTEN = [
    ("a", 0, 3, 4),
    ("b", 0, 13, 12),
    ("d", 0, 3, 4),
    ("m", 0, 33, 34),
    ("n", 0, 17, 18),
    ("eng", 0, 25, 26),
    ("p", 0, 14, 15),
    ("q", 0, 3, 2),
    ("r", 0, 10, 11),
    ("u", 0, 3, 4),
    ("micro", 0, 8, 9),
    ("ordfeminine", 0, 7, 8),
    ("a.ss02", 0, 3, 4),
    ("a.ss02", 0, 8, 7),
    ("ae.ss02", 0, 3, 4),
    ("ae.ss02", 0, 32, 31),
    ("g.ss03", 0, 5, 4),
    ("t", 0, 12, 11),
    ("G", 0, 3, 4),  # stem: vertical left edge from the bowl junction to the baseline
]
MAX_SHIFT = 40  # units; anything larger means the source structure differs


def node(path, i):
    n = path.nodes[i]
    if n.type == "offcurve":
        raise SystemExit(f"expected on-curve node at index {i}")
    return n


def straighten(font):
    for name, pi, ji, ei in STRAIGHTEN:
        g = font.glyphs[name]
        for layer in g.layers:
            if not layer._is_master_layer:
                raise SystemExit(f"{name}: non-master layer {layer.name!r} not handled")
            path = layer.paths[pi]
            j, e = node(path, ji), node(path, ei)
            t = tan_angle(font, layer)
            shift = (e.position.x - e.position.y * t) - (j.position.x - j.position.y * t)
            if abs(shift) > MAX_SHIFT or abs(e.position.y - j.position.y) < 20:
                raise SystemExit(f"{name}/{layer.name}: unexpected geometry at {ji},{ei}")
            t = tan_angle(font, layer)
            x = j.position.x + (e.position.y - j.position.y) * t
            e.position = type(e.position)(round(x), e.position.y)


def intersect(p1, p2, p3, p4):
    """Intersection of infinite lines p1-p2 and p3-p4."""
    x1, y1, x2, y2 = p1.x, p1.y, p2.x, p2.y
    x3, y3, x4, y4 = p3.x, p3.y, p4.x, p4.y
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(den) < 1e-9:
        raise SystemExit("parallel lines in y")
    a = x1 * y2 - y1 * x2
    b = x3 * y4 - y3 * x4
    return ((a * (x3 - x4) - (x1 - x2) * b) / den, (a * (y3 - y4) - (y1 - y2) * b) / den)


def fill_y(font):
    # y outline: 6 = top-left of left arm, 7/8 = notch at foot of arm,
    # 9 = bottom-left of descender. Meet the arm edge (6-7) and the
    # descender edge (9-8) at their intersection and drop node 8.
    for layer in font.glyphs["y"].layers:
        path = layer.paths[0]
        if len(path.nodes) != 10 or any(n.type != "line" for n in path.nodes):
            raise SystemExit(f"y/{layer.name}: unexpected structure")
        n6, n7, n8, n9 = (path.nodes[i] for i in (6, 7, 8, 9))
        x, y = intersect(n6.position, n7.position, n9.position, n8.position)
        if not (n7.position.y - 80 < y < n7.position.y and n7.position.x <= x <= n8.position.x + 20):
            raise SystemExit(f"y/{layer.name}: intersection out of range ({x:.0f},{y:.0f})")
        n7.position = type(n7.position)(round(x), round(y))
        del path.nodes[8]


G_BOWL_FACTOR = 0.92  # bowl/hook width relative to DM Sans g.ss03


def narrow_g(font):
    """Pull the bowl and hook of g.ss03 toward its stem (8% narrower). Outer and counter
    contours use different factors so the left stroke keeps its thickness.
    Works in de-slanted coordinates for the italic."""
    g = font.glyphs["g.ss03"]
    for layer in g.layers:
        t = tan_angle(font, layer)
        un = lambda p: (p.x - p.y * t, p.y)
        outer, counter = layer.paths[0], layer.paths[1]
        S = un(outer.nodes[5].position)[0]  # stem left edge at the junction
        xs = [un(n.position)[0] for n in outer.nodes]
        bowl = [un(n.position) for n in outer.nodes if n.position.y > 0]
        xo = min(x for x, _ in bowl)
        xi = min(un(n.position)[0] for n in counter.nodes)
        ko = G_BOWL_FACTOR
        delta = (S - xo) * (1 - ko)
        thick = xi - xo
        ki = ((S - xo) * ko - thick) / (S - xi)

        def move(pt, k):
            x, y = un(pt)
            if x < S:
                x = S - (S - x) * k
            x -= delta  # keep the left sidebearing
            return type(pt)(round(x + y * t), pt.y)

        for n in outer.nodes:
            n.position = move(n.position, ko)
        for n in counter.nodes:
            n.position = move(n.position, ki)
        for a in layer.anchors:
            a.position = move(a.position, ko)
        layer.width = round(layer.width - delta)


def swap_g(font):
    g, alt = font.glyphs["g"], font.glyphs["g.ss03"]
    for lg in g.layers:
        la = alt.layers[lg.layerId]
        for attr in ("paths", "anchors"):
            a, b = copy.deepcopy(list(getattr(lg, attr))), copy.deepcopy(list(getattr(la, attr)))
            setattr(lg, attr, b)
            setattr(la, attr, a)
        lg.width, la.width = la.width, lg.width
    # Old double-storey shape keeps its tuned kerning. The new default g kerns
    # like o on its round left side and like n on its straight right side (DM's
    # own "g.ss03" group has only ~19 pairs per master, too sparse to use).
    alt.leftKerningGroup, alt.rightKerningGroup = g.leftKerningGroup, g.rightKerningGroup
    g.leftKerningGroup, g.rightKerningGroup = "o", "n"


def rename(font, italic=False):
    font.familyName = "AE Sans"
    font.versionMajor, font.versionMinor = 1, 1
    values = {
        "copyrights": "Copyright 2026 Adam Enzo (AE Sans). "
        "Copyright 2014 The DM Sans Project Authors (https://github.com/googlefonts/dm-fonts). "
        "AE Sans is a modified version of DM Sans.",
        "designers": "Adam Enzo; based on DM Sans by Colophon Foundry, Jonny Pinhorn",
        "manufacturers": "Adam Enzo",
        "vendorID": "NONE",
    }
    drop = {"manufacturerURL", "designerURL"}
    keep = []
    for p in font.properties:
        if p.key in drop:
            continue
        if p.key in values:
            if p._localized_values:
                p._localized_values = {lang: values[p.key] for lang in p._localized_values}
            else:
                p.value = values[p.key]
        keep.append(p)
    font.properties = keep

    def sub(s):
        return s.replace("DM Sans", "AE Sans").replace("DMSans", "AESans") if isinstance(s, str) else s

    for inst in font.instances:
        inst.name = sub(inst.name)
        if inst.linkStyle:
            inst.linkStyle = sub(inst.linkStyle)
        for p in inst.properties:
            if p._localized_values:
                p._localized_values = {k: sub(v) for k, v in p._localized_values.items()}
            elif isinstance(p.value, str):
                p.value = sub(p.value)
        for cp in inst.customParameters:
            cp.value = sub(cp.value)


CROSSBAR_GLYPHS = ["t", "f", "fi"]


def r_arm_end(layer, t):
    """Height of the r's arm end: its right-most vertical edge (upright-equivalent)."""
    best = None
    for p in layer.paths:
        nd = p.nodes
        for i in range(len(nd)):
            a, b = nd[i - 1], nd[i]
            if a.type == "offcurve" or b.type != "line":
                continue
            ax, bx = a.position.x - a.position.y * t, b.position.x - b.position.y * t
            if abs(ax - bx) < 2 and abs(a.position.y - b.position.y) > 5 and (best is None or ax > best[0]):
                best = (ax, abs(a.position.y - b.position.y))
    return best[1]


def crossbar_bottoms(layer, xh):
    """(path, node) of every crossbar underside: horizontal edges just below the
    x-height that sit under a horizontal edge on the x-height."""
    edges = []
    for pi, p in enumerate(layer.paths):
        nd = p.nodes
        for i in range(len(nd)):
            a, b = nd[i - 1], nd[i]
            if a.type != "offcurve" and b.type == "line" and abs(a.position.y - b.position.y) < 0.5 \
                    and abs(a.position.x - b.position.x) > 5:
                lo, hi = sorted((a.position.x, b.position.x))
                edges.append((pi, (i - 1) % len(nd), i, a.position.y, lo, hi))
    tops = [e for e in edges if abs(e[3] - xh) < 0.5]
    out = set()
    for e in edges:
        if xh - 260 < e[3] < xh - 4 and any(min(e[5], tp[5]) - max(e[4], tp[4]) > 5 for tp in tops):
            out |= {(e[0], e[1]), (e[0], e[2])}
    return out


def match_crossbars(font):
    """Crossbars of t and f (and fi) as thick as the r's arm end, at every master.
    The top stays on the x-height; the underside moves."""
    r = font.glyphs["r"]
    for name in CROSSBAR_GLYPHS:
        g = font.glyphs[name]
        if g is None:
            continue
        for layer in g.layers:
            m = font.masters[layer.associatedMasterId]
            t = tan_angle(font, layer)
            xh = m.xHeight
            target = r_arm_end(r.layers[m.id], t)
            nodes = crossbar_bottoms(layer, xh)
            ys = {round(layer.paths[pi].nodes[ni].position.y) for pi, ni in nodes}
            if len(ys) != 1 or not 5 < target < 260:
                raise SystemExit(f"{name}/{layer.name}: crossbar not found as expected ({ys}, r arm {target})")
            new_y = xh - target
            for pi, ni in nodes:
                n = layer.paths[pi].nodes[ni]
                dy = new_y - n.position.y
                n.position = type(n.position)(round(n.position.x + dy * t), round(new_y))


SPLIT = 0.25  # share of the gap taken by the crossbars; the r arm end takes the rest


def r_arm_parts(layer, t):
    """The r's arm end (right-most vertical edge) and the underside points from
    its lower corner back to where the underside meets the stem."""
    p = layer.paths[0]
    nd = p.nodes
    n = len(nd)
    ux = lambda q: q.position.x - q.position.y * t
    best = None
    for i in range(n):
        a, b = nd[i - 1], nd[i]
        if a.type != "offcurve" and b.type == "line" and abs(ux(a) - ux(b)) < 2 and abs(a.position.y - b.position.y) > 5:
            if best is None or ux(a) > best[0]:
                best = (ux(a), (i - 1) % n, i)
    _, i0, i1 = best
    low, high = (i0, i1) if nd[i0].position.y < nd[i1].position.y else (i1, i0)
    step = -1 if (low - 1) % n != high else 1          # walk away from the top corner
    walk, k = [low], low
    for _ in range(n):
        k = (k + step) % n
        q = nd[k]
        if q.type != "offcurve":
            prv, nxt = nd[(k - 1) % n], nd[(k + 1) % n]
            vertical = abs(ux(prv) - ux(q)) < 1.5 and abs(ux(nxt) - ux(q)) < 1.5
            if not q.smooth or vertical:
                anchor = k
                break
        walk.append(k)
    height = nd[high].position.y - nd[low].position.y
    return p, low, walk, anchor, height


def split_r_and_crossbars(font):
    """r arm end and t/f crossbars meet at the same thickness: the crossbars take
    SPLIT of the difference, the r arm end the rest. Crossbar tops stay on the
    x-height; the r arm end keeps its top and its underside curve is rescaled
    between the stem and the arm end, so it stays smooth."""
    for m in font.masters:
        t = math.tan(math.radians(m.italicAngle or 0))
        xh = m.xHeight
        rl = font.glyphs["r"].layers[m.id]
        path, low, walk, anchor, arm = r_arm_parts(rl, t)
        bars = {}
        for name in CROSSBAR_GLYPHS:
            L = font.glyphs[name].layers[m.id]
            nodes = crossbar_bottoms(L, xh)
            ys = {round(L.paths[pi].nodes[ni].position.y) for pi, ni in nodes}
            if len(ys) != 1:
                raise SystemExit(f"{name}/{m.name}: crossbar not found ({ys})")
            bars[name] = (L, nodes, xh - ys.pop())
        bar = bars["t"][2]
        target = bar + SPLIT * (arm - bar)
        if not (0 <= arm - bar < 80):
            raise SystemExit(f"r/{m.name}: unexpected arm end {arm} vs crossbar {bar}")
        for name, (L, nodes, _) in bars.items():
            for pi, ni in nodes:
                q = L.paths[pi].nodes[ni]
                dy = (xh - target) - q.position.y
                q.position = type(q.position)(round(q.position.x + dy * t), round(xh - target))
        nd = path.nodes
        y_a = nd[anchor].position.y
        y_low = nd[low].position.y
        y_new = y_low + (arm - target)
        k = (y_new - y_a) / (y_low - y_a)
        for i in walk:
            q = nd[i]
            y2 = y_a + (q.position.y - y_a) * k
            q.position = type(q.position)(round(q.position.x + (y2 - q.position.y) * t), round(y2))


def main(src, dst):
    font = glyphsLib.GSFont(src)
    straighten(font)
    split_r_and_crossbars(font)
    fill_y(font)
    narrow_g(font)
    swap_g(font)
    rename(font, italic="Italic" in src)
    font.save(dst)
    print("wrote", dst)


if __name__ == "__main__":
    main(*sys.argv[1:3])
