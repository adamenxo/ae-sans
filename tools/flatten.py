"""Remove overshoot: every round top or bottom that sits just past a line
(baseline, x-height, cap height, ascender, descender) is pulled exactly onto
that line, so round and flat letters measure the same height.

Method, per master, in upright-equivalent space (italics are de-slanted first):
- A "run" is a local top or bottom of a contour: an on-curve node with a
  horizontal tangent, or a horizontal flat edge. A run on the glyph's outer
  silhouette within the overshoot zone of a line is moved onto the line.
- The arc between the run and its anchors (the nearest corner or vertical or
  horizontal tangent on each side) is compressed vertically. That is an affine
  map per arc, so curves stay curves and smooth joins stay smooth.
- The stroke's inner edge (found by casting a ray through the ink) moves by
  the same amount, so stroke thickness at the top or bottom is unchanged.
- Small floating shapes with no corners (% and degree rings) are moved whole
  instead of squashed.
- In letters and figures, overshoot past a line is corrected in every master
  where it occurs. Anything else (lifting a feature that falls short of a
  line, symbols, floating dots and rings) is corrected only when every master
  agrees, so designed heights (+, #, *, i and j dots) are left alone.
- Superscript figures and the ordinals a and o use their own lines, measured
  from onesuperior (DM Sans: 352 and 704). Fractions are built from them.

Run twice in the build: on the DM Sans glyphs before extend.py (so every
character scaled or built from them inherits flat shapes), and on the full
font after it (catches anything drawn from primitives). Modifier letters,
inferiors and other scaled forms are built from corrected glyphs and skipped.

Usage:
  python3 flatten.py apply <in.glyphs> <out.glyphs>
"""
import math
import sys
import unicodedata

import glyphsLib

OVER = 16     # overshoot zone beyond a line (DM Sans uses 11 to 13 units; curls reach 15)
UNDER = 4     # tolerance inside a line
FLAT_TOL = 10  # flat edges this close to a line are snapped onto it
EPS = 0.5     # closer than this counts as on the line
BAND = 16     # letters: a feature this close to its line at every master is put on it
MAX_STROKE = 220  # an inner edge further than this from the outer one is not the same stroke
SAMPLES = 24


# ---------------------------------------------------------------- geometry

def cubic(p0, p1, p2, p3, t):
    u = 1 - t
    return (u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1])


class Contour:
    """Closed contour as a cyclic list of [x, y, type, smooth] in upright space."""

    def __init__(self, pts, path=None):
        self.p = pts
        self.path = path  # the GSPath it came from (None for component copies)

    def n(self):
        return len(self.p)

    def on(self, i):
        return self.p[i % self.n()][2] != "offcurve"

    def segments(self):
        """[(start_on_index, [indices up to and including next on-curve])]"""
        n = self.n()
        ons = [i for i in range(n) if self.on(i)]
        segs = []
        for k, i in enumerate(ons):
            j = ons[(k + 1) % len(ons)]
            idx = []
            m = (i + 1) % n
            while True:
                idx.append(m)
                if m == j:
                    break
                m = (m + 1) % n
            segs.append((i, idx))
        return segs

    def polyline(self):
        out = []  # (x, y, seg_no)
        for s, (i, idx) in enumerate(self.segments()):
            p0 = self.p[i]
            if len(idx) == 1:
                out.append((p0[0], p0[1], s))
            elif len(idx) == 3:
                a, b, c = (self.p[k] for k in idx)
                for t in range(SAMPLES):
                    x, y = cubic(p0, a, b, c, t / SAMPLES)
                    out.append((x, y, s))
            else:  # quadratic or unusual: treat control polygon as polyline
                out.append((p0[0], p0[1], s))
                for k in idx[:-1]:
                    out.append((self.p[k][0], self.p[k][1], s))
        return out


def crossings(contours, x0):
    """All crossings of the vertical line x = x0: (y, sign, contour_no, seg_no)."""
    res = []
    for ci, c in enumerate(contours):
        pl = c.polyline()
        for k in range(len(pl)):
            a, b = pl[k], pl[(k + 1) % len(pl)]
            if (a[0] - x0) * (b[0] - x0) < 0:
                t = (x0 - a[0]) / (b[0] - a[0])
                res.append((a[1] + t * (b[1] - a[1]), 1 if b[0] > a[0] else -1, ci, a[2]))
    return res


