"""Remaining Latin letters for African orthographies and IPA."""
import extend as E
import cyrillic as CY
from cyrillic import R, band, metrics, modified, transformed_paths
from glyphsLib.types import Point


def bc(cp):
    return CY.by_cp(cp)


def upper(name):
    return name[0].isupper()


def top_left_hook(base):
    """Hook leaving the top-left corner and curling left/down (Ɓ Ɗ Ƥ Ƭ)."""

    def b(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox(base)
        S, B = m["S"], m["B"]
        H = m["C"]
        r = m["Hw"] * 0.15
        dx = r + S * 0.35
        cx = X0 + dx
        p = band(ctx, cx, H - r - B / 2, r + S / 2, r + B / 2, S, B, 78, 215)
        return dict(width=ctx.adv(base) + dx, comps=[E.comp(base, E.shift(ctx, dx, 0))], paths=[p])

    return b


def arm_end_hook(base, lc=False):
    """Hook on the top-right arm end curling right (Ƙ Ƴ ƴ Ⱳ ⱳ Ƈ ƈ Ɠ)."""

    def b(ctx):
        m = metrics(ctx)
        on = ctx.pts_on(base)
        top = max(y for x, y in on)
        xs = sorted(x for x, y in on if abs(y - top) < 2)
        if len(xs) >= 2 and xs[-1] - xs[-2] < (m["S"] * 2.2):
            xa0, xa1 = xs[-2], xs[-1]
        else:
            xa1 = max(x for x, y in on if y > top - 60)
            xa0 = xa1 - (m["s"] if lc else m["S"])
        w = xa1 - xa0
        t = w * 0.95
        r = max(55, w * 0.9)
        cx = (xa0 + xa1) / 2 + r
        cy = top - r * 0.25
        p = E.arc_stroke(ctx, cx, cy, r, t, 180, -25)
        reach = cx + r + t / 2
        return dict(width=max(ctx.adv(base), reach + 25), comps=[E.comp(base)], paths=[p])

    return b


def bottom_hook_right(base, which="left", lc=True):
    """Stem continues below the baseline and curls right (ʈ ɖ ɽ Ɽ ɭ ɳ)."""

    def b(ctx):
        m = metrics(ctx)
        on = [q for q in ctx.pts_on(base) if abs(q[1]) < 1]
        xs = sorted(x for x, y in on)
        S = m["s"] if lc else m["S"]
        if len(xs) < 2:
            return None
        if which == "left":
            sx0 = xs[0]
            sx1 = next(x for x in xs if x - sx0 > S * 0.5)
        else:
            sx1 = xs[-1]
            sx0 = max(x for x in xs if sx1 - x > S * 0.5)
        t = sx1 - sx0
        r = max(65, t * 1.0)
        cy = m["desc"] + 10 + r + t / 2
        paths = modified(ctx, base, lambda x, y: (x, cy - 3) if (abs(y) < 1 and sx0 - 1 <= x <= sx1 + 1) else (x, y))
        scx = (sx0 + sx1) / 2
        paths.append(E.arc_stroke(ctx, scx + r, cy, r, t, 180, 325))
        reach = scx + r + r * 0.82 + t / 2
        return dict(width=max(ctx.adv(base), reach + 25), paths=paths)

    return b


def build(font):
    for m in font.masters:
        metrics(E.CTX[m.id])
    A, N = E.add_glyph, E.nice_name

    for cp, base in [(0x0181, "B"), (0x018A, "D"), (0x01A4, "P"), (0x01AC, "T")]:
        A(font, N(cp), cp, top_left_hook(base))
    for cp, base, lc in [(0x0198, "K", False), (0x01B3, "Y", False), (0x01B4, "y", True), (0x2C72, "W", False), (0x2C73, "w", True),
                         (0x0187, "C", False), (0x0188, "c", True), (0x0193, "G", False)]:
        A(font, N(cp), cp, arm_end_hook(base, lc))
    A(font, N(0x0260), 0x0260, E.stem_hook("g", "top-right", "right"))
    A(font, N(0xA7AA), 0xA7AA, E.stem_hook("H", "top-left", "right"))
    for cp, base, which, lc in [(0x0256, "d", "right", True), (0x027D, "r", "left", True), (0x2C64, "R", "left", False),
                                (0x026D, "l", "left", True), (0x0273, "n", "right", True), (0x01AE, "T", "mid", False)]:
        if which == "mid":
            continue
        A(font, N(cp), cp, bottom_hook_right(base, which, lc))

    def t_retroflex(cap):
        def b(ctx):
            m = metrics(ctx)
            if cap:
                X0, Y0, X1, Y1 = ctx.bbox("T")
                on = [q for q in ctx.pts_on("T") if abs(q[1]) < 1]
                sx0, sx1 = min(x for x, y in on), max(x for x, y in on)
                t = sx1 - sx0
                r = max(65, t)
                cy = m["desc"] + 10 + r + t / 2
                paths = modified(ctx, "T", lambda x, y: (x, cy - 3) if abs(y) < 1 else (x, y))
                paths.append(E.arc_stroke(ctx, (sx0 + sx1) / 2 + r, cy, r, t, 180, 325))
                return dict(width=max(ctx.adv("T"), (sx0 + sx1) / 2 + 1.82 * r + t / 2 + 25), paths=paths)
            drop = -m["desc"] * 0.72
            return dict(width=ctx.adv("t"), paths=modified(ctx, "t", lambda x, y: (x, y - drop) if y < m["x"] * 0.35 else (x, y)))

        return b

    A(font, N(0x0288), 0x0288, t_retroflex(False))
    A(font, N(0x01AE), 0x01AE, t_retroflex(True))

    def esh(ctx):
        m = metrics(ctx)
        s = m["s"]
        r = max(70, s * 1.05)
        W = m["nw"] * 0.62
        cx = W * 0.5
        top = m["asc"]
        bot = m["desc"]
        cyt = top - r - s / 2
        cyb = bot + r + s / 2
        return dict(width=W, paths=[R(ctx, cx - s / 2, cyb - 3, cx + s / 2, cyt + 3), E.arc_stroke(ctx, cx + r, cyt, r, s, 180, 35),
                                    E.arc_stroke(ctx, cx - r, cyb, r, s, 0, -145)])

    A(font, "esh", 0x0283, esh)
    A(font, "Esh", 0x01A9, E.alias(bc(0x03A3)))

    def cap_upsilon(ctx):
        om = bc(0x03A9)
        m = metrics(ctx)
        w = ctx.adv(om)
        return dict(width=w, paths=transformed_paths(ctx, om, E.rotate180(ctx, w / 2, m["C"] / 2)))

    A(font, N(0x01B1), 0x01B1, cap_upsilon)
    A(font, N(0x0263), 0x0263, E.alias(bc(0x03B3)))

    def gamma_cap(ctx):
        m = metrics(ctx)
        lo = m["desc"] * 0.8
        C = m["C"]
        return dict(width=ctx.adv("V"), paths=modified(ctx, "V", lambda x, y: (x, lo + y * (C - lo) / C)))

    A(font, N(0x0194), 0x0194, gamma_cap)
    A(font, N(0x0269), 0x0269, E.alias(bc(0x03B9)))
    A(font, N(0x0196), 0x0196, E.alias("I"))
    A(font, N(0xA7B5), 0xA7B5, E.alias(bc(0x03B2)))
    A(font, N(0xA7B4), 0xA7B4, E.alias("B"))
    A(font, N(0xA7B7), 0xA7B7, E.alias(bc(0x03C9)))

    def alpha_cap(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("O")
        S = m["S"]
        return dict(width=ctx.adv("O"), comps=[E.comp("O")], paths=[R(ctx, X1 - S, 0, X1, m["C"] * 0.55)])

    A(font, N(0x2C6D), 0x2C6D, alpha_cap)

    def turned_h_cap(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("U")
        return dict(width=ctx.adv("U"), comps=[E.comp("U")], paths=[R(ctx, X1 - m["S"], m["desc"] * 0.85, X1, m["C"] * 0.4)])

    A(font, N(0xA78D), 0xA78D, turned_h_cap)
    A(font, N(0x029D), 0x029D, E.stem_bar("j", lambda c: c.desc * 0.45, reach=0.7))
    A(font, N(0xA7B2), 0xA7B2, E.stem_bar("J", lambda c: c.cap * 0.32, reach=0.7))

    def tilde_mid(base, cap):
        def b(ctx):
            X0, Y0, X1, Y1 = ctx.bbox(base)
            tx0, ty0, tx1, ty1 = ctx.bbox("tildecomb")
            stem = ctx.stem_uc if cap else ctx.stem_lc
            cx = X0 + stem / 2
            cy = (ctx.cap if cap else ctx.asc) * 0.5
            dx = cx - (tx0 + tx1) / 2
            lsb = max(0, -(tx0 + dx) + 15)
            return dict(width=max(ctx.adv(base), tx1 + dx + 20) + lsb, comps=[E.comp(base, E.shift(ctx, lsb, 0)),
                        E.comp("tildecomb", E.shift(ctx, dx + lsb, cy - (ty0 + ty1) / 2))])

        return b

    A(font, N(0x026B), 0x026B, tilde_mid("l", False))
    A(font, N(0x2C62), 0x2C62, tilde_mid("L", True))

    def belt(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox("l")
        s = m["s"]
        cy = m["asc"] * 0.5
        r = s * 1.05 + 18
        lsb = max(0, r * 2 + s / 2 - X0 + 10)
        cx = X0 + lsb - r + s * 0.2
        return dict(width=ctx.adv("l") + lsb + r * 0.8, comps=[E.comp("l", E.shift(ctx, lsb, 0))],
                    paths=CY.ring(ctx, cx, cy + r * 0.4, r, r, s * 0.7, s * 0.6) + [R(ctx, cx, cy - s * 0.35, X0 + lsb + s + r * 0.8, cy + s * 0.35)])

    A(font, N(0x026C), 0x026C, belt)

    def bilabial(ctx):
        ox0, oy0, ox1, oy1 = ctx.bbox("O")
        px0, py0, px1, py1 = ctx.bbox("period")
        return dict(width=ctx.adv("O"), comps=[E.comp("O"), E.comp("period", E.shift(ctx, (ox0 + ox1) / 2 - (px0 + px1) / 2, (oy0 + oy1) / 2 - (py0 + py1) / 2))])

    A(font, N(0x0298), 0x0298, bilabial)

    def v_hook(cap):
        def b(ctx):
            m = metrics(ctx)
            H = m["C"] if cap else m["x"]
            S, Bt = (m["S"], m["B"]) if cap else (m["s"], m["b"])
            side = m["uc_side"] if cap else m["lc_side"]
            W = (m["Hw"] if cap else m["nw"]) * 0.98
            sb = m["sbs"] if cap else m["sbl"]
            x0, x1 = sb, W - sb
            p = CY.cup(ctx, x0, x1, H * 0.86, -m["os"], side, Bt)
            r = (x1 - x0) * 0.18
            hook = band(ctx, x1 - side / 2 - r, H * 0.86, r + side / 2, H - H * 0.86, side, Bt, 0, 150)
            return dict(width=W, paths=[p, hook, R(ctx, x0, H * 0.86 - 2, x0 + side, H)])

        return b

    A(font, N(0x028B), 0x028B, v_hook(False))
    A(font, N(0x01B2), 0x01B2, v_hook(True))
