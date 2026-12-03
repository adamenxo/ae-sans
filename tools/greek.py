"""Greek for AE Sans (monotonic + polytonic), built per master from DM Sans
parts and the geometric primitives in cyrillic.py."""
import extend as E
import cyrillic as CY
from cyrillic import R, band, cup, diag, metrics, modified, ring, transformed_paths


def bc(cp):
    return CY.by_cp(cp)


def build_upper(font):
    A, N = E.add_glyph, E.nice_name
    for cp, src in [(0x0391, "A"), (0x0392, "B"), (0x0395, "E"), (0x0396, "Z"), (0x0397, "H"), (0x0399, "I"),
                    (0x039A, "K"), (0x039C, "M"), (0x039D, "N"), (0x039F, "O"), (0x03A1, "P"), (0x03A4, "T"),
                    (0x03A5, "Y"), (0x03A7, "X"), (0x0393, bc(0x0413)), (0x03A0, bc(0x041F)), (0x03A6, bc(0x0424)),
                    (0x039B, bc(0x0245)), (0x0398, "Obarred"), (0x03F4, "Obarred"), (0x03F9, "C"), (0x037F, "J"),
                    (0x03FD, bc(0x0186))]:
        A(font, N(cp), cp, E.alias(src))

    def delta(ctx):
        m = metrics(ctx)
        lam = bc(0x039B)
        X0, Y0, X1, Y1 = ctx.bbox(lam)
        return dict(width=ctx.adv(lam), comps=[E.comp(lam)], paths=[R(ctx, X0 + 2, 0, X1 - 2, m["B"])])

    A(font, N(0x0394), 0x0394, delta)

    def xi(ctx):
        m = metrics(ctx)
        W, B, C, sb = ctx.adv("E") * 1.04, m["B"], m["C"], m["sbs"] * 0.75
        inset = W * 0.13
        return dict(width=W, paths=[R(ctx, sb, C - B, W - sb, C), R(ctx, sb + inset, C / 2 - B / 2, W - sb - inset, C / 2 + B / 2), R(ctx, sb, 0, W - sb, B)])

    A(font, N(0x039E), 0x039E, xi)

    def sigma(ctx):
        m = metrics(ctx)
        W, B, C, S, sb = ctx.adv("E") * 1.06, m["B"], m["C"], m["S"], m["sbs"] * 0.75
        hw = S * 1.18
        xv = sb + W * 0.46
        return dict(width=W, paths=[R(ctx, sb, C - B, W - sb, C), R(ctx, sb, 0, W - sb, B),
                                    diag(ctx, sb, C - B * 0.5, xv - hw, C / 2, hw), diag(ctx, xv - hw, C / 2, sb, B * 0.5, hw)])

    A(font, N(0x03A3), 0x03A3, sigma)

    def psi(ctx):
        m = metrics(ctx)
        W, S, B, C, sb = m["Hw"] * 1.08, m["S"], m["B"], m["C"], m["sbs"] * 0.8
        cx = W / 2
        return dict(width=W, paths=[cup(ctx, sb, W - sb, C, C * 0.28, m["uc_side"], B), R(ctx, cx - S / 2, 0, cx + S / 2, C)])

    A(font, N(0x03A8), 0x03A8, psi)

    def omega(ctx):
        m = metrics(ctx)
        W, B, C, side = ctx.adv("O") * 0.98, m["B"], m["C"], m["uc_side"]
        sb = m["sbs"] * 0.6
        cx = W / 2
        rx = W / 2 - sb - W * 0.06
        ry = C * 0.47
        cy = C + m["os"] - ry
        a = 58
        import math
        ex = rx * math.cos(math.radians(a))
        ey = cy - ry * math.sin(math.radians(a))
        foot = W * 0.2
        paths = [band(ctx, cx, cy, rx, ry, side, B, -a, 180 + a)]
        # feet: short verticals from the band ends to the baseline, then outward bars
        lx = cx - ex
        rxp = cx + ex
        paths += [R(ctx, lx - 2, 0, lx + side * 0.95, ey + 6), R(ctx, rxp - side * 0.95, 0, rxp + 2, ey + 6),
                  R(ctx, sb, 0, lx + side * 0.95, B), R(ctx, rxp - side * 0.95, 0, W - sb, B)]
        return dict(width=W, paths=paths)

    A(font, N(0x03A9), 0x03A9, omega)