def inside(contours, x, y):
    return sum(s for (yc, s, _, _) in crossings(contours, x) if yc > y) != 0


# ---------------------------------------------------------------- layers

def italic_params(font, master):
    ang = getattr(master, "italicAngle", 0) or 0
    return math.tan(math.radians(ang)), master.xHeight / 2


def to_up(pts, tan, cy):
    return [[x - (y - cy) * tan, y, t, s] for x, y, t, s in pts]


def path_pts(path, tf=(1, 0, 0, 1, 0, 0)):
    a, b, c, d, e, f = tf
    return [[a * nd.position.x + c * nd.position.y + e, b * nd.position.x + d * nd.position.y + f, nd.type, nd.smooth]
            for nd in path.nodes]


def all_contours(font, layer, mid, tan, cy, tf=(1, 0, 0, 1, 0, 0), depth=0):
    out = []
    for p in layer.paths:
        if p.closed:
            out.append(Contour(to_up(path_pts(p, tf), tan, cy), p if depth == 0 else None))
    for comp in layer.components:
        g = font.glyphs[comp.name]
        if g is None or depth > 6:
            continue
        sub = g.layers[mid]
        if sub is None:
            continue
        a1, b1, c1, d1, e1, f1 = comp.transform
        a0, b0, c0, d0, e0, f0 = tf
        t = (a0 * a1 + c0 * b1, b0 * a1 + d0 * b1, a0 * c1 + c0 * d1, b0 * c1 + d0 * d1,
             a0 * e1 + c0 * f1 + e0, b0 * e1 + d0 * f1 + f0)
        # components are drawn in the parent's slanted space: undo/redo slant around them
        out.extend(all_contours(font, sub, mid, tan, cy, t, depth + 1))
    return out


# ---------------------------------------------------------------- runs

def runs(c):
    """Local vertical extremes of a contour: (kind, [indices], y)."""
    n = c.n()
    P = c.p
    start = next((i for i in range(n) if abs(P[i][1] - P[i - 1][1]) > 0.01), None)
    if start is None:
        return []
    groups, cur = [], [start]
    for k in range(1, n):
        i = (start + k) % n
        if abs(P[i][1] - P[cur[-1]][1]) < 0.01:
            cur.append(i)
        else:
            groups.append(cur)
            cur = [i]
    groups.append(cur)
    out = []
    for idx in groups:
        if not any(c.on(k) for k in idx):
            continue
        y = P[idx[0]][1]
        before, after = P[(idx[0] - 1) % n][1], P[(idx[-1] + 1) % n][1]
        if before < y and after < y:
            out.append(("top", idx, y))
        elif before > y and after > y:
            out.append(("bottom", idx, y))
    return out


def tangent_kind(c, i):
    """For an on-curve node: 'corner', 'vertical', 'horizontal' or 'diagonal'."""
    n = c.n()
    P = c.p
    if not P[i][3]:
        return "corner"
    a, b = P[(i - 1) % n], P[(i + 1) % n]
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(dx) <= 0.03 * abs(dy):
        return "vertical"
    if abs(dy) <= 0.03 * abs(dx):
        return "horizontal"
    return "diagonal"


def anchor_walk(c, idx, step):
    """Indices from the run outward to the anchor (inclusive)."""
    n = c.n()
    k = idx[-1] if step > 0 else idx[0]
    path = []
    for _ in range(n):
        k = (k + step) % n
        if k in idx:
            break
        path.append(k)
        if c.on(k) and tangent_kind(c, k) != "diagonal":
            break
    return path


def compress(c, run_idx, y_e, d, moved):
    """Move the run by -d (top) / +d (bottom) and compress the arcs to its anchors."""
    P = c.p
    for k in run_idx:
        if k not in moved:
            moved[k] = -d
    for step in (1, -1):
        walk = anchor_walk(c, run_idx, step)
        if not walk:
            continue
        y_a = P[walk[-1]][1]
        span = y_e - y_a
        for k in walk:
            if k in moved or abs(span) < 1e-6:
                continue
            r = (P[k][1] - y_a) / span
            r = max(0.0, min(1.0, r))
            if r > 0:
                moved[k] = -d * r


def is_flat(c, idx):
    return len(idx) >= 2 and all(c.on(k) for k in idx)


