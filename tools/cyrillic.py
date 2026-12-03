"""Cyrillic for AE Sans, built per master from DM Sans parts and geometric
primitives sized from each master's own stroke measurements.

Imported by extend.py's pipeline; relies on its context and registry.
"""
import math

import extend as E
from glyphsLib.classes import GSNode, GSPath
from glyphsLib.types import Point

# ---------------------------------------------------------------- measurements


def metrics(ctx):
    """Extra per-master measurements (cached on the context)."""
    if getattr(ctx, "_cy", None):
        return ctx._cy
    H = ctx.layer("H")
    bars = [p for p in H.paths if max(n.position.y for n in p.nodes) - min(n.position.y for n in p.nodes) < ctx.cap / 2]
    uc_bar = max(n.position.y for n in bars[0].nodes) - min(n.position.y for n in bars[0].nodes)
    o = ctx.layer("o")
    (ox0, oy0, ox1, oy1), (ix0, iy0, ix1, iy1) = [bbox_path(ctx, p) for p in o.paths[:2]]
    O = ctx.layer("O")
    (Ox0, Oy0, Ox1, Oy1), (Ix0, Iy0, Ix1, Iy1) = [bbox_path(ctx, p) for p in O.paths[:2]]
    m = dict(
        S=ctx.stem_uc, s=ctx.stem_lc, B=uc_bar, b=iy0 - oy0,
        uc_side=Ix0 - Ox0, uc_top=Oy1 - Iy1, lc_side=ix0 - ox0, lc_top=oy1 - iy1,
        os=-oy0, sbs=ctx.bbox("H")[0], sbl=ctx.bbox("n")[0], sbr=ctx.bbox("o")[0],
        C=ctx.cap, x=ctx.xh, asc=ctx.asc, desc=ctx.desc, Hw=ctx.adv("H"), nw=ctx.adv("n"),
        tail=ctx.cap * 0.2,
    )
    ctx._cy = m
    return m


def bbox_path(ctx, p):
    xs = [(n.position.x - n.position.y * ctx.t - ctx.ish) for n in p.nodes]
    ys = [n.position.y for n in p.nodes]
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- primitives

TENSION = 1.07  # DM Sans curves are slightly squarer than a circle


def ell_pts(cx, cy, rx, ry, a0, a1, first=True, k=TENSION):
    n = max(1, math.ceil(abs(a1 - a0) / 90 - 1e-9))
    da = math.radians((a1 - a0) / n)
    h = 4 / 3 * math.tan(da / 4) * k
    out = []
    a = math.radians(a0)
    if first:
        out.append((cx + rx * math.cos(a), cy + ry * math.sin(a), "line"))
    for _ in range(n):
        b = a + da
        p0 = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        p3 = (cx + rx * math.cos(b), cy + ry * math.sin(b))
        out.append((p0[0] - h * rx * math.sin(a), p0[1] + h * ry * math.cos(a), "offcurve"))
        out.append((p3[0] + h * rx * math.sin(b), p3[1] - h * ry * math.cos(b), "offcurve"))
        out.append((p3[0], p3[1], "curve"))
        a = b
    return out


def band(ctx, cx, cy, rxo, ryo, tv, th, a0, a1):
    """Partial elliptical stroke; outer radii rxo/ryo, side thickness tv,
    top/bottom thickness th. Terminals are cut along the radius."""
    outer = ell_pts(cx, cy, rxo, ryo, a0, a1)
    # keep a minimum counter so heavy weights don't collapse
    rxi, ryi = max(rxo - tv, rxo * 0.24), max(ryo - th, ryo * 0.24)
    inner = ell_pts(cx, cy, rxi, ryi, a1, a0)
    return E.ccw(ctx, outer + inner)


def ring(ctx, cx, cy, rxo, ryo, tv, th):
    o = ell_pts(cx, cy, rxo, ryo, 0, 360)[:-1]
    o[0] = (o[0][0], o[0][1], "curve")
    i = ell_pts(cx, cy, rxo - tv, ryo - th, 0, 360)[:-1]
    i[0] = (i[0][0], i[0][1], "curve")
    return [E.ccw(ctx, o), E.ccw(ctx, i, outer=False)]


def cup(ctx, x0, x1, ytop, ybot, tv, th):
    """U shape: two stems from ytop joined by a half-ellipse reaching ybot."""
    rx = (x1 - x0) / 2
    cx = x0 + rx
    ry = min(rx, (ytop - ybot) * 0.75)
    cy = ybot + ry
    pts = [(x0, ytop, "line"), (x0, cy, "line")]
    pts += ell_pts(cx, cy, rx, ry, 180, 360, first=False)
    pts += [(x1, ytop, "line"), (x1 - tv, ytop, "line"), (x1 - tv, cy, "line")]
    pts += ell_pts(cx, cy, rx - tv, ry - th, 360, 180, first=False)
    pts += [(x0 + tv, ytop, "line")]
    return E.ccw(ctx, pts)


def dbowl(ctx, xs, y0, y1, xr, tv, th, side="right"):
    """Flat-topped bowl (as in P, B, Ь) between y0 and y1, from the stem edge
    xs to the outer extreme xr. side='left' builds it facing left."""
    h = y1 - y0
    r = min(h / 2, abs(xr - xs) * 0.62)
    sgn = 1 if side == "right" else -1
    cy = y0 + h / 2
    xc = xr - sgn * r  # where the straight bars turn into the curve
    ry = h / 2
    if side == "right":
        outer = [(xs, y1, "line"), (xc, y1, "line")] + ell_pts(xc, cy, r, ry, 90, -90, first=False) + [(xs, y0, "line")]
        inner = [(xs, y0 + th, "line"), (xc, y0 + th, "line")] + ell_pts(xc, cy, r - tv, ry - th, -90, 90, first=False) + [(xs, y1 - th, "line")]
    else:
        outer = [(xs, y0, "line"), (xc, y0, "line")] + ell_pts(xc, cy, r, ry, 270, 90, first=False) + [(xs, y1, "line")]
        inner = [(xs, y1 - th, "line"), (xc, y1 - th, "line")] + ell_pts(xc, cy, r - tv, ry - th, 90, 270, first=False) + [(xs, y0 + th, "line")]
    return [E.ccw(ctx, outer), E.ccw(ctx, inner, outer=False)]


def diag(ctx, x_top, y_top, x_bot, y_bot, hw):
    """Straight diagonal stroke with horizontal width hw."""
    return E.poly(ctx, [(x_bot, y_bot), (x_bot + hw, y_bot), (x_top + hw, y_top), (x_top, y_top)])


def flip_y(ctx, cy):
    """Vertical flip about de-slanted y=cy (keeps italic slant direction)."""
    return (1, 0, -2 * ctx.t, -1, 2 * cy * ctx.t, 2 * cy)


