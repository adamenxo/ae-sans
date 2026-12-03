"""IPA, phonetic modifiers, tone letters, IPA diacritics and leftovers."""
import math

import extend as E
import cyrillic as CY
import latin_more as LM
from cyrillic import R, band, metrics, modified, transformed_paths


def bc(cp):
    return CY.by_cp(cp)


def turned(base, about="x"):
    def b(ctx):
        m = metrics(ctx)
        w = ctx.adv(base)
        cy = {"x": m["x"] / 2, "C": m["C"] / 2}[about]
        paths = transformed_paths(ctx, base, E.rotate180(ctx, w / 2, cy))
        if about == "x":
            # Rotation turns a descender into an ascender and vice versa, but the two
            # differ in length (and by optical size). Rescale those parts so they end
            # exactly on the ascender and descender lines.
            xh = ctx.xh
            asc, desc = ctx.bbox("l")[3], ctx.bbox("p")[1]
            up, down = (asc - xh) / -desc, -desc / (asc - xh)
            for p in paths:
                for n in p.nodes:
                    x, y = n.position.x, n.position.y
                    y2 = xh + (y - xh) * up if y > xh + 0.5 else y * down if y < -0.5 else y
                    n.position = type(n.position)(x + (y2 - y) * ctx.t, y2)
        return dict(width=w, paths=paths)

    return b


def small_cap(base, extra_x=0.0):
    """Capital scaled to x-height with weight compensation."""

    def b(ctx):
        m = metrics(ctx)
        s = (m["x"] + m["os"]) / (m["C"] + m["os"])
        r = E.scaled(base, s, lambda c: 0, 1.0)(ctx)
        if r:
            r["width"] += 30 + extra_x
            for p in r["paths"]:
                for n in p.nodes:
                    n.position = type(n.position)(n.position.x + 15, n.position.y)
        return r

    return b


def with_bar(base, yf, half):
    return E.centred_bar(base, lambda c: c.xh * yf, lambda c, a, b_: (b_ - a) * half)


def spacing_combo(marks, gap=20):
    """Spacing glyph made of marks set side by side (Greek ῍ ῎ ..., ᷄ ...)."""

    def b(ctx):
        comps, x = [], 30
        for mk in marks:
            x0, y0, x1, y1 = ctx.bbox(mk)
            comps.append(E.comp(mk, E.shift(ctx, x - x0, 0)))
            x += (x1 - x0) + gap
        return dict(width=x + 10, comps=comps)

    return b


def mark_rects(rects, below=True, width=260):
    """Small combining mark from rectangles given relative to the mark's
    attachment line (below: y measured down from below_top)."""

    def b(ctx):
        t = ctx.mark_t
        top = ctx.below_top if below else ctx.xh + 60
        paths = []
        for x0, y0, x1, y1 in rects(t):
            if below:
                paths.append(R(ctx, x0, top - y1, x1, top - y0))
            else:
                paths.append(R(ctx, x0, top + y0, x1, top + y1))
        anchors = {"_bottom": (width / 2, 0)} if below else {"_top": (width / 2, ctx.xh)}
        return dict(width=width, paths=paths, anchors=anchors)

    return b