def follow_edge(c, seg_no, y_ref, d, moved, kind):
    """Move the stroke's inner edge with the outer one: full move where the ray
    crossed it, easing to zero at the anchors on either side."""
    i, idx = c.segments()[seg_no]
    j = idx[-1]
    offs = idx[:-1]
    n = c.n()
    sgn = 1 if kind == "top" else -1

    def is_anchor(k):
        if not c.on(k):
            return False
        t = tangent_kind(c, k)
        if t == "horizontal" or (t == "corner" and abs(c.p[k][1] - y_ref) <= 1):
            # the edge's own extreme, or a stroke end at the ray height, moves fully; keep walking
            return (c.p[k][1] - y_ref) * sgn < -1
        return t != "diagonal"

    for start, step, near in ((i, -1, offs[:1]), (j, 1, offs[1:] if len(offs) > 1 else offs[-1:])):
        side = [k for k in near if k not in moved]
        anchored = False
        k = start
        for _ in range(n):
            if k in moved:
                break  # reached the outer edge (same contour): it has its own move
            side.append(k)
            if is_anchor(k):
                anchored = True
                break
            k = (k + step) % n
        if not side:
            continue
        if not anchored:  # bounded by the moved outer edge: this end of the stroke moves as a unit
            for k2 in side:
                moved[k2] = -d
            continue
        y_a = c.p[side[-1]][1]
        span = y_ref - y_a
        if abs(span) < 1:
            continue
        for k2 in side:
            r = max(0.0, min(1.0, (c.p[k2][1] - y_a) / span))
            if r > 0:
                moved[k2] = -d * r


def target(kind, y, lines, flat=False, under=UNDER):
    """Line this run belongs on, and how far past it the run is (>0 = overshoot).
    Tops align to x-height, cap height and ascender; bottoms to baseline and
    descender. Round runs may only overshoot (or fall a hair short); flat edges
    snap to the nearest line within FLAT_TOL either way."""
    cand = lines["top"] if kind == "top" else lines["bottom"]
    dists = [((y - L) if kind == "top" else (L - y), L) for L in cand]
    if any(abs(d) <= EPS for d, L in dists):
        return "exact"
    if flat:  # stems and bars: the nearest line either way (b's ascender 8 short at one master)
        ok = [(abs(d), d, L) for d, L in dists if abs(d) <= FLAT_TOL]
        return (min(ok)[2], min(ok)[1]) if ok else None
    # round shapes overshoot: the line a curve is past wins over one it falls short of
    # (O at 712 belongs on the cap height 700, not the ascender 720)
    past = [(d, L) for d, L in dists if 0 < d <= OVER]
    if past:
        d, L = min(past)
        return (L, d)
    short = [(-d, d, L) for d, L in dists if -under <= d < 0]
    if short:
        _, d, L = min(short)
        return (L, d)
    return None


def on_line(kind, y, lines):
    """Is this end of a contour sitting on (or overshooting) one of its lines?"""
    cand = lines["top"] if kind == "top" else lines["bottom"]
    return any(-UNDER <= ((y - L) if kind == "top" else (L - y)) <= OVER for L in cand)


def contained(a, b):
    xa = [p[0] for p in a.p]
    ya = [p[1] for p in a.p]
    xb = [p[0] for p in b.p]
    yb = [p[1] for p in b.p]
    return min(xb) >= min(xa) and max(xb) <= max(xa) and min(yb) >= min(ya) and max(yb) <= max(ya)


def plan_layer(font, layer, master, lines, under=UNDER):
    """Every run of this layer that should move onto a line, keyed so the same
    run can be matched across masters."""
    tan, cy = italic_params(font, master)
    allc = all_contours(font, layer, master.id, tan, cy)
    own = [c for c in allc if c.path is not None]
    plans, exact = {}, set()
    for ci, c in enumerate(own):
        for kind, idx, y in runs(c):
            flat = is_flat(c, idx)
            tgt = target(kind, y, lines, flat, under)
            key = (ci, kind, next(k for k in idx if c.on(k)))
            if tgt == "exact":
                exact.add(key)
                continue
            if tgt is None:
                continue
            L, dist = tgt
            xs = [c.p[k][0] for k in idx if c.on(k)]  # the extreme point itself, not its handles
            off = 2.0 if kind == "top" else -2.0
            x0 = None
            for dx in (0.37, -0.37, 3.1, -3.1):  # a stroke may end right at the extreme (r's arm)
                xc = (min(xs) + max(xs)) / 2 + dx
                if not inside(allc, xc, y + off) and inside(allc, xc, y - off):
                    x0 = xc
                    break
            if x0 is None:
                continue  # not on the outer silhouette
            plans[key] = dict(c=c, kind=kind, idx=idx, y=y, d=dist if kind == "top" else -dist, flat=flat, x0=x0,
                              short=dist < -UNDER and not flat)
    return allc, own, plans, tan, exact