def modified(ctx, name, fn):
    """Decomposed outline of `name` with fn(x, y) -> (x, y) applied in
    de-slanted space."""
    out = []
    for p in E.all_paths(ctx, name):
        for n in p.nodes:
            x, y = (n.position.x - n.position.y * ctx.t - ctx.ish), n.position.y
            nx, ny = fn(x, y)
            n.position = Point(*ctx.sl(nx, ny))
        out.append(p)
    return out


def transformed_paths(ctx, name, tr):
    """Decompose `name` under transform tr; reverse contours when tr flips,
    so overlaps with unflipped parts fill instead of cancelling."""
    det = tr[0] * tr[3] - tr[1] * tr[2]
    out = []
    for p in E.all_paths(ctx, name, tr):
        if det < 0:
            pts = [(n.position.x, n.position.y, n.type) for n in p.nodes]
            q = GSPath()
            q.closed = True
            q.nodes = [GSNode(Point(x, y), nodetype=t) for x, y, t in E.reverse_pts(pts)]
            p = q
        out.append(p)
    return out


def R(ctx, *a, **k):
    return E.rect(ctx, *a, **k)


# ---------------------------------------------------------------- builders


def tail_right(base, depth=None, lc=False):
    """Letter + descender at the right end of a bottom bar (Ц Щ Қ Ң ...)."""

    def b(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox(base)
        S, B = (m["s"], m["b"]) if lc else (m["S"], m["B"])
        d = depth or m["tail"]
        tx1 = X1 + S * 0.9
        paths = [R(ctx, X1 - S, 0, tx1, B), R(ctx, tx1 - S, -d, tx1, B)]
        return dict(width=ctx.adv(base) + S * 0.9, comps=[E.comp(base)], paths=paths)

    return b


def build_upper(font):
    A = E.add_glyph
    N = E.nice_name

    # direct reuse of Latin
    for cp, src in [(0x0410, "A"), (0x0412, "B"), (0x0415, "E"), (0x041A, "K"), (0x041C, "M"), (0x041D, "H"),
                    (0x041E, "O"), (0x0420, "P"), (0x0421, "C"), (0x0422, "T"), (0x0425, "X"), (0x0405, "S"),
                    (0x0406, "I"), (0x0408, "J"), (0x04C0, "I"), (0x051A, "Q"), (0x051C, "W"), (0x04AE, "Y"),
                    (0x04D8, "uni018F"), (0x04E8, "Obarred"), (0x0417, "three")]:
        if src in E.GLYPH:
            A(font, N(cp), cp, E.alias(src))

    def pe(ctx):
        m = metrics(ctx)
        W, S, B, sb = m["Hw"], m["S"], m["B"], m["sbs"]
        return dict(width=W, paths=[R(ctx, sb, 0, sb + S, m["C"]), R(ctx, W - sb - S, 0, W - sb, m["C"]), R(ctx, sb, m["C"] - B, W - sb, m["C"])])

    A(font, N(0x041F), 0x041F, pe)

    def stems_bottom(n_stems, wfac, tail=None):
        def b(ctx):
            m = metrics(ctx)
            S, B, sb, C = m["S"], m["B"], m["sbs"], m["C"]
            W = m["Hw"] * wfac
            x0, x1 = sb, W - sb
            xs = [x0 + (x1 - x0 - S) * i / (n_stems - 1) for i in range(n_stems)]
            paths = [R(ctx, x, 0, x + S, C) for x in xs]
            right = x1
            if tail == "right":
                right = x1 + S * 0.9
                paths.append(R(ctx, right - S, -m["tail"], right, B))
            if tail == "centre":
                c = (x0 + x1) / 2
                paths.append(R(ctx, c - S / 2, -m["tail"], c + S / 2, B))
            paths.append(R(ctx, x0, 0, right, B))
            return dict(width=W + (right - x1), paths=paths)

        return b

    A(font, N(0x0426), 0x0426, stems_bottom(2, 1.0, "right"))   # Ц
    A(font, N(0x0428), 0x0428, stems_bottom(3, 1.42))           # Ш
    A(font, N(0x0429), 0x0429, stems_bottom(3, 1.42, "right"))  # Щ
    A(font, N(0x040F), 0x040F, stems_bottom(2, 1.0, "centre"))  # Џ

    def ge(ctx):
        m = metrics(ctx)
        return dict(width=ctx.adv("L") - 20, paths=transformed_paths(ctx, "L", flip_y(ctx, m["C"] / 2)))

    A(font, N(0x0413), 0x0413, ge)  # Г

    def ge_up(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox(N(0x0413))
        return dict(width=ctx.adv(N(0x0413)), comps=[E.comp(N(0x0413))], paths=[R(ctx, X1 - m["S"], m["C"] - m["B"], X1, m["C"] + m["C"] * 0.17)])

    A(font, N(0x0490), 0x0490, ge_up)  # Ґ
    A(font, N(0x0492), 0x0492, E.stem_bar(N(0x0413), lambda c: c.cap * 0.47, reach=0.8))  # Ғ

    def soft(ctx):  # Ь = P flipped
        m = metrics(ctx)
        return dict(width=ctx.adv("P"), paths=transformed_paths(ctx, "P", flip_y(ctx, m["C"] / 2)))

    A(font, N(0x042C), 0x042C, soft)

    def be(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("P")
        return dict(width=ctx.adv("P"), comps=[E.comp(N(0x042C))], paths=[R(ctx, X0, m["C"] - m["B"], X1 - 25, m["C"])])

    A(font, N(0x0411), 0x0411, be)  # Б

    def hard(ctx):
        m = metrics(ctx)
        arm = m["Hw"] * 0.22
        return dict(width=ctx.adv(N(0x042C)) + arm, comps=[E.comp(N(0x042C), E.shift(ctx, arm, 0))],
                    paths=[R(ctx, m["sbs"] * 0.5, m["C"] - m["B"], m["sbs"] + arm + m["S"], m["C"])])

    A(font, N(0x042A), 0x042A, hard)  # Ъ

    def yeru(ctx):
        m = metrics(ctx)
        w = ctx.adv(N(0x042C))
        return dict(width=w + ctx.adv("I") - m["sbs"] * 0.4, comps=[E.comp(N(0x042C)), E.comp("I", E.shift(ctx, w - m["sbs"] * 0.4, 0))])

    A(font, N(0x042B), 0x042B, yeru)  # Ы

    def ereversed(ctx):
        m = metrics(ctx)
        W = ctx.adv("C")
        X0, Y0, X1, Y1 = ctx.bbox("C")
        # mirrored C: closed side now on the right
        xr_in = W - X0 - m["uc_side"]
        return dict(width=W, paths=transformed_paths(ctx, "C", E.mirror_x(ctx, W / 2)) + [R(ctx, W * 0.36, m["C"] / 2 - m["B"] / 2, xr_in + 2, m["C"] / 2 + m["B"] / 2)])

    A(font, N(0x042D), 0x042D, ereversed)  # Э

    def eukr(ctx):
        m = metrics(ctx)
        W = ctx.adv("C")
        X0, Y0, X1, Y1 = ctx.bbox("C")
        return dict(width=W, comps=[E.comp("C")],
                    paths=[R(ctx, X0 + m["uc_side"] - 2, m["C"] / 2 - m["B"] / 2, W * 0.64, m["C"] / 2 + m["B"] / 2)])

    A(font, N(0x0404), 0x0404, eukr)  # Є

    def yu(ctx):
        m = metrics(ctx)
        S, sb = m["S"], m["sbs"]
        Ox0, _, Ox1, _ = ctx.bbox("O")
        bar = m["Hw"] * 0.12
        dx = sb + S + bar - Ox0
        return dict(width=dx + ctx.adv("O"), comps=[E.comp("O", E.shift(ctx, dx, 0))],
                    paths=[R(ctx, sb, 0, sb + S, m["C"]), R(ctx, sb + S - 2, m["C"] / 2 - m["B"] / 2, sb + S + bar + m["uc_side"], m["C"] / 2 + m["B"] / 2)])

    A(font, N(0x042E), 0x042E, yu)  # Ю

    A(font, N(0x042F), 0x042F, mirrored("R"))  # Я
    A(font, N(0x0418), 0x0418, mirrored("N"))  # И

    def zhe(ctx):
        X0, Y0, X1, Y1 = ctx.bbox("K")
        m = metrics(ctx)
        a = X0 + m["S"] / 2
        adv = ctx.adv("K")
        dx = adv - 2 * a
        paths = E.all_paths(ctx, "K", E.shift(ctx, dx, 0)) + transformed_paths(ctx, "K", E.compose(E.shift(ctx, dx, 0), E.mirror_x(ctx, a)))
        return dict(width=dx + adv, paths=paths)

    A(font, N(0x0416), 0x0416, zhe)  # Ж

    def el(height_key, lc=False, de=False):
        def b(ctx):
            m = metrics(ctx)
            H = m[height_key]
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            W = (m["nw"] if lc else m["Hw"]) * (1.0 if not de else 1.08)
            sb = m["sbl"] if lc else m["sbs"]
            xr = W - sb
            lean = W * 0.17
            hw = S * 1.12
            paths = [R(ctx, xr - S, 0, xr, H), ]
            if de:
                xb = sb + S * 0.55
                xt = xb + lean
                paths += [R(ctx, xt, H - Bt, xr, H), diag(ctx, xt, H, xb, Bt * 0.5, hw),
                          R(ctx, xb - S * 0.55, 0, xr + S * 0.55, Bt),
                          R(ctx, xb - S * 0.55, -m["tail"], xb - S * 0.55 + S, Bt), R(ctx, xr + S * 0.55 - S, -m["tail"], xr + S * 0.55, Bt)]
                return dict(width=W + S * 0.55, paths=paths)
            xb = sb * 0.6
            xt = xb + lean
            paths += [R(ctx, xt, H - Bt, xr, H), diag(ctx, xt, H, xb, 0, hw)]
            return dict(width=W, paths=paths)

        return b

    A(font, N(0x041B), 0x041B, el("C"))           # Л
    A(font, N(0x0414), 0x0414, el("C", de=True))  # Д

    def lje(ctx):
        m = metrics(ctx)
        el_ = N(0x041B)
        X0, Y0, X1, Y1 = ctx.bbox(el_)
        s0 = ctx.bbox(N(0x042C))[0]
        dx = X1 - m["S"] - s0
        return dict(width=dx + ctx.adv(N(0x042C)), comps=[E.comp(el_), E.comp(N(0x042C), E.shift(ctx, dx, 0))])

    A(font, N(0x0409), 0x0409, lje)  # Љ

    def nje(ctx):
        m = metrics(ctx)
        S, sb, C, Bt = m["S"], m["sbs"], m["C"], m["B"]
        soft_ = N(0x042C)
        s0 = ctx.bbox(soft_)[0]
        gap = m["Hw"] * 0.42
        dx = sb + S + gap - s0
        # bowl top of Ь = height of P's bowl
        Py = [n.position.y for n in ctx.layer("P").paths[0].nodes]
        btop = C - sorted(set(round(v) for v in Py))[1]
        return dict(width=dx + ctx.adv(soft_), comps=[E.comp(soft_, E.shift(ctx, dx, 0))],
                    paths=[R(ctx, sb, 0, sb + S, C), R(ctx, sb + S - 2, btop - Bt, dx + s0 + 2, btop)])

    A(font, N(0x040A), 0x040A, nje)  # Њ

    def che(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("U")
        lift = m["C"] * 0.36
        paths = modified(ctx, "U", lambda x, y: (x, y + lift) if y < m["C"] * 0.5 else (x, y))
        paths.append(R(ctx, X1 - m["S"], 0, X1, m["C"] * 0.6))
        return dict(width=ctx.adv("U"), paths=paths)

    A(font, N(0x0427), 0x0427, che)  # Ч

    def u_cy(ctx):
        m = metrics(ctx)
        # lowercase y raised to sit on the baseline and fill the cap height
        sy = m["C"] / (m["x"] - m["desc"])
        paths = modified(ctx, "y", lambda x, y: (x, (y - m["desc"]) * sy))
        return dict(width=ctx.adv("y") + 10, paths=paths)

    A(font, N(0x0423), 0x0423, u_cy)  # У

    def ef(ctx):
        m = metrics(ctx)
        S, C = m["S"], m["C"]
        rx = m["Hw"] * 0.43
        ry = C * 0.33
        W = 2 * rx + 2 * m["sbr"]
        cx = W / 2
        return dict(width=W, paths=[R(ctx, cx - S / 2, 0, cx + S / 2, C)] + ring(ctx, cx, C / 2, rx, ry, m["uc_side"], m["B"]))

    A(font, N(0x0424), 0x0424, ef)  # Ф

    def tshe(desc_hook):
        def b(ctx):
            m = metrics(ctx)
            C = m["C"]
            X0, Y0, X1, Y1 = ctx.bbox("h")
            drop = ctx.xh - C * 0.58
            asc_y = ctx.bbox("h")[3]
            paths = modified(ctx, "h", lambda x, y: (x, C) if y > asc_y - 1 else ((x, y - drop) if (x > X0 + m["s"] + 1 and y > 60) else (x, y)))
            if desc_hook:
                # right leg continues below the baseline and curls left
                s_ = m["s"]
                rx1 = X1
                rx0 = rx1 - s_
                r = max(70, s_ * 1.05)
                cy = m["desc"] + 10 + r + s_ / 2
                for p in paths:
                    for n in p.nodes:
                        x, y = (n.position.x - n.position.y * ctx.t - ctx.ish), n.position.y
                        if abs(y) < 1 and x > rx0 - 1:
                            n.position = Point(*ctx.sl(x, cy - 3))
                paths.append(E.arc_stroke(ctx, rx0 + s_ / 2 - r, cy, r, s_, 0, -145))
            bar_l = X0 - m["Hw"] * 0.12
            lsb = max(0, m["sbs"] * 0.4 - bar_l)
            for p in paths:
                for n in p.nodes:
                    n.position = Point(n.position.x + lsb, n.position.y)
            paths.append(R(ctx, bar_l + lsb, C - m["B"], X0 + m["Hw"] * 0.42 + lsb, C))
            return dict(width=ctx.adv("h") + lsb, paths=paths)

        return b

    A(font, N(0x040B), 0x040B, tshe(False))  # Ћ
    A(font, N(0x0402), 0x0402, tshe(True))   # Ђ

    # accented and derived capitals
    for cp, base, mark in [(0x0401, N(0x0415), "dieresiscomb.case"), (0x0407, N(0x0406), "dieresiscomb.case"),
                           (0x0419, N(0x0418), "brevecomb.case"), (0x040E, N(0x0423), "brevecomb.case"),
                           (0x0403, N(0x0413), "acutecomb.case"), (0x040C, N(0x041A), "acutecomb.case"),
                           (0x040D, N(0x0418), "gravecomb.case"), (0x0400, N(0x0415), "gravecomb.case")]:
        A(font, N(cp), cp, accented(base, mark))

    # descender family
    for cp, base in [(0x0496, N(0x0416)), (0x049A, N(0x041A)), (0x04A2, N(0x041D)), (0x04B2, N(0x0425)),
                     (0x04B6, N(0x0427))]:
        A(font, N(cp), cp, tail_right(base))

    def te_desc(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("T")
        c = (X0 + X1) / 2
        return dict(width=ctx.adv("T"), comps=[E.comp("T")], paths=[R(ctx, c - m["S"] / 2, -m["tail"], c + m["S"] / 2 + m["S"] * 0.9, 2)])

    A(font, N(0x04AC), 0x04AC, te_desc)  # Ҭ


def mirrored(base):
    def b(ctx):
        w = ctx.adv(base)
        return dict(width=w, paths=transformed_paths(ctx, base, E.mirror_x(ctx, w / 2)))

    return b


def accented(base, mark, lc=False):
    def b(ctx):
        bx, by = E.anchor(ctx, base, "top")
        mx, my = E.anchor(ctx, mark, "_top")
        return dict(width=ctx.adv(base), comps=[E.comp(base), E.comp(mark, E.shift(ctx, bx - mx, by - my))])

    return b


def build_lower(font):
    A = E.add_glyph
    N = E.nice_name
    for cp, src in [(0x0430, "a"), (0x0435, "e"), (0x043E, "o"), (0x0440, "p"), (0x0441, "c"), (0x0443, "y"),
                    (0x0445, "x"), (0x0455, "s"), (0x0456, "i"), (0x0458, "j"), (0x04CF, "l"), (0x043A, "kgreenlandic"),
                    (0x045B, "hbar"), (0x04D9, "uni01DD"), (0x04E9, "obarred"), (0x051B, "q"), (0x051D, "w"), (0x04BB, "h")]:
        if src in E.GLYPH:
            A(font, N(cp), cp, E.alias(src))

    def lc(ctx):
        m = metrics(ctx)
        return m, m["s"], m["b"], m["sbl"], m["x"], m["nw"]

    def be(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        ox0, oy0, ox1, oy1 = ctx.bbox("o")
        top = m["C"]
        return dict(width=ctx.adv("o"), comps=[E.comp("o")],
                    paths=[R(ctx, ox0, x * 0.5, ox0 + m["lc_side"], top - b + 1), R(ctx, ox0, top - b, ox0 + (ox1 - ox0) * 0.82, top)])

    A(font, N(0x0431), 0x0431, be)  # б

    def ve(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.9
        mid = x * 0.53
        xr_lo = W - m["sbr"]
        xr_up = xr_lo - W * 0.06
        paths = [R(ctx, sb, 0, sb + s, x)]
        paths += dbowl(ctx, sb + s - 2, mid - b / 2, x, xr_up, m["lc_side"], b)
        paths += dbowl(ctx, sb + s - 2, 0, mid + b / 2, xr_lo, m["lc_side"], b)
        return dict(width=W, paths=paths)

    A(font, N(0x0432), 0x0432, ve)  # в

    def ge(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.74
        return dict(width=W, paths=[R(ctx, sb, 0, sb + s, x), R(ctx, sb, x - b, W - sb * 0.4, x)])

    A(font, N(0x0433), 0x0433, ge)  # г

    def ge_up(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        X0, Y0, X1, Y1 = ctx.bbox(N(0x0433))
        return dict(width=ctx.adv(N(0x0433)), comps=[E.comp(N(0x0433))], paths=[R(ctx, X1 - s, x - b, X1, x + x * 0.24)])

    A(font, N(0x0491), 0x0491, ge_up)  # ґ
    A(font, N(0x0493), 0x0493, E.stem_bar(N(0x0433), lambda c: c.xh * 0.47, reach=0.8))  # ғ

    def zhe(ctx):
        k = "kgreenlandic"
        X0, Y0, X1, Y1 = ctx.bbox(k)
        m = metrics(ctx)
        a = X0 + m["s"] / 2
        adv = ctx.adv(k)
        dx = adv - 2 * a
        return dict(width=dx + adv, paths=E.all_paths(ctx, k, E.shift(ctx, dx, 0)) + transformed_paths(ctx, k, E.compose(E.shift(ctx, dx, 0), E.mirror_x(ctx, a))))

    A(font, N(0x0436), 0x0436, zhe)  # ж

    def ze(mirror=False):
        def b_(ctx):
            m, s, b, sb, x, nw = lc(ctx)
            W = nw * 0.84
            os = m["os"]
            mid = x * 0.53
            tv = m["lc_side"]
            rx_l = W * 0.4
            cx_l = W - m["sbr"] - rx_l
            rx_u = W * 0.35
            cx_u = W - m["sbr"] - W * 0.03 - rx_u
            ry_u = (x + os - (mid - b / 2)) / 2
            cy_u = (x + os + mid - b / 2) / 2
            ry_l = (mid + b / 2 + os) / 2
            cy_l = (mid + b / 2 - os) / 2
            paths = [band(ctx, cx_u, cy_u, rx_u, ry_u, tv, b, 150, -90), band(ctx, cx_l, cy_l, rx_l, ry_l, tv, b, 90, -150),
                     R(ctx, min(cx_u, cx_l) - W * 0.1, mid - b / 2, max(cx_u, cx_l) + 2, mid + b / 2)]
            if mirror:
                pts_paths = []
                for p in paths:
                    pts = [((n.position.x - n.position.y * ctx.t - ctx.ish), n.position.y, n.type) for n in p.nodes]
                    pts_paths.append(E.ccw(ctx, [(W - px, py, t) for px, py, t in pts]))
                paths = pts_paths
            return dict(width=W, paths=paths)

        return b_

    A(font, N(0x0437), 0x0437, ze())             # з
    A(font, "openE", 0x025B, ze(mirror=True))    # ɛ (Latin open e)
    A(font, N(0x0511), 0x0511, E.alias("openE")) # ԑ

    def i_(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw
        hw = s * 1.15
        return dict(width=W, paths=[R(ctx, sb, 0, sb + s, x), R(ctx, W - sb - s, 0, W - sb, x), diag(ctx, W - sb - hw, x, sb, 0, hw)])

    A(font, N(0x0438), 0x0438, i_)  # и

    A(font, N(0x043B), 0x043B, _el_lc(False))  # л
    A(font, N(0x0434), 0x0434, _el_lc(True))   # д

    def em(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 1.2
        hw = s * 1.12
        cx = W / 2
        return dict(width=W, paths=[R(ctx, sb, 0, sb + s, x), R(ctx, W - sb - s, 0, W - sb, x),
                                    E.poly(ctx, [(sb, x), (sb + hw, x), (cx + hw / 2, 0), (cx - hw / 2, 0)]),
                                    E.poly(ctx, [(W - sb - hw, x), (W - sb, x), (cx + hw / 2, 0), (cx - hw / 2, 0)])])

    A(font, N(0x043C), 0x043C, em)  # м

    def en(top):
        def b_(ctx):
            m, s, b, sb, x, nw = lc(ctx)
            W = nw
            y0 = x - b if top else x * 0.5 - b / 2
            return dict(width=W, paths=[R(ctx, sb, 0, sb + s, x), R(ctx, W - sb - s, 0, W - sb, x), R(ctx, sb, y0, W - sb, y0 + b)])

        return b_

    A(font, N(0x043D), 0x043D, en(False))  # н
    A(font, N(0x043F), 0x043F, en(True))   # п

    def te(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.86
        return dict(width=W, paths=[R(ctx, sb * 0.4, x - b, W - sb * 0.4, x), R(ctx, W / 2 - s / 2, 0, W / 2 + s / 2, x)])

    A(font, N(0x0442), 0x0442, te)  # т

    def ef(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        d_s0 = ctx.bbox("d")[2] - s
        b_s0 = ctx.bbox("b")[0]
        dx = d_s0 - b_s0
        return dict(width=dx + ctx.adv("b"), comps=[E.comp("d"), E.comp("b", E.shift(ctx, dx, 0))],
                    paths=[R(ctx, d_s0, m["desc"], d_s0 + s, 2)])

    A(font, N(0x0444), 0x0444, ef)  # ф

    def stems_bottom(n_stems, wfac, tail=None):
        def b_(ctx):
            m, s, b, sb, x, nw = lc(ctx)
            W = nw * wfac
            x0, x1 = sb, W - sb
            xs = [x0 + (x1 - x0 - s) * i / (n_stems - 1) for i in range(n_stems)]
            paths = [R(ctx, xx, 0, xx + s, x) for xx in xs]
            right = x1
            td = -m["desc"] * 0.75
            if tail == "right":
                right = x1 + s * 0.9
                paths.append(R(ctx, right - s, -td, right, b))
            if tail == "centre":
                c = (x0 + x1) / 2
                paths.append(R(ctx, c - s / 2, -td, c + s / 2, b))
            paths.append(R(ctx, x0, 0, right, b))
            return dict(width=W + (right - x1), paths=paths)

        return b_

    A(font, N(0x0446), 0x0446, stems_bottom(2, 1.0, "right"))   # ц
    A(font, N(0x0448), 0x0448, stems_bottom(3, 1.45))           # ш
    A(font, N(0x0449), 0x0449, stems_bottom(3, 1.45, "right"))  # щ
    A(font, N(0x045F), 0x045F, stems_bottom(2, 1.0, "centre"))  # џ

    def che(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        lift = x * 0.36
        X0, Y0, X1, Y1 = ctx.bbox("u")
        stem0 = X1 - s
        paths = modified(ctx, "u", lambda px, py: (px, py + lift) if (py < x * 0.5 and not (abs(py) < 1 and px > stem0 - 12)) else (px, py))
        return dict(width=ctx.adv("u"), paths=paths)

    A(font, N(0x0447), 0x0447, che)  # ч

    def soft(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.92
        return dict(width=W, paths=[R(ctx, sb, 0, sb + s, x)] + dbowl(ctx, sb + s - 2, 0, x * 0.58, W - m["sbr"], m["lc_side"], b))

    A(font, N(0x044C), 0x044C, soft)  # ь

    def hard(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        arm = nw * 0.2
        return dict(width=ctx.adv(N(0x044C)) + arm, comps=[E.comp(N(0x044C), E.shift(ctx, arm, 0))],
                    paths=[R(ctx, sb * 0.4, x - b, sb + arm + s, x)])

    A(font, N(0x044A), 0x044A, hard)  # ъ

    def yeru(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        w = ctx.adv(N(0x044C))
        return dict(width=w + s + sb * 1.2, comps=[E.comp(N(0x044C))], paths=[R(ctx, w + sb * 0.2, 0, w + sb * 0.2 + s, x)])

    A(font, N(0x044B), 0x044B, yeru)  # ы

    def e_rev(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = ctx.adv("c")
        X0, Y0, X1, Y1 = ctx.bbox("c")
        return dict(width=W, paths=transformed_paths(ctx, "c", E.mirror_x(ctx, W / 2)) + [R(ctx, W * 0.34, x / 2 - b / 2, W - X0 - m["lc_side"] + 2, x / 2 + b / 2)])

    A(font, N(0x044D), 0x044D, e_rev)  # э

    def e_ukr(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = ctx.adv("c")
        X0, Y0, X1, Y1 = ctx.bbox("c")
        return dict(width=W, comps=[E.comp("c")], paths=[R(ctx, X0 + m["lc_side"] - 2, x / 2 - b / 2, W * 0.66, x / 2 + b / 2)])

    A(font, N(0x0454), 0x0454, e_ukr)  # є

    def yu(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        ox0 = ctx.bbox("o")[0]
        bar = nw * 0.1
        dx = sb + s + bar - ox0
        return dict(width=dx + ctx.adv("o"), comps=[E.comp("o", E.shift(ctx, dx, 0))],
                    paths=[R(ctx, sb, 0, sb + s, x), R(ctx, sb + s - 2, x / 2 - b / 2, sb + s + bar + m["lc_side"], x / 2 + b / 2)])

    A(font, N(0x044E), 0x044E, yu)  # ю

    def ya(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.92
        sx0 = W - sb - s
        y0 = x * 0.4
        paths = [R(ctx, sx0, 0, sx0 + s, x)] + dbowl(ctx, sx0 + 2, y0, x, m["sbr"], m["lc_side"], b, side="left")
        hw = s * 1.15
        paths.append(diag(ctx, W * 0.42, y0 + b * 0.5, sb * 0.5, 0, hw))
        return dict(width=W, paths=paths)

    A(font, N(0x044F), 0x044F, ya)  # я

    def lje(soft_on):
        def b_(ctx):
            m, s, b, sb, x, nw = lc(ctx)
            base = soft_on
            s0 = ctx.bbox(N(0x044C))[0]
            if base == N(0x043B):
                X0, Y0, X1, Y1 = ctx.bbox(base)
                dx = X1 - s - s0
                return dict(width=dx + ctx.adv(N(0x044C)), comps=[E.comp(base), E.comp(N(0x044C), E.shift(ctx, dx, 0))])
            gap = nw * 0.4
            dx = sb + s + gap - s0
            btop = x * 0.58
            return dict(width=dx + ctx.adv(N(0x044C)), comps=[E.comp(N(0x044C), E.shift(ctx, dx, 0))],
                        paths=[R(ctx, sb, 0, sb + s, x), R(ctx, sb + s - 2, btop - b, dx + s0 + 2, btop)])

        return b_

    A(font, N(0x0459), 0x0459, lje(N(0x043B)))  # љ
    A(font, N(0x045A), 0x045A, lje("nje"))      # њ

    def dje(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("h")
        r = max(70, s * 1.05)
        cy = m["desc"] + 10 + r + s / 2
        rx0 = X1 - s
        paths = modified(ctx, "h", lambda px, py: (px, cy - 3) if (abs(py) < 1 and px > rx0 - 1) else (px, py))
        paths.append(E.arc_stroke(ctx, rx0 + s / 2 - r, cy, r, s, 0, -145))
        return dict(width=ctx.adv("hbar"), comps=[], paths=paths + [p for p in E.all_paths(ctx, "hbar") if len(p.nodes) == 4])

    A(font, N(0x0452), 0x0452, dje)  # ђ

    for cp, base, mark in [(0x0451, N(0x0435), "dieresiscomb"), (0x0457, "dotlessi" if "dotlessi" in E.GLYPH else "idotless", "dieresiscomb"),
                           (0x0439, N(0x0438), "brevecomb"), (0x045E, N(0x0443), "brevecomb"),
                           (0x0453, N(0x0433), "acutecomb"), (0x045C, N(0x043A), "acutecomb"),
                           (0x045D, N(0x0438), "gravecomb"), (0x0450, N(0x0435), "gravecomb")]:
        A(font, N(cp), cp, accented(base, mark))

    for cp, base in [(0x0497, N(0x0436)), (0x049B, N(0x043A)), (0x04A3, N(0x043D)), (0x04B3, N(0x0445)), (0x04B7, N(0x0447))]:
        A(font, N(cp), cp, tail_right(base, depth=None, lc=True))

    def te_desc(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = ctx.adv(N(0x0442))
        return dict(width=W, comps=[E.comp(N(0x0442))], paths=[R(ctx, W / 2 - s / 2, -m["tail"] * 0.85, W / 2 + s / 2 + s * 0.9, 2)])

    A(font, N(0x04AD), 0x04AD, te_desc)  # ҭ

    def ue(ctx):  # ү straight y: v on a stem
        m, s, b, sb, x, nw = lc(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("v")
        c = (X0 + X1) / 2
        lift = -m["desc"] * 0.0
        return dict(width=ctx.adv("v"), comps=[E.comp("v")], paths=[R(ctx, c - s / 2, m["desc"], c + s / 2, x * 0.2)])

    A(font, N(0x04AF), 0x04AF, ue)  # ү


def _el_lc(de):
    def b(ctx):
        m = metrics(ctx)
        H, S, Bt = m["x"], m["s"], m["b"]
        W = m["nw"] * (1.0 if not de else 1.06)
        sb = m["sbl"]
        xr = W - sb
        lean = W * 0.15
        hw = S * 1.12
        paths = [R(ctx, xr - S, 0, xr, H)]
        td = -m["desc"] * 0.75
        if de:
            xb = sb + S * 0.55
            xt = xb + lean
            paths += [R(ctx, xt, H - Bt, xr, H), diag(ctx, xt, H, xb, Bt * 0.5, hw),
                      R(ctx, xb - S * 0.55, 0, xr + S * 0.55, Bt),
                      R(ctx, xb - S * 0.55, -td, xb - S * 0.55 + S, Bt), R(ctx, xr + S * 0.55 - S, -td, xr + S * 0.55, Bt)]
            return dict(width=W + S * 0.55, paths=paths)
        xb = sb * 0.6
        xt = xb + lean
        paths += [R(ctx, xt, H - Bt, xr, H), diag(ctx, xt, H, xb, 0, hw)]
        return dict(width=W, paths=paths)

    return b


def build(font):
    for m in font.masters:
        metrics(E.CTX[m.id])
    build_upper(font)
    build_lower(font)
    build_extra(font)


# ---------------------------------------------------------------- Plus / Pro / historical


def by_cp(cp):
    for g in E.GLYPH.values():
        if g.unicode and int(g.unicode, 16) == cp:
            return g.name
    raise KeyError(hex(cp))


def stem_tail(base, lc=False, at="stem"):
    """Short bar to the right of the stem's foot plus a descender (Ӷ ӷ)."""

    def b(ctx):
        m = metrics(ctx)
        S, B = (m["s"], m["b"]) if lc else (m["S"], m["B"])
        X0 = ctx.bbox(base)[0]
        x1 = X0 + S + S * 0.9
        d = m["tail"] * (0.85 if lc else 1)
        return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, X0, 0, x1, B), R(ctx, x1 - S, -d, x1, B)])

    return b


def right_stem_hook(base, lc=False):
    """Right stem continues below the baseline and curls left (Ӈ Ԓ)."""

    def b(ctx):
        m = metrics(ctx)
        S = m["s"] if lc else m["S"]
        X0, Y0, X1, Y1 = ctx.bbox(base)
        rx0 = X1 - S
        r = max(70, S * 1.05)
        cy = m["desc"] + 10 + r + S / 2
        paths = modified(ctx, base, lambda x, y: (x, cy - 3) if (abs(y) < 1 and x > rx0 - 1) else (x, y))
        paths.append(E.arc_stroke(ctx, rx0 + S / 2 - r, cy, r, S, 0, -145))
        return dict(width=ctx.adv(base), paths=paths)

    return b


def mid_hook(base, lc=False):
    """Stem + hook leaving the stem mid-height, curving right and down past
    the baseline (Ҕ ҕ Ӄ ӄ)."""

    def b(ctx):
        m = metrics(ctx)
        S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
        H = m["x"] if lc else m["C"]
        X0 = ctx.bbox(base)[0]
        xs = X0 + S
        ytop = H * 0.58
        ybot = m["desc"] * 0.75
        rx = (m["nw"] if lc else m["Hw"]) * 0.34
        cy = (ytop + ybot) / 2
        ry = (ytop - ybot) / 2
        cx = xs + rx * 0.35
        paths = [band(ctx, cx, cy, rx, ry, S, Bt, 90, -115), R(ctx, xs - 2, ytop - Bt, cx + 2, ytop)]
        return dict(width=max(ctx.adv(base), cx + rx + 40), comps=[E.comp(base)], paths=paths)

    return b


def build_extra(font):
    A = E.add_glyph
    N = E.nice_name
    up, lo = False, True  # values of the builders' lc ("is lowercase") flag for capitals and lowercase

    def schwa_alias(ctx):
        return E.alias(by_cp(0x018F))(ctx)

    A(font, N(0x04D8), 0x04D8, schwa_alias)

    def ue_bar(base, lc):
        def b(ctx):
            m = metrics(ctx)
            X0, Y0, X1, Y1 = ctx.bbox(base)
            c = (X0 + X1) / 2
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            y = m["x"] * 0.02 if lc else m["C"] * 0.3
            hw = S / 2 + (m["nw"] if lc else m["Hw"]) * 0.2
            return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, c - hw, y - Bt / 2, c + hw, y + Bt / 2)])

        return b

    A(font, N(0x04B0), 0x04B0, ue_bar(by_cp(0x04AE), up))
    A(font, N(0x04B1), 0x04B1, ue_bar(by_cp(0x04AF), lo))

    def shha(ctx):
        che = by_cp(0x0427)
        m = metrics(ctx)
        w = ctx.adv(che)
        return dict(width=w, paths=transformed_paths(ctx, che, E.rotate180(ctx, w / 2, m["C"] / 2)))

    A(font, N(0x04BA), 0x04BA, shha)  # Һ

    def tail_mid(base, lc):
        def b(ctx):
            m = metrics(ctx)
            X0, Y0, X1, Y1 = ctx.bbox(base)
            c = (X0 + X1) / 2
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            d = m["tail"] * (0.85 if lc else 1)
            return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, c - S * 0.45, -d, c + S * 0.45, Bt * 0.6)])

        return b

    for cp, base, lc in [(0x0498, by_cp(0x0417), up), (0x0499, by_cp(0x0437), lo), (0x04AA, "C", up), (0x04AB, "c", lo)]:
        A(font, N(cp), cp, tail_mid(base, lc))

    def k_vstroke(base, lc):
        def b(ctx):
            m = metrics(ctx)
            X0, Y0, X1, Y1 = ctx.bbox(base)
            S = m["s"] if lc else m["S"]
            H = m["x"] if lc else m["C"]
            x = X0 + S + (X1 - X0) * 0.22
            t = S * 0.62
            return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, x - t / 2, H * 0.28, x + t / 2, H * 0.72)])

        return b

    A(font, N(0x049C), 0x049C, k_vstroke("K", up))
    A(font, N(0x049D), 0x049D, k_vstroke("kgreenlandic", lo))
    A(font, N(0x049E), 0x049E, E.stem_bar("K", lambda c: c.cap * 0.8, reach=0.7))
    A(font, N(0x049F), 0x049F, E.stem_bar("k", lambda c: c.asc * 0.8, reach=0.7))

    def bashkir_qa(base, lc):
        def b(ctx):
            m = metrics(ctx)
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            H = m["x"] if lc else m["C"]
            sb = m["sbl"] if lc else m["sbs"]
            arm = (m["nw"] if lc else m["Hw"]) * 0.22
            return dict(width=ctx.adv(base) + arm, comps=[E.comp(base, E.shift(ctx, arm, 0))], paths=[R(ctx, sb * 0.4, H - Bt, sb + arm + S, H)])

        return b

    A(font, N(0x04A0), 0x04A0, bashkir_qa("K", up))
    A(font, N(0x04A1), 0x04A1, bashkir_qa("kgreenlandic", lo))

    def en_ghe(base, lc):
        def b(ctx):
            m = metrics(ctx)
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            H = m["x"] if lc else m["C"]
            X0, Y0, X1, Y1 = ctx.bbox(base)
            arm = (m["nw"] if lc else m["Hw"]) * 0.32
            return dict(width=ctx.adv(base) + arm, comps=[E.comp(base)], paths=[R(ctx, X1 - S, H - Bt, X1 + arm, H)])

        return b

    A(font, N(0x04A4), 0x04A4, en_ghe("H", up))
    A(font, N(0x04A5), 0x04A5, en_ghe(by_cp(0x043D), lo))

    def te_tse(base_t, base_tse, lc):
        def b(ctx):
            m = metrics(ctx)
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            H = m["x"] if lc else m["C"]
            arm = (m["nw"] if lc else m["Hw"]) * 0.3
            sb = m["sbl"] if lc else m["sbs"]
            return dict(width=ctx.adv(base_tse) + arm, comps=[E.comp(base_tse, E.shift(ctx, arm, 0))], paths=[R(ctx, sb * 0.4, H - Bt, sb + arm + S, H)])

        return b

    A(font, N(0x04B4), 0x04B4, te_tse("T", by_cp(0x0426), up))
    A(font, N(0x04B5), 0x04B5, te_tse(by_cp(0x0442), by_cp(0x0446), lo))

    def che_vstroke(base, lc):
        def b(ctx):
            m = metrics(ctx)
            X0, Y0, X1, Y1 = ctx.bbox(base)
            S = m["s"] if lc else m["S"]
            H = m["x"] if lc else m["C"]
            x = (X0 + X1) / 2 + S * 0.2
            t = S * 0.62
            return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, x - t / 2, H * 0.12, x + t / 2, H * 0.62)])

        return b

    A(font, N(0x04B8), 0x04B8, che_vstroke(by_cp(0x0427), up))
    A(font, N(0x04B9), 0x04B9, che_vstroke(by_cp(0x0447), lo))

    A(font, N(0x0494), 0x0494, mid_hook(by_cp(0x0413)))
    A(font, N(0x0495), 0x0495, mid_hook(by_cp(0x0433), lc=True))

    def ka_hook(lc):
        def b(ctx):
            m = metrics(ctx)
            S = m["s"] if lc else m["S"]
            H = m["x"] if lc else m["C"]
            sb = m["sbl"] if lc else m["sbs"]
            W = (m["nw"] if lc else m["Hw"]) * 0.86
            hw = S * 1.15
            arm = diag(ctx, W - sb - hw, H, sb + S - hw * 0.4, H * 0.5, hw)
            r = mid_hook("I" if not lc else "idotless")(ctx)
            return dict(width=max(W, r["width"]), paths=[R(ctx, sb, 0, sb + S, H), arm] + r["paths"])

        return b

    A(font, N(0x04C3), 0x04C3, ka_hook(False))
    A(font, N(0x04C4), 0x04C4, ka_hook(True))

    for cp, base, lc in [(0x04C5, by_cp(0x041B), up), (0x04C6, by_cp(0x043B), lo), (0x04C9, "H", up), (0x04CA, by_cp(0x043D), lo),
                         (0x04CD, "M", up), (0x04CE, by_cp(0x043C), lo), (0x048A, by_cp(0x0419), up), (0x048B, by_cp(0x0439), lo),
                         (0x0524, by_cp(0x041F), up), (0x0525, by_cp(0x043F), lo), (0x052E, by_cp(0x041B), up), (0x052F, by_cp(0x043B), lo),
                         (0x0526, by_cp(0x04BA), up), (0x0527, "h", lo), (0x04FC, "X", up), (0x04FD, "x", lo)]:
        A(font, N(cp), cp, tail_right(base, lc=lc))

    A(font, N(0x04C7), 0x04C7, right_stem_hook("H"))
    A(font, N(0x04C8), 0x04C8, right_stem_hook(by_cp(0x043D), lc=True))
    A(font, N(0x0512), 0x0512, right_stem_hook(by_cp(0x041B)))
    A(font, N(0x0513), 0x0513, right_stem_hook(by_cp(0x043B), lc=True))
    A(font, N(0x0528), 0x0528, E.stem_hook("H", "bottom-left", "left"))
    A(font, N(0x0529), 0x0529, E.stem_hook(by_cp(0x043D), "bottom-left", "left"))
    A(font, N(0x04F6), 0x04F6, stem_tail(by_cp(0x0413)))
    A(font, N(0x04F7), 0x04F7, stem_tail(by_cp(0x0433), lc=True))
    A(font, N(0x04FA), 0x04FA, E.stem_hook(by_cp(0x0492), "bottom-left", "left"))
    A(font, N(0x04FB), 0x04FB, E.stem_hook(by_cp(0x0493), "bottom-left", "left"))
    A(font, N(0x04FE), 0x04FE, E.centred_bar("X", lambda c: c.cap * 0.5, lambda c, a, b: (b - a) * 0.32))
    A(font, N(0x04FF), 0x04FF, E.centred_bar("x", lambda c: c.xh * 0.5, lambda c, a, b: (b - a) * 0.32))

    def ezh(lc):
        """Ӡ Ʒ (flat top, diagonal, round lower bowl); lowercase descends."""

        def b(ctx):
            m = metrics(ctx)
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            side = m["lc_side"] if lc else m["uc_side"]
            top = m["x"] if lc else m["C"]
            bot = m["desc"] * 0.9 if lc else 0
            W = (m["nw"] * 0.88) if lc else ctx.adv("three")
            sbx = m["sbr"]
            mid = bot + (top - bot) * 0.5
            rx = (W - 2 * sbx) / 2
            cx = sbx + rx
            os = m["os"]
            ry = (mid + Bt / 2 - (bot - os)) / 2
            cy = (mid + Bt / 2 + bot - os) / 2
            hw = S * 1.15
            x_top_r = W - sbx - W * 0.04
            paths = [R(ctx, sbx + W * 0.05, top - Bt, x_top_r, top),
                     diag(ctx, x_top_r - hw, top, cx - hw * 0.5, mid - Bt * 0.2, hw),
                     band(ctx, cx, cy, rx, ry, side, Bt, 90, -150),
                     R(ctx, cx - hw * 0.5, mid - Bt / 2, cx + 2, mid + Bt / 2)]
            return dict(width=W, paths=paths)

        return b

    A(font, "Ezh", 0x01B7, ezh(False))
    A(font, "ezh", 0x0292, ezh(True))
    A(font, N(0x04E0), 0x04E0, E.alias("Ezh"))
    A(font, N(0x04E1), 0x04E1, E.alias("ezh"))
    A(font, "Ezhreversed", 0x01B8, mirrored("Ezh"))
    A(font, "ezhreversed", 0x01B9, mirrored("ezh"))
    A(font, "Eopen", 0x0190, mirrored(by_cp(0x0417)))
    A(font, N(0x0510), 0x0510, E.alias("Eopen"))

    def semisoft(base, lc):
        """Ҍ ҍ / Ѣ ѣ: soft sign with a taller stem and a crossbar."""

        def b(ctx):
            m = metrics(ctx)
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            H = m["x"] if lc else m["C"]
            top = m["asc"] if lc else m["C"] * 1.0
            X0 = ctx.bbox(base)[0]
            y = (H + top) / 2 if lc else H * 0.78
            return dict(width=ctx.adv(base), comps=[E.comp(base)],
                        paths=[R(ctx, X0, H - 2, X0 + S, top), R(ctx, X0 - S * 0.9, y - Bt / 2, X0 + S + S * 1.6, y + Bt / 2)])

        return b

    A(font, N(0x048C), 0x048C, semisoft(by_cp(0x042C), up))
    A(font, N(0x048D), 0x048D, semisoft(by_cp(0x044C), lo))
    A(font, N(0x0462), 0x0462, semisoft(by_cp(0x042C), up))
    A(font, N(0x0463), 0x0463, semisoft(by_cp(0x044C), lo))

    def er_tick(base, lc):
        def b(ctx):
            m = metrics(ctx)
            S = m["s"] if lc else m["S"]
            X0, Y0, X1, Y1 = ctx.bbox(base)
            H = m["x"] if lc else m["C"]
            yb = H * (0.35 if lc else 0.5)
            return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[diag(ctx, X1 - S * 0.2, yb + H * 0.32, X1 - S * 1.6, yb - H * 0.12, S * 0.8)])

        return b

    A(font, N(0x048E), 0x048E, er_tick("P", up))
    A(font, N(0x048F), 0x048F, er_tick("p", lo))

    # historical letters that reuse existing forms
    for cp, src in [(0x0472, "Obarred"), (0x0473, "obarred"), (0x047A, "O"), (0x047B, "o"), (0x0474, "V"), (0x0475, "v"),
                    (0xA640, by_cp(0x0417)), (0xA641, by_cp(0x0437)), (0x0470, None), (0x0471, None)]:
        if src:
            A(font, N(cp), cp, E.alias(src))

    def iotified(base, lc):
        """Ѥ ѥ Ꙗ ꙗ: І joined by a bar to the following letter."""

        def b(ctx):
            m = metrics(ctx)
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            H = m["x"] if lc else m["C"]
            sb = m["sbl"] if lc else m["sbs"]
            bx0 = ctx.bbox(base)[0]
            gap = (m["nw"] if lc else m["Hw"]) * 0.08
            dx = sb + S + gap - bx0 + S * 0.3
            return dict(width=dx + ctx.adv(base), comps=[E.comp(base, E.shift(ctx, dx, 0))],
                        paths=[R(ctx, sb, 0, sb + S, H), R(ctx, sb + S - 2, H / 2 - Bt / 2, dx + bx0 + S * 0.6, H / 2 + Bt / 2)])

        return b

    A(font, N(0x0464), 0x0464, iotified(by_cp(0x0404), up))
    A(font, N(0x0465), 0x0465, iotified(by_cp(0x0454), lo))
    A(font, N(0xA656), 0xA656, iotified("A", up))
    A(font, N(0xA657), 0xA657, iotified("a", lo))

    def uk(up_):
        def b(ctx):
            o, y = ("O", by_cp(0x0423)) if up_ else ("o", "y")
            w = ctx.adv(o)
            return dict(width=w + ctx.adv(y) - 20, comps=[E.comp(o), E.comp(y, E.shift(ctx, w - 20, 0))])

        return b

    A(font, N(0xA64A), 0xA64A, uk(True))
    A(font, N(0xA64B), 0xA64B, uk(False))