def build_lower(font):
    A, N = E.add_glyph, E.nice_name
    idot = "idotless" if "idotless" in E.GLYPH else "dotlessi"
    for cp, src in [(0x03B1, "a.ss02"), (0x03B5, "openE"), (0x03B9, idot), (0x03BA, "kgreenlandic"),
                    (0x03BC, "mu" if "mu" in E.GLYPH else bc(0x00B5)), (0x03BD, "v"), (0x03BF, "o"),
                    (0x03F2, "c"), (0x03F3, "j"), (0x03F5, bc(0x0454)), (0x03F6, bc(0x044D))]:
        A(font, N(cp), cp, E.alias(src))

    def lc(ctx):
        m = metrics(ctx)
        return m, m["s"], m["b"], m["sbl"], m["x"], m["nw"]

    def beta(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        X0 = ctx.bbox("germandbls")[0]
        paths = modified(ctx, "germandbls", lambda px, py: (px, m["desc"]) if (abs(py) < 1 and px < X0 + s + 1) else (px, py))
        return dict(width=ctx.adv("germandbls"), paths=paths)

    A(font, N(0x03B2), 0x03B2, beta)

    def stretch_down(src, frac):
        def b_(ctx):
            m, s, b, sb, x, nw = lc(ctx)
            lo = m["desc"] * frac
            return dict(width=ctx.adv(src), paths=modified(ctx, src, lambda px, py: (px, lo + (py - 0) * (x - lo) / x)))

        return b_

    A(font, N(0x03B3), 0x03B3, stretch_down("v", 0.95))  # γ
    A(font, N(0x03C7), 0x03C7, stretch_down("x", 0.95))  # χ
    A(font, N(0xAB53), 0xAB53, E.alias(N(0x03C7)))      # ꭓ

    def delta(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        ox0, oy0, ox1, oy1 = ctx.bbox("o")
        cx = (ox0 + ox1) / 2
        rr = (m["asc"] - x) / 2 + b * 0.3
        rx = (ox1 - ox0) * 0.3
        return dict(width=ctx.adv("o"), comps=[E.comp("o")], paths=[band(ctx, cx - rx * 0.15, x - b * 0.6 + rr, rx, rr, m["lc_side"], b, 270, 25)])

    A(font, N(0x03B4), 0x03B4, delta)

    def eta(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        X1 = ctx.bbox("n")[2]
        return dict(width=ctx.adv("n"), paths=modified(ctx, "n", lambda px, py: (px, m["desc"]) if (abs(py) < 1 and px > X1 - s - 1) else (px, py)))

    A(font, N(0x03B7), 0x03B7, eta)

    def theta(ctx):
        return E.inner_bar("zero")(ctx)

    A(font, N(0x03B8), 0x03B8, theta)
    A(font, N(0x03D1), 0x03D1, E.alias(N(0x03B8)))

    def lamda(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.95
        hw = s * 1.15
        top = m["asc"]
        xt = sb * 0.5 + W * 0.08
        xb = W - sb * 0.5 - hw
        mx = xt + (xb - xt) * (1 - x * 0.62 / top) * 0.98
        return dict(width=W, paths=[diag(ctx, xt, top, xb, 0, hw), diag(ctx, mx, x * 0.62 + 30, sb * 0.5, 0, hw)])

    A(font, N(0x03BB), 0x03BB, lamda)
    A(font, "lambdastroke", 0x019B, E.stem_bar(N(0x03BB), lambda c: c.asc * 0.72, reach=0.8))

    def pi(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 1.06
        return dict(width=W, paths=[R(ctx, sb * 0.4, x - b, W - sb * 0.4, x), R(ctx, sb + W * 0.08, 0, sb + W * 0.08 + s, x),
                                    R(ctx, W - sb - W * 0.08 - s, 0, W - sb - W * 0.08, x)])

    A(font, N(0x03C0), 0x03C0, pi)

    def rho(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        ox0 = ctx.bbox("o")[0]
        return dict(width=ctx.adv("o"), comps=[E.comp("o")], paths=[R(ctx, ox0, m["desc"], ox0 + m["lc_side"], x * 0.5)])

    A(font, N(0x03C1), 0x03C1, rho)

    def sigma(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        ox0, oy0, ox1, oy1 = ctx.bbox("o")
        cx = (ox0 + ox1) / 2
        ext = nw * 0.16
        return dict(width=ctx.adv("o") + ext, comps=[E.comp("o")], paths=[R(ctx, cx, x - b, ox1 + ext, x + m["os"] * 0)])

    A(font, N(0x03C3), 0x03C3, sigma)

    def tail_bottom(ctx, cx, w):
        """Bottom stroke turning right then down below the baseline (ς ζ ξ)."""
        m, s, b, sb, x, nw = lc(ctx)
        r = w * 0.5
        top = b + (0 - m["desc"] * 0.55) * 0
        ycen = (b - m["desc"] * 0.6) / 2 - (-m["desc"] * 0.6) + 0
        cy = (b + m["desc"] * 0.6) / 2
        ry = (b - m["desc"] * 0.6) / 2
        return [R(ctx, cx - 2, 0, cx + w * 0.5, b), band(ctx, cx + w * 0.5, cy, r * 0.8, ry, m["lc_side"] * 0.9, b, 90, -100)]

    def final_sigma(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = ctx.adv("c")
        ox0, oy0, ox1, oy1 = ctx.bbox("c")
        rx = (ox1 - ox0) / 2
        cx = ox0 + rx
        cy = x / 2
        ry = x / 2 + m["os"]
        return dict(width=W, paths=[band(ctx, cx, cy, rx, ry, m["lc_side"], b, 40, 270)] + tail_bottom(ctx, cx, W * 0.38))

    A(font, N(0x03C2), 0x03C2, final_sigma)

    def zeta(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.86
        top = m["asc"]
        rx = W * 0.4
        cx = sb + rx
        cy = top * 0.42
        ry = top * 0.42 + m["os"]
        hw = s * 1.1
        return dict(width=W, paths=[R(ctx, sb + W * 0.1, top - b, W - sb * 0.5, top),
                                    diag(ctx, W - sb * 0.5 - hw * 1.2, top - b * 0.5, cx - rx * 0.6, cy + ry * 0.55, hw),
                                    band(ctx, cx, cy, rx, ry, m["lc_side"], b, 118, 270)] + tail_bottom(ctx, cx, W * 0.42))

    A(font, N(0x03B6), 0x03B6, zeta)

    def xi(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.86
        top = m["asc"]
        mid = top * 0.52
        rx_u, rx_l = W * 0.32, W * 0.4
        cx_l = sb + rx_l
        cx_u = cx_l + W * 0.02
        os = m["os"]
        return dict(width=W, paths=[R(ctx, sb + W * 0.12, top - b, W - sb * 0.5, top),
                                    band(ctx, cx_u, (top - b + mid - b / 2) / 2, rx_u, (top - b - (mid - b / 2)) / 2, m["lc_side"], b, 100, 270),
                                    band(ctx, cx_l, (mid + b / 2 - os) / 2, rx_l, (mid + b / 2 + os) / 2, m["lc_side"], b, 90, 270),
                                    R(ctx, cx_l - 2, mid - b / 2, cx_l + W * 0.22, mid + b / 2)] + tail_bottom(ctx, cx_l, W * 0.42))

    A(font, N(0x03BE), 0x03BE, xi)

    def tau(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 0.86
        c = W * 0.47
        return dict(width=W, paths=[R(ctx, sb * 0.4, x - b, W - sb * 0.4, x), R(ctx, c - s / 2, 0, c + s / 2, x)])

    A(font, N(0x03C4), 0x03C4, tau)

    def upsilon(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw
        return dict(width=W, paths=[cup(ctx, sb * 0.9, W - sb * 0.9, x, -m["os"], m["lc_side"], b)])

    A(font, N(0x03C5), 0x03C5, upsilon)
    A(font, "upsilonlatin", 0x028A, upsilon)

    def phi(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        ox0, oy0, ox1, oy1 = ctx.bbox("o")
        rx = (ox1 - ox0) / 2 * 1.12
        W = 2 * rx + 2 * m["sbr"]
        cx = W / 2
        ry = (oy1 - oy0) / 2
        return dict(width=W, paths=ring(ctx, cx, x / 2, rx, ry, m["lc_side"], b) + [R(ctx, cx - s / 2, m["desc"], cx + s / 2, m["asc"] * 0.95)])

    A(font, N(0x03C6), 0x03C6, phi)
    A(font, N(0x03D5), 0x03D5, phi)

    def psi(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 1.08
        cx = W / 2
        return dict(width=W, paths=[cup(ctx, sb * 0.9, W - sb * 0.9, x, x * 0.02, m["lc_side"], b), R(ctx, cx - s / 2, m["desc"], cx + s / 2, m["asc"] * 0.95)])

    A(font, N(0x03C8), 0x03C8, psi)

    def omega(ctx):
        m, s, b, sb, x, nw = lc(ctx)
        W = nw * 1.38
        cx = W / 2
        x0, x1 = sb * 0.9, W - sb * 0.9
        mid_top = x * 0.62
        return dict(width=W, paths=[cup2(ctx, x0, cx + s / 2, x, mid_top, -m["os"], m["lc_side"], b),
                                    cup2(ctx, cx - s / 2, x1, mid_top, x, -m["os"], m["lc_side"], b)])

    A(font, N(0x03C9), 0x03C9, omega)

    def pi_sym(ctx):
        r = omega(ctx)
        m, s, b, sb, x, nw = lc(ctx)
        r["paths"].append(R(ctx, sb * 0.4, x - b, r["width"] - sb * 0.4, x))
        return r

    A(font, N(0x03D6), 0x03D6, pi_sym)
    A(font, N(0x03D7), 0x03D7, CY.tail_right("kgreenlandic", lc=True))
    A(font, N(0x03CF), 0x03CF, CY.tail_right("K"))


def cup2(ctx, x0, x1, ytopL, ytopR, ybot, tv, th):
    """Cup with independent stem heights."""
    rx = (x1 - x0) / 2
    cx = x0 + rx
    ry = min(rx, (min(ytopL, ytopR) - ybot) * 0.75)
    cy = ybot + ry
    pts = [(x0, ytopL, "line"), (x0, cy, "line")]
    pts += CY.ell_pts(cx, cy, rx, ry, 180, 360, first=False)
    pts += [(x1, ytopR, "line"), (x1 - tv, ytopR, "line"), (x1 - tv, cy, "line")]
    pts += CY.ell_pts(cx, cy, rx - tv, ry - th, 360, 180, first=False)
    pts += [(x0 + tv, ytopL, "line")]
    return E.ccw(ctx, pts)


def build_marks(font):
    A, N = E.add_glyph, E.nice_name

    def tonos(ctx):
        m = metrics(ctx)
        t = ctx.mark_t * 1.05
        h = 175
        y0 = ctx.xh + 55
        return dict(width=t + 150, paths=[diag(ctx, 75 + 45, y0 + h, 75, y0, t)], anchors={"_top": (75 + t / 2, ctx.xh)})

    A(font, "tonos", 0x0384, tonos)

    def dialytika_tonos(ctx):
        dx0, dy0, dx1, dy1 = ctx.bbox("dieresiscomb")
        ax, ay = E.anchor(ctx, "dieresiscomb", "_top")
        tx = ctx.bbox("tonos")
        return dict(width=ctx.adv("dieresiscomb"), comps=[E.comp("dieresiscomb"), E.comp("tonos", E.shift(ctx, ax - (tx[0] + tx[2]) / 2, 15))], anchors={"_top": (ax, ay)})

    A(font, "dieresistonos", 0x0385, dialytika_tonos)

    def dasia(ctx):
        src = "commaabovecomb"
        w = ctx.adv(src)
        ax, ay = E.anchor(ctx, src, "_top")
        return dict(width=w, paths=CY.transformed_paths(ctx, src, E.mirror_x(ctx, ax)), anchors={"_top": (ax, ay)})

    A(font, "dasiacomb", 0x0314, dasia, ("Mark", "Nonspacing"))
    A(font, "perispomenicomb", 0x0342, lambda c: dict(width=c.adv("tildecomb"), comps=[E.comp("tildecomb")], anchors={"_top": E.anchor(c, "tildecomb", "_top")}), ("Mark", "Nonspacing"))

    def ypogegrammeni(ctx):
        t = ctx.mark_t
        y1 = ctx.below_top
        return dict(width=t + 80, paths=[R(ctx, 40, y1 - 150, 40 + t, y1)], anchors={"_bottom": (40 + t / 2, 0)})

    A(font, "ypogegrammenicomb", 0x0345, ypogegrammeni, ("Mark", "Nonspacing"))
    A(font, "iotasubscript", 0x037A, lambda c: dict(width=c.adv("ypogegrammenicomb"), comps=[E.comp("ypogegrammenicomb")]))

    for cp, src in [(0x0387, "periodcentered"), (0x037E, "semicolon"), (0x0374, "primemod" if "primemod" in E.GLYPH else "quotesingle")]:
        A(font, N(cp), cp, E.alias(src))

    def lower_numeral(ctx):
        src = N(0x0374)
        x0, y0, x1, y1 = ctx.bbox(src)
        return dict(width=ctx.adv(src), paths=CY.transformed_paths(ctx, src, E.rotate180(ctx, ctx.adv(src) / 2, (y0 - 120 + y1) / 2 - 300)))

    A(font, N(0x0375), 0x0375, lower_numeral)

    # register the new combining marks for the composite pass
    E.COMBINING.update({0x0314: "dasiacomb", 0x0342: "perispomenicomb", 0x0345: "ypogegrammenicomb", 0x0313: "commaabovecomb"})
    E.BELOW.add(0x0345)


GREEK_UPPER = set(range(0x0391, 0x03AA))


def accented_upper(font):
    """Monotonic and polytonic capitals: marks sit to the LEFT of the letter."""
    import unicodedata

    A = E.add_glyph
    cmap = E.cmap_names(font)
    targets = [0x0386, 0x0388, 0x0389, 0x038A, 0x038C, 0x038E, 0x038F] + list(range(0x1F08, 0x1FFF))
    for cp in targets:
        if cp in cmap:
            continue
        try:
            ch = chr(cp)
            name = unicodedata.name(ch)
        except ValueError:
            continue
        if "CAPITAL" not in name:
            continue
        parts = E.decompose(cp, cmap)
        if not parts or parts[0] not in GREEK_UPPER:
            continue
        base = cmap[parts[0]]
        marks = parts[1:]
        above = [mk for mk in marks if mk not in E.BELOW and mk != 0x0345]
        below = [mk for mk in marks if mk == 0x0345]
        if any(mk not in E.COMBINING for mk in above):
            continue

        def b(ctx, base=base, above=above, below=below):
            comps, x = [], 25
            for mk in above:
                n = E.COMBINING[mk] if mk != 0x0301 else "tonos"
                mx0, my0, mx1, my1 = ctx.bbox(n)
                ax, ay = E.anchor(ctx, n, "_top")
                dy = ctx.cap - ay - (my0 - ay) * 0.55
                comps.append(E.comp(n, E.shift(ctx, x - mx0, dy)))
                x += (mx1 - mx0) + 12
            bx0 = ctx.bbox(base)[0]
            dx = x + 10 - bx0 * 0.4
            comps.append(E.comp(base, E.shift(ctx, dx, 0)))
            w = dx + ctx.adv(base)
            if below:  # prosgegrammeni: small iota after the letter
                comps.append(E.comp("idotless" if "idotless" in E.GLYPH else "dotlessi", E.shift(ctx, w - 30, 0)))
                w += ctx.adv("idotless" if "idotless" in E.GLYPH else "dotlessi") - 30
            return dict(width=w, comps=comps)

        A(font, E.nice_name(cp), cp, b)
        cmap[cp] = E.NEW[-1]


def build(font):
    for m in font.masters:
        metrics(E.CTX[m.id])
    build_marks(font)
    build_upper(font)
    build_lower(font)
    accented_upper(font)