def execute(allc, own, plans, tan, log, label):
    moves = {id(c): {} for c in own}
    translate = {}
    for key, pl in plans.items():
        c, kind, idx, y, d, flat, x0 = (pl[k] for k in ("c", "kind", "idx", "y", "d", "flat", "x0"))
        if id(c) in translate:
            continue
        ys = [p[1] for p in c.p]
        other = min(ys) if kind == "top" else max(ys)
        floating = not on_line("bottom" if kind == "top" else "top", other, pl["lines"])
        corner_free = all(p[3] or p[2] == "offcurve" for p in c.p)
        if floating and corner_free and not flat:
            for g in [c] + [o for o in own if o is not c and contained(c, o)]:
                translate[id(g)] = -d
            continue
        compress(c, idx, y, d, moves[id(c)])
        if flat:
            continue  # a stem or bar end: lengthen or shorten it, nothing else moves
        # inner edge of the same stroke: first exit from the ink along the ray
        cr = sorted(crossings(allc, x0), key=lambda t: -t[0] if kind == "top" else t[0])
        w = 0
        hit = None
        for yc, sgn, cj, seg in cr:
            beyond = (yc > y + 0.3) if kind == "top" else (yc < y - 0.3)
            w += sgn
            if beyond:
                continue
            if w == 0:
                hit = (yc, cj, seg)
                break
        if hit is None:
            continue
        yc, cj, seg = hit
        if abs(y - yc) > MAX_STROKE:
            continue  # solid shape below this edge: no stroke to keep, nothing else moves
        ic = allc[cj]
        if ic.path is None:
            log.append(f"{label}: inner edge under {kind} at {round(y)} is in a component (stroke thins by {abs(round(d))})")
            continue
        follow_edge(ic, seg, yc, d, moves[id(ic)], kind)
    for c in own:
        mv = moves[id(c)]
        dy_all = translate.get(id(c))
        for k, nd in enumerate(c.path.nodes):
            dy = dy_all if dy_all is not None else mv.get(k)
            if not dy:
                continue
            # move vertically in upright space; re-slant (x shifts with y in italics)
            nd.position = glyphsLib.types.Point(nd.position.x + dy * tan, nd.position.y + dy)


def is_letter(font, glyph):
    """Letters and figures, including unencoded alternates (g.ss03, uni0431.loclSRB)."""
    if glyph.category in ("Letter", "Number"):
        return True
    g = glyph
    if not g.unicode and "." in g.name:
        g = font.glyphs[g.name.split(".")[0]] or g
    if g.unicode:
        return unicodedata.category(chr(int(g.unicode, 16)))[0] in "LN"
    return False