def build(font):
    for m in font.masters:
        metrics(E.CTX[m.id])
    A, N = E.add_glyph, E.nice_name
    idot = "idotless" if "idotless" in E.GLYPH else "dotlessi"
    jdot = "jdotless" if "jdotless" in E.GLYPH else "dotlessj"

    # aliases
    for cp, src in [(0x0189, "Dcroat"), (0x0261, "g"), (0x0278, bc(0x03C6)), (0x04D4, "AE"), (0x04D5, "ae"),
                    (0x0182, bc(0x0411)), (0xA7B6, None), (0x025C, bc(0x0437))]:
        if src and src in E.GLYPH:
            A(font, N(cp), cp, E.alias(src))

    # turned / mirrored
    A(font, N(0x0252), 0x0252, turned("a.ss02"))
    A(font, N(0x0279), 0x0279, turned("r"))
    A(font, N(0x028D), 0x028D, turned("w"))
    A(font, N(0x028E), 0x028E, turned("y"))
    A(font, N(0x0258), 0x0258, CY.mirrored("e"))

    # small capitals
    for cp, base in [(0x0262, "G"), (0x0280, "R"), (0x0299, "B"), (0x029C, "H"), (0x029F, "L"), (0x028F, "Y"),
                     (0x0274, "N"), (0x0276, "OE")]:
        if base in E.GLYPH:
            A(font, N(cp), cp, small_cap(base))

    def flipped(base):
        def b(ctx):
            m = metrics(ctx)
            return dict(width=ctx.adv(base), paths=transformed_paths(ctx, base, CY.flip_y(ctx, m["x"] / 2)))

        return b

    A(font, N(0x0281), 0x0281, flipped(N(0x0280)))

    # bars and strokes
    A(font, N(0x025F), 0x025F, E.stem_bar(jdot, lambda c: c.xh * 0.45, reach=0.8))
    A(font, N(0x02A1), 0x02A1, E.centred_bar("glottalstop", lambda c: c.cap * 0.3, lambda c, a, b_: (b_ - a) * 0.3))
    A(font, N(0x02A2), 0x02A2, E.centred_bar("glottalstopreversed", lambda c: c.cap * 0.3, lambda c, a, b_: (b_ - a) * 0.3))

    def b_topbar(ctx):
        m = metrics(ctx)
        X0 = ctx.bbox("b")[0]
        return dict(width=ctx.adv("b"), comps=[E.comp("b")], paths=[R(ctx, X0, m["asc"] - m["b"], X0 + m["nw"] * 0.42, m["asc"])])

    A(font, N(0x0183), 0x0183, b_topbar)

    # hooks and tails
    A(font, N(0x0271), 0x0271, CY.right_stem_hook("m", lc=True))
    A(font, N(0x0267), 0x0267, CY.right_stem_hook("h", lc=True))
    def z_hook(ctx):
        m = metrics(ctx)
        X1 = ctx.bbox("z")[2]
        sw = m["s"] * 0.8
        r = 75 + sw * 0.65
        cy = m["desc"] + 10 + r + sw / 2
        x0 = X1 - sw - 4
        return dict(width=ctx.adv("z") + r * 1.2, comps=[E.comp("z")],
                    paths=[R(ctx, x0, cy - 3, x0 + sw, m["b"]), E.arc_stroke(ctx, x0 + sw / 2 + r, cy, r, sw, 180, 325)])

    A(font, N(0x0290), 0x0290, z_hook)
    def s_hook(ctx):
        m = metrics(ctx)
        X0 = ctx.bbox("s")[0]
        sw = m["s"] * 0.9
        r = 60 + sw * 0.4
        cy = m["desc"] + 10 + r + sw / 2
        return dict(width=ctx.adv("s"), comps=[E.comp("s")],
                    paths=[R(ctx, X0 + 4, cy - 3, X0 + 4 + sw, m["x"] * 0.2), E.arc_stroke(ctx, X0 + 4 + sw / 2 + r, cy, r, sw, 180, 325)])

    A(font, N(0x0282), 0x0282, s_hook)
    A(font, N(0x027B), 0x027B, LM.bottom_hook_right(N(0x0279), "right", True))
    A(font, N(0x029B), 0x029B, LM.arm_end_hook(N(0x0262), True))
    A(font, N(0x0284), 0x0284, E.stem_hook(N(0x025F), "top-right", "right"))

    def long_leg(base, down):
        def b(ctx):
            m = metrics(ctx)
            on = [q for q in ctx.pts_on(base) if abs(q[1] - (m["x"] if not down else 0)) < 2]
            X1 = ctx.bbox(base)[2]
            s = m["s"]
            y0, y1 = (m["desc"], 2) if down else (m["x"] - 2, m["asc"])
            return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, X1 - s, y0, X1, y1)])

        return b

    A(font, N(0x0270), 0x0270, long_leg(N(0x026F), True))
    A(font, N(0x027A), 0x027A, long_leg(N(0x0279), False))

    def fishhook(ctx):
        m = metrics(ctx)
        s = m["s"]
        r = max(70, s * 1.05)
        x0 = m["sbl"]
        cy = m["x"] - r - s / 2
        W = x0 + s / 2 + r * 1.82 + s / 2 + 30
        return dict(width=W, paths=[R(ctx, x0, 0, x0 + s, cy + 3), E.arc_stroke(ctx, x0 + s / 2 + r, cy, r, s, 180, 35)])

    A(font, N(0x027E), 0x027E, fishhook)

    def curl(base, at):
        """Small closed loop at a stroke end (ɕ ʑ)."""

        def b(ctx):
            m = metrics(ctx)
            X0, Y0, X1, Y1 = ctx.bbox(base)
            r = m["s"] * 0.75 + 22
            cx = X0 + r if at == "left" else X1 - r * 0.2
            return dict(width=ctx.adv(base) + (r if at == "right" else 0), comps=[E.comp(base)], paths=CY.ring(ctx, cx, r * 0.9, r, r, m["s"] * 0.55, m["s"] * 0.5))

        return b

    A(font, N(0x0255), 0x0255, curl("c", "left"))
    A(font, N(0x0291), 0x0291, curl("z", "right"))

    def rhotic_hook(base):
        def b(ctx):
            m = metrics(ctx)
            X1 = ctx.bbox(base)[2]
            r = 55 + m["s"] * 0.3
            return dict(width=ctx.adv(base) + r * 1.3, comps=[E.comp(base)], paths=[E.arc_stroke(ctx, X1 + r * 0.1, m["x"] * 0.62 + r, r, m["s"] * 0.7, -110, 90)])

        return b

    A(font, N(0x025A), 0x025A, rhotic_hook(bc(0x0259)))
    A(font, N(0x025D), 0x025D, rhotic_hook(bc(0x025C)))
    A(font, N(0x02DE), 0x02DE, lambda c: dict(width=150, paths=[E.arc_stroke(c, 20, c.xh * 0.62 + 60, 60, c.stem_lc * 0.7, -110, 90)]))

    def closed_rev_eps(ctx):
        m = metrics(ctx)
        z = bc(0x0437)
        X0 = ctx.bbox(z)[0]
        return dict(width=ctx.adv(z), comps=[E.comp(z)], paths=[R(ctx, X0 + 10, m["x"] * 0.2, X0 + 10 + m["lc_side"], m["x"] * 0.8)])

    A(font, N(0x025E), 0x025E, closed_rev_eps)

    def rams_horn(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("v")
        r = (X1 - X0) * 0.16
        cx = (X0 + X1) / 2
        return dict(width=ctx.adv("v"), comps=[E.comp("v", E.shift(ctx, 0, r * 1.6))], paths=CY.ring(ctx, cx, r * 0.9, r * 1.1, r, m["s"] * 0.7, m["s"] * 0.6))

    A(font, N(0x0264), 0x0264, rams_horn)

    def lezh(ctx):
        lw = ctx.adv("l")
        return dict(width=lw + ctx.adv("ezh") - 40, comps=[E.comp("l"), E.comp("ezh", E.shift(ctx, lw - 40, 0))])

    A(font, N(0x026E), 0x026E, lezh)

    # modifier letters
    sup_base = lambda c: c.bbox("onesuperior")[1] + 10
    for cp, src in [(0x02B0, "h"), (0x02B2, "j"), (0x02E1, "l"), (0x02E0, bc(0x03B3)), (0x1D4B, "openE"), (0x1DBF, bc(0x03B8))]:
        if src in E.GLYPH:
            yb = sup_base if src not in (bc(0x03B3), "j") else (lambda c: c.bbox("onesuperior")[1] + 10 + (-c.desc) * 0.62 * 0.62)
            A(font, N(cp), cp, E.scaled(src, 0.62, yb, E.SUP_STEM_RATIO * 0.95, 20))

    A(font, N(0x02CC), 0x02CC, lambda c: dict(width=c.mark_t + 120, paths=[R(c, 60, -170, 60 + c.mark_t, 20)]))

    def tri_colon(half):
        def b(ctx):
            m = metrics(ctx)
            w = m["s"] * 1.6
            h = m["x"] * 0.26
            top = [(60, m["x"]), (60 + w, m["x"]), (60 + w / 2, m["x"] - h)]
            bot = [(60 + w / 2, h), (60 + w, 0), (60, 0)]
            paths = [E.poly(ctx, top)] + ([] if half else [E.poly(ctx, [(60, 0), (60 + w, 0), (60 + w / 2, h)])])
            return dict(width=w + 120, paths=paths)

        return b

    A(font, N(0x02D0), 0x02D0, tri_colon(False))
    A(font, N(0x02D1), 0x02D1, tri_colon(True))

    def tone(level):
        def b(ctx):
            m = metrics(ctx)
            t = m["s"] * 0.8
            W = 300
            H = m["C"]
            y = H * (4 - level) / 4
            return dict(width=W, paths=[R(ctx, W - 60 - t, 0, W - 60, H), R(ctx, 50, y - t / 2 if 0 < level < 4 else (H - t if level == 0 else 0),
                                                                              W - 60, y + t / 2 if 0 < level < 4 else (H if level == 0 else t))])

        return b

    for i, cp in enumerate(range(0x02E5, 0x02EA)):
        A(font, N(cp), cp, tone(i))

    A(font, N(0x02F3), 0x02F3, lambda c: dict(width=260, paths=CY.ring(c, 130, -110, 50, 50, c.mark_t * 0.8, c.mark_t * 0.7)))

    def arrowhead(up):
        def b(ctx):
            m = metrics(ctx)
            t = ctx.mark_t
            base = ctx.bbox("onesuperior")[1]
            top = m["C"]
            cx = 130
            if up:
                paths = [R(ctx, cx - t / 2, base, cx + t / 2, top - 90), E.poly(ctx, [(cx - 75, top - 110), (cx + 75, top - 110), (cx, top)])]
            else:
                paths = [R(ctx, cx - t / 2, base + 90, cx + t / 2, top), E.poly(ctx, [(cx - 75, base + 110), (cx, base), (cx + 75, base + 110)])]
            return dict(width=260, paths=paths)

        return b

    A(font, N(0xA71B), 0xA71B, arrowhead(True))
    A(font, N(0xA71C), 0xA71C, arrowhead(False))

    # IPA combining diacritics (below unless noted)
    rects_below = {
        0x0318: lambda t: [(60, 0, 200, t), (60, 0, 60 + t, 130)],          # left tack
        0x0319: lambda t: [(60, 0, 200, t), (200 - t, 0, 200, 130)],        # right tack
        0x031D: lambda t: [(60, 120 - t, 200, 120), (130 - t / 2, 0, 130 + t / 2, 120)],   # up tack
        0x031E: lambda t: [(60, 0, 200, t), (130 - t / 2, 0, 130 + t / 2, 120)],           # down tack
        0x031F: lambda t: [(70, 55 - t / 2, 190, 55 + t / 2), (130 - t / 2, 0, 130 + t / 2, 120)],  # plus
        0x0320: lambda t: [(60, 30, 200, 30 + t)],                          # minus
        0x032A: lambda t: [(60, 100 - t, 200, 100), (60, 0, 60 + t, 100), (200 - t, 0, 200, 100)],  # bridge
        0x033A: lambda t: [(60, 0, 200, t), (60, 0, 60 + t, 100), (200 - t, 0, 200, 100)],          # inverted bridge
        0x033B: lambda t: [(60, 0, 200, t), (60, 100 - t, 200, 100), (60, 0, 60 + t, 100), (200 - t, 0, 200, 100)],
        0x0348: lambda t: [(90, 0, 90 + t, 140), (170 - t, 0, 170, 140)],   # double vertical line
    }
    for cp, fn in rects_below.items():
        A(font, N(cp), cp, mark_rects(fn, below=True))
    A(font, N(0x0305), 0x0305, mark_rects(lambda t: [(0, 0, 260, t)], below=False))  # overline

    def half_ring(right):
        def b(ctx):
            t = ctx.mark_t * 0.85
            y = ctx.below_top - 70
            a0, a1 = (-90, 90) if right else (90, 270)
            return dict(width=260, paths=[E.arc_stroke(ctx, 130, y, 55, t, a0, a1)], anchors={"_bottom": (130, 0)})

        return b

    A(font, N(0x0339), 0x0339, half_ring(True))
    A(font, N(0x031C), 0x031C, half_ring(False))

    def caron_below(ctx):
        src = "caroncomb"
        x0, y0, x1, y1 = ctx.bbox(src)
        ax, ay = E.anchor(ctx, src, "_top")
        return dict(width=ctx.adv(src), comps=[E.comp(src, E.shift(ctx, 0, ctx.below_top - y1))], anchors={"_bottom": (ax, 0)})

    A(font, N(0x032C), 0x032C, caron_below)

    def seagull(ctx):
        t = ctx.mark_t * 0.8
        y = ctx.below_top - 20
        return dict(width=300, paths=[E.arc_stroke(ctx, 100, y, 50, t, 180, 360), E.arc_stroke(ctx, 200, y, 50, t, 180, 360)], anchors={"_bottom": (150, 0)})

    A(font, N(0x033C), 0x033C, seagull)

    def x_above(ctx):
        t = ctx.mark_t
        y0 = ctx.xh + 60
        return dict(width=240, paths=[E.poly(ctx, [(50, y0 + 130), (50 + t, y0 + 130), (190, y0), (190 - t, y0)]),
                                      E.poly(ctx, [(190 - t, y0 + 130), (190, y0 + 130), (50 + t, y0), (50, y0)])],
                    anchors={"_top": (120, ctx.xh)})

    A(font, N(0x033D), 0x033D, x_above)

    def left_angle_above(ctx):
        t = ctx.mark_t
        y0 = ctx.xh + 60
        return dict(width=200, paths=[R(ctx, 50, y0, 50 + t, y0 + 140), R(ctx, 50, y0, 170, y0 + t)], anchors={"_top": (110, ctx.xh)})

    A(font, N(0x031A), 0x031A, left_angle_above)

    def tilde_overlay(ctx):
        x0, y0, x1, y1 = ctx.bbox("tildecomb")
        ax, ay = E.anchor(ctx, "tildecomb", "_top")
        return dict(width=ctx.adv("tildecomb"), comps=[E.comp("tildecomb", E.shift(ctx, 0, ctx.xh / 2 - (y0 + y1) / 2))], anchors={"_center": (ax, ctx.xh / 2)})

    A(font, N(0x0334), 0x0334, tilde_overlay)

    def tie(above, double_macron=False):
        def b(ctx):
            t = ctx.mark_t * 0.8
            w = 560
            if double_macron:
                y1 = ctx.below_top - 10
                return dict(width=0, paths=[R(ctx, -w / 2 + 40, y1 - t, w / 2 + 40, y1)], anchors={"_bottom": (40, 0)})
            if above:
                return dict(width=0, paths=[band(ctx, 40, ctx.xh + 80, w / 2, 90, t, t, 10, 170)], anchors={"_top": (40, ctx.xh)})
            return dict(width=0, paths=[band(ctx, 40, ctx.below_top - 20, w / 2, 90, t, t, 190, 350)], anchors={"_bottom": (40, 0)})

        return b

    A(font, N(0x0361), 0x0361, tie(True))
    A(font, N(0x035C), 0x035C, tie(False))
    A(font, N(0x035F), 0x035F, tie(False, double_macron=True))
    A(font, N(0x203F), 0x203F, lambda c: dict(width=560, paths=[band(c, 280, -20, 240, 90, c.mark_t * 0.8, c.mark_t * 0.8, 190, 350)]))

    # combined tone marks (Vietnamese/African tone combinations)
    for cp, seq in [(0x1DC4, ["macroncomb", "acutecomb"]), (0x1DC5, ["gravecomb", "macroncomb"]), (0x1DC6, ["macroncomb", "gravecomb"]),
                    (0x1DC7, ["acutecomb", "macroncomb"]), (0x1DC8, ["gravecomb", "acutecomb", "gravecomb"]),
                    (0x1DC9, ["acutecomb", "gravecomb", "acutecomb"])]:
        def b(ctx, seq=seq):
            r = spacing_combo(seq, gap=-10)(ctx)
            w = r["width"]
            for c in r["comps"]:
                c.transform = list(E.compose(E.shift(ctx, -w / 2 + 100, 0), tuple(c.transform)))
            return dict(width=0, comps=r["comps"], anchors={"_top": (100, ctx.xh)})

        A(font, N(cp), cp, b, ("Mark", "Nonspacing"))

    # Greek spacing accent combinations
    for cp, seq in [(0x1FBD, ["commaabovecomb"]), (0x1FBF, ["commaabovecomb"]), (0x1FC0, ["perispomenicomb"]),
                    (0x1FCD, ["commaabovecomb", "gravecomb"]), (0x1FCE, ["commaabovecomb", "acutecomb"]),
                    (0x1FCF, ["commaabovecomb", "perispomenicomb"]), (0x1FDD, ["dasiacomb", "gravecomb"]),
                    (0x1FDE, ["dasiacomb", "acutecomb"]), (0x1FDF, ["dasiacomb", "perispomenicomb"]), (0x1FFE, ["dasiacomb"])]:
        A(font, N(cp), cp, spacing_combo(seq))

    # letters with middle tilde
    for cp, base in [(0x1D6C, "b"), (0x1D6D, "d"), (0x1D6E, "f"), (0x1D6F, "m"), (0x1D70, "n"), (0x1D71, "p"), (0x1D72, "r"),
                     (0x1D73, N(0x027E)), (0x1D74, "s"), (0x1D75, "t"), (0x1D76, "z")]:
        def b(ctx, base=base):
            X0, Y0, X1, Y1 = ctx.bbox(base)
            tx0, ty0, tx1, ty1 = ctx.bbox("tildecomb")
            cx = (X0 + X1) / 2
            return dict(width=ctx.adv(base), comps=[E.comp(base), E.comp("tildecomb", E.shift(ctx, cx - (tx0 + tx1) / 2, ctx.xh / 2 - (ty0 + ty1) / 2))])

        A(font, N(cp), cp, b)

    # capital Latin omega and new sheqel
    def omega_cap(ctx):
        m = metrics(ctx)
        W = m["Hw"] * 1.3
        sb = m["sbs"] * 0.8
        cx = W / 2
        S, B, C = m["S"], m["B"], m["C"]
        import greek
        return dict(width=W, paths=[greek.cup2(ctx, sb, cx + S / 2, C, C * 0.62, -m["os"], m["uc_side"], B),
                                    greek.cup2(ctx, cx - S / 2, W - sb, C * 0.62, C, -m["os"], m["uc_side"], B)])

    A(font, N(0xA7B6), 0xA7B6, omega_cap)

    def sheqel(ctx):
        m = metrics(ctx)
        S, B = m["s"], m["b"]
        H = m["x"]
        W = m["nw"] * 1.45
        x0, x1 = m["sbl"], W - m["sbl"]
        g = (x1 - x0) * 0.27
        return dict(width=W, paths=[R(ctx, x0, 0, x0 + S, H), R(ctx, x0, H - B, x1 - g, H), R(ctx, x1 - g - S, H * 0.3, x1 - g, H),
                                    R(ctx, x1 - S, 0, x1, H), R(ctx, x0 + g, 0, x1, B), R(ctx, x0 + g, 0, x0 + g + S, H * 0.7)])

    A(font, N(0x20AA), 0x20AA, sheqel)

    # circled letters
    def circled(base):
        def b(ctx):
            m = metrics(ctx)
            r = m["C"] * 0.56
            cx, cy = 60 + r, m["C"] * 0.42
            sc = E.scaled(base, 0.6, lambda c: 0, 1.0)(ctx)
            if not sc:
                return None
            X0, Y0, X1, Y1 = ctx.bbox(base)
            dx = cx - (X0 + X1) / 2 * 0.6
            dy = cy - (Y0 + Y1) / 2 * 0.6
            for p in sc["paths"]:
                for n in p.nodes:
                    n.position = type(n.position)(n.position.x + dx + dy * ctx.t, n.position.y + dy)
            return dict(width=2 * r + 120, paths=CY.ring(ctx, cx, cy, r, r, m["s"] * 0.75, m["s"] * 0.7) + sc["paths"])

        return b

    for cp, base in [(0x24B6, "A"), (0x24B9, "D"), (0x24D0, "a"), (0x24D3, "d")]:
        A(font, N(cp), cp, circled(base))

    # case counterparts
    def turned_cap(base):
        def b(ctx):
            m = metrics(ctx)
            w = ctx.adv(base)
            return dict(width=w, paths=transformed_paths(ctx, base, E.rotate180(ctx, w / 2, m["C"] / 2)))

        return b

    A(font, N(0x2C70), 0x2C70, turned_cap(N(0x2C6D)))
    for cp, src in [(0xA7AB, bc(0x0417)), (0xA7AC, "G"), (0x037B, bc(0x0254)), (0xA7B3, "X")]:
        A(font, N(cp), cp, E.alias(src))
    A(font, N(0x2C6E), 0x2C6E, CY.right_stem_hook("M"))

    def yr(ctx):
        m = metrics(ctx)
        X0 = ctx.bbox("R")[0]
        return dict(width=ctx.adv("R"), comps=[E.comp("R")], paths=[R(ctx, X0, m["desc"] * 0.8, X0 + m["S"], 2)])

    A(font, N(0x01A6), 0x01A6, yr)

    def big_s_hook(ctx):
        m = metrics(ctx)
        X0 = ctx.bbox("S")[0]
        sw = m["S"] * 0.9
        r = 70 + sw * 0.4
        cy = m["desc"] + 10 + r + sw / 2
        return dict(width=ctx.adv("S"), comps=[E.comp("S")],
                    paths=[R(ctx, X0 + 4, cy - 3, X0 + 4 + sw, m["C"] * 0.2), E.arc_stroke(ctx, X0 + 4 + sw / 2 + r, cy, r, sw, 180, 325)])

    A(font, N(0xA7C5), 0xA7C5, big_s_hook)

    def belt_cap(ctx):
        m = metrics(ctx)
        X0 = ctx.bbox("L")[0]
        S = m["S"]
        cy = m["C"] * 0.5
        r = S * 0.95 + 24
        lsb = max(0, r * 2 + S / 2 - X0 + 10)
        cx = X0 + lsb - r + S * 0.2
        return dict(width=ctx.adv("L") + lsb, comps=[E.comp("L", E.shift(ctx, lsb, 0))],
                    paths=CY.ring(ctx, cx, cy + r * 0.4, r, r, S * 0.7, S * 0.6) + [R(ctx, cx, cy - S * 0.35, X0 + lsb + S + r * 0.8, cy + S * 0.35)])

    A(font, N(0xA7AD), 0xA7AD, belt_cap)