def flatten_glyph(font, glyph, lines_by_master, log):
    """Decide per run across all masters, then apply.

    - Overshoot past a line in a letter or figure is corrected in every master
      where it occurs: interpolating between "on the line" and "inside the
      line" can never cross it, so no instance goes past.
    - Everything else (lifting a run that falls short of a line, symbols,
      floating dots and rings) is corrected only if every master agrees: in
      the zone or already exactly on the line. So designed heights such as
      the i and j dots, + and * stay as they are."""
    masters = [m for m in font.masters if glyph.layers[m.id] is not None]
    letter = is_letter(font, glyph)
    planned = {}
    for m in masters:
        allc, own, plans, tan, exact = plan_layer(font, glyph.layers[m.id], m, lines_by_master[m.id],
                                                  BAND if letter else UNDER)
        for pl in plans.values():
            pl["lines"] = lines_by_master[m.id]
        planned[m.id] = (allc, own, plans, tan, exact)
    wanted = set().union(*(set(p[2]) for p in planned.values())) if planned else set()
    if not wanted:
        return 0, []
    P = list(planned.values())
    # every master agrees: in the zone or exactly on the line
    common = {k for k in wanted if all((k in p[2] and not p[2][k]["short"]) or k in p[4] for p in P)}
    # letters: within BAND of the line at every master and past it at some -> on the line at all
    # (DM Sans' g bowl runs from 13 below the baseline at Thin to 14 above at 9pt ExtraBlack)
    if letter:
        common |= {k for k in wanted if all(k in p[2] or k in p[4] for p in P)
                   and any(k in p[2] and p[2][k]["d"] * (1 if p[2][k]["kind"] == "top" else -1) > 0 for p in P)}
    applied = 0
    partial = set()
    for m in masters:
        allc, own, plans, tan, _ = planned[m.id]
        chosen = {}
        for k, pl in plans.items():
            c = pl["c"]
            ys = [p[1] for p in c.p]
            other = min(ys) if pl["kind"] == "top" else max(ys)
            floating_shape = (all(p[3] or p[2] == "offcurve" for p in c.p) and not pl["flat"]
                              and not on_line("bottom" if pl["kind"] == "top" else "top", other, pl["lines"]))
            past = pl["d"] * (1 if pl["kind"] == "top" else -1) > 0  # beyond the line, not short of it
            if k in common or (letter and past and not floating_shape and not pl["short"]):
                chosen[k] = pl
            else:
                partial.add(k)
        execute(allc, own, chosen, tan, log, f"{glyph.name} {m.name}")
        applied += len(chosen)
    return applied, sorted(partial)


# ---------------------------------------------------------------- classes

SMALL_RANGES = [(0x2070, 0x209F), (0x1D2C, 0x1DBF), (0x02B0, 0x02FF), (0xA770, 0xA770), (0xAB5C, 0xAB5F),
                (0x10780, 0x107BF), (0x1DF00, 0x1DFFF)]


def is_mark(glyph):
    if glyph.category == "Mark":
        return True
    if glyph.unicode:
        cat = unicodedata.category(chr(int(glyph.unicode, 16)))
        if cat in ("Mn", "Me", "Sk"):
            return True
    return "comb" in glyph.name


def glyph_class(glyph):
    """'mark' (never touched), 'sup' (own lines), 'small' (scaled forms with their
    own lines, built from corrected glyphs) or 'main'."""
    n = glyph.name
    if is_mark(glyph):
        return "mark"
    if "superior" in n or n in ("ordfeminine", "ordmasculine"):
        return "sup"
    if any(t in n for t in ("inferior", ".sups", ".subs", ".sinf", ".numr", ".dnom")):
        return "small"
    if glyph.unicode:
        cp = int(glyph.unicode, 16)
        if "FRACTION" in unicodedata.name(chr(cp), "") and cp != 0x2044:
            return "small"
        if unicodedata.category(chr(cp)) == "Lm" or any(a <= cp <= b for a, b in SMALL_RANGES):
            return "small"
    return "main"


def master_lines(m, font=None):
    """Lines as the flat letters actually stop: top of x, H and l, bottom of p.
    (DM Sans' 40pt masters use a shorter ascender and descender, 700 and -200,
    and one italic master stores wrong values, so they are measured.)"""
    if font is None:
        return {"top": [m.xHeight, m.capHeight, m.ascender], "bottom": [0, m.descender]}

    def ext(name, fn):
        tan, cy = italic_params(font, m)
        ys = [p[1] for c in all_contours(font, font.glyphs[name].layers[m.id], m.id, tan, cy) for p in c.p]
        return round(fn(ys))

    return {"top": [ext("x", max), ext("H", max), ext("l", max)], "bottom": [0, ext("p", min)]}


def sup_lines(m, font):
    tan, cy = italic_params(font, m)
    ys = [p[1] for c in all_contours(font, font.glyphs["onesuperior"].layers[m.id], m.id, tan, cy) for p in c.p]
    return {"top": [round(max(ys))], "bottom": [round(min(ys))]}


def reverse_nodes(pts):
    """Reverse a closed contour [(x, y, type, smooth)], keeping segment types and smooth flags."""
    ons = [i for i, p in enumerate(pts) if p[2] != "offcurve"]
    n = len(ons)
    out = []
    for k in range(n - 1, -1, -1):
        end = ons[k]
        prev = ons[k - 1]
        offs = []
        i = (prev + 1) % len(pts)
        while i != end:
            offs.append(pts[i])
            i = (i + 1) % len(pts)
        pv = pts[prev]
        out.extend(offs[::-1])
        out.append((pv[0], pv[1], pts[end][2], pv[3]))
    return out


def propagated_anchors(font):
    """Anchors every glyph inherits from its components, exactly as glyphsLib
    computes them when compiling (flips rename top/bottom, transforms apply).
    Needed because a decomposed glyph no longer inherits anything."""
    from glyphsLib.builder.transformations import propagate_anchors as P

    glyphs = {g.name: g for g in font.glyphs}
    out, counts, layer_locations, cache = {}, {}, {}, {}
    master_locations, axes_triples = P._get_design_space_info(font)
    for name in P.depth_sorted_composite_glyphs(glyphs):
        glyph = glyphs[name]
        for layer in P._interesting_layers(glyph):
            loc = P._get_layer_location(layer, master_locations)
            if loc is not None:
                layer_locations[layer.layerId] = loc
            out.setdefault(name, {})[layer.layerId] = P.anchors_traversing_components(
                glyph, layer, glyphs, out, counts, None, layer_locations=layer_locations,
                axes_triples=axes_triples, variation_model_cache=cache)
    return out


def decompose_transformed(font, glyph, inherited=None):
    """Replace components that are rotated, flipped or scaled by their outlines
    (fontmake does the same when compiling), so they can be corrected."""
    from glyphsLib.classes import GSNode, GSPath
    from glyphsLib.types import Point

    def paths_of(name, mid, tf, depth=0):
        g = font.glyphs[name]
        if g is None or depth > 6:
            return []
        L = g.layers[mid]
        out = [(path_pts(p, tf)) for p in L.paths if p.closed]
        for c in L.components:
            a1, b1, c1, d1, e1, f1 = c.transform
            a0, b0, c0, d0, e0, f0 = tf
            out += paths_of(c.name, mid, (a0 * a1 + c0 * b1, b0 * a1 + d0 * b1, a0 * c1 + c0 * d1, b0 * c1 + d0 * d1,
                                          a0 * e1 + c0 * f1 + e0, b0 * e1 + d0 * f1 + f0), depth + 1)
        return out

    # decide per component across all masters, so every master keeps the same structure
    layers = [glyph.layers[m.id] for m in font.masters if glyph.layers[m.id] is not None]
    target = set()
    for L in layers:
        for i, c in enumerate(L.components):
            a, b, cc, d, e, f = c.transform
            g = font.glyphs[c.name]
            if g is not None and not is_mark(g) and not (abs(a - 1) < 1e-6 and abs(d - 1) < 1e-6
                                                         and abs(b) < 1e-6 and abs(cc) < 1e-6):
                target.add(i)
    if not target:
        return False
    done = False
    for m in font.masters:
        L = glyph.layers[m.id]
        if L is None:
            continue
        keep = []
        for i, c in enumerate(list(L.components)):
            a, b, cc, d, e, f = c.transform
            if i not in target:
                keep.append(c)
                continue
            for pts in paths_of(c.name, m.id, tuple(c.transform)):
                if a * d - b * cc < 0:
                    pts = reverse_nodes(pts)
                q = GSPath()
                q.closed = True
                q.nodes = [GSNode(Point(x, y), nodetype=t, smooth=sm) for x, y, t, sm in pts]
                L.paths.append(q)
            done = True
        if done:
            L.components = keep
            if inherited is not None:
                from glyphsLib.classes import GSAnchor
                L.anchors = [GSAnchor(name=x.name, position=Point(x.position.x, x.position.y))
                             for x in inherited.get(glyph.name, {}).get(L.layerId, [])]
    return done


def cubic_extrema(p0, p1, p2, p3):
    """Parameters t in (0, 1) where y(t) has a horizontal tangent, with y and kind."""
    a = -p0 + 3 * p1 - 3 * p2 + p3
    b = 2 * (p0 - 2 * p1 + p2)
    c = p1 - p0
    ts = []
    if abs(a) < 1e-9:
        if abs(b) > 1e-9:
            ts = [-c / b]
    else:
        disc = b * b - 4 * a * c
        if disc >= 0:
            r = math.sqrt(disc)
            ts = [(-b + r) / (2 * a), (-b - r) / (2 * a)]
    out = []
    for t in ts:
        if 0.02 < t < 0.98:
            u = 1 - t
            y = u ** 3 * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t ** 3 * p3
            # second derivative sign tells max from min
            d2 = 6 * a * t + 2 * b  # (scaled) y''(t)
            out.append((t, y, "top" if d2 < 0 else "bottom"))
    return out


def split_hidden_extremes(font, glyph, lines_by_master):
    """A curve can bulge past a line between two nodes. Add a node at the
    curve's true top or bottom (exact subdivision, shape unchanged) so the
    run logic can put it on the line. Done in every master at once."""
    from glyphsLib.classes import GSNode
    from glyphsLib.types import Point

    masters = [m for m in font.masters if glyph.layers[m.id] is not None]
    want = {}  # (path index, end node index) -> {master id: t}
    for m in masters:
        lines = lines_by_master[m.id]
        for pi, path in enumerate(glyph.layers[m.id].paths):
            nodes = path.nodes
            n = len(nodes)
            for j in range(n):
                if nodes[j].type != "curve" or n < 4:
                    continue
                p0, c1, c2 = nodes[(j - 3) % n], nodes[(j - 2) % n], nodes[(j - 1) % n]
                if c1.type != "offcurve" or c2.type != "offcurve":
                    continue
                for t, y, kind in cubic_extrema(p0.position.y, c1.position.y, c2.position.y, nodes[j].position.y):
                    tgt = target(kind, y, lines, False, BAND)
                    if tgt not in (None, "exact"):
                        want.setdefault((pi, j), {})[m.id] = t
    if not want:
        return 0
    for m in masters:
        L = glyph.layers[m.id]
        for pi in sorted({k[0] for k in want}):
            path = L.paths[pi]
            pts = [(nd.position.x, nd.position.y, nd.type, nd.smooth) for nd in path.nodes]
            n = len(pts)
            ons = [i for i in range(n) if pts[i][2] != "offcurve"]
            out = []
            for k, e in enumerate(ons):
                prev = ons[k - 1]
                offs = [(prev + 1 + q) % n for q in range((e - prev - 1) % n)]
                ts = want.get((pi, e))
                if ts is None or len(offs) != 2:
                    out += [pts[i] for i in offs] + [pts[e]]
                    continue
                t = ts.get(m.id)
                if t is None:  # no bulge in this master: split where the others did
                    t = sum(ts.values()) / len(ts)
                P0, P1, P2, P3 = pts[prev], pts[offs[0]], pts[offs[1]], pts[e]
                lerp = lambda a, b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                a1, b1, c1 = lerp(P0, P1), lerp(P1, P2), lerp(P2, P3)
                a2, b2 = lerp(a1, b1), lerp(b1, c1)
                M = lerp(a2, b2)
                out += [(a1[0], a1[1], "offcurve", False), (a2[0], a2[1], "offcurve", False), (M[0], M[1], "curve", True),
                        (b2[0], b2[1], "offcurve", False), (c1[0], c1[1], "offcurve", False), pts[e]]
            path.nodes = [GSNode(Point(x, y), nodetype=tp, smooth=sm) for x, y, tp, sm in out]
    return len(want)


def apply(src, out):
    font = glyphsLib.GSFont(src)
    main = {m.id: master_lines(m, font) for m in font.masters}
    sup = {m.id: sup_lines(m, font) for m in font.masters} if font.glyphs["onesuperior"] else None
    print("lines:", {m.name: (main[m.id], sup[m.id] if sup else None) for m in font.masters[:1] + font.masters[-1:]})
    inherited = propagated_anchors(font)
    log, partial_all = [], []
    changed = 0
    for g in font.glyphs:
        cls = glyph_class(g)
        if cls in ("mark", "small") or (cls == "sup" and sup is None):
            continue
        decompose_transformed(font, g, inherited)
        split_hidden_extremes(font, g, sup if cls == "sup" else main)
        n, partial = flatten_glyph(font, g, sup if cls == "sup" else main, log)
        changed += bool(n)
        if partial:
            partial_all.append(g.name)
    font.save(out)
    print(f"glyphs corrected: {changed}; left alone because they touch a line at some weights only: {len(partial_all)}")
    print("   ", " ".join(partial_all[:200]))
    for line in log[:40]:
        print("  ", line)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[0] == "apply":
        apply(args[1], args[2])
