"""Cyrillic local/cursive forms and specialist character sets for AE Sans."""
import math

import extend as E
import cyrillic as CY
import ipa as IPA
from cyrillic import R, metrics, modified, transformed_paths, accented

N = lambda cp: E.nice_name(cp)  # noqa: E731
LC = ("Letter", "Lowercase")


def bc(cp):
    return CY.by_cp(cp)


def is_italic(font):
    return bool(font.masters[0].italicAngle)


# ---------------------------------------------------------------- Cyrillic forms

def soft_tall(base):
    """ь / ю with the stem rising to the ascender (Bulgarian forms)."""

    def b(ctx):
        m = metrics(ctx)
        X0 = ctx.bbox(base)[0]
        on = [q for q in ctx.pts_on(base) if abs(q[1] - m["x"]) < 2]
        xs = sorted(x for x, y in on)
        s = m["s"]
        stem = [x for x in xs if x < X0 + s * 1.5]
        lo, hi = (min(stem), max(stem)) if len(stem) >= 2 else (X0, X0 + s)
        paths = modified(ctx, base, lambda x, y: (x, m["asc"]) if (abs(y - m["x"]) < 2 and lo - 1 <= x <= hi + 1) else (x, y))
        return dict(width=ctx.adv(base), paths=paths)

    return b


def zhe_tall(ctx):
    k = "k"
    X0 = ctx.bbox(k)[0]
    m = metrics(ctx)
    a = X0 + m["s"] / 2
    adv = ctx.adv(k)
    dx = adv - 2 * a
    return dict(width=dx + adv, paths=E.all_paths(ctx, k, E.shift(ctx, dx, 0)) +
                transformed_paths(ctx, k, E.compose(E.shift(ctx, dx, 0), E.mirror_x(ctx, a))))


def italic_defaults(font):
    """Cursive Cyrillic italic forms become the italic defaults."""
    if not is_italic(font):
        return
    A = E.add_glyph
    A(font, N(0x0438), 0x0438, E.alias("u"), LC)          # и
    A(font, N(0x043F), 0x043F, E.alias("n"), LC)          # п
    A(font, N(0x0442), 0x0442, E.alias("m"), LC)          # т
    A(font, N(0x0434), 0x0434, E.alias("g"), LC)          # д
    A(font, N(0x0448), 0x0448, E.alias(bc(0x026F)), LC)   # ш = ɯ
    A(font, N(0x0446), 0x0446, CY.tail_right("u", lc=True), LC)        # ц
    A(font, N(0x0449), 0x0449, CY.tail_right(bc(0x026F), lc=True), LC)  # щ


def local_forms(font):
    """Bulgarian (both styles) and Serbian/Macedonian (italic) alternates.
    Returns {language: [(default, alternate), ...]} for the locl feature."""
    A = E.add_glyph
    bgr = [(0x0434, E.alias("g")), (0x0438, E.alias("u")), (0x0439, accented("u", "brevecomb")),
           (0x045D, accented("u", "gravecomb")), (0x043A, E.alias("k")), (0x043B, E.alias(bc(0x028C))),
           (0x043F, E.alias("n")), (0x0442, E.alias("m")), (0x0446, CY.tail_right("u", lc=True)),
           (0x0448, E.alias(bc(0x026F))), (0x0449, CY.tail_right(bc(0x026F), lc=True)), (0x0436, zhe_tall),
           (0x044C, soft_tall(bc(0x044C))), (0x044E, soft_tall(bc(0x044E)))]
    out = {"BGR": []}
    for cp, fn in bgr:
        name = f"{N(cp)}.loclBGR"
        A(font, name, None, fn, LC)
        if name in E.GLYPH:
            out["BGR"].append((N(cp), name))
    if is_italic(font):
        idot = "idotless" if "idotless" in E.GLYPH else "dotlessi"
        srb = [(0x0431, E.alias(bc(0x03B4))), (0x0433, accented(idot, "macroncomb")),
               (0x043F, accented("n", "macroncomb")), (0x0442, accented("m", "macroncomb"))]
        out["SRB"] = []
        for cp, fn in srb:
            name = f"{N(cp)}.loclSRB"
            A(font, name, None, fn, LC)
            if name in E.GLYPH:
                out["SRB"].append((N(cp), name))
    return out


def add_locl(font, forms):
    pre = font.featurePrefixes[0]
    langs = {"BGR": ["BGR"], "SRB": ["SRB", "MKD"]}
    for key, tags in langs.items():
        for t in tags:
            ls = f"languagesystem cyrl {t};"
            if forms.get(key) and ls not in pre.code:
                pre.code = pre.code.replace("languagesystem cyrl dflt;", f"languagesystem cyrl dflt;\n{ls}")
    feats = {f.name: f for f in font.features}
    code = ["", "script cyrl;"]
    for key, tags in langs.items():
        pairs = forms.get(key) or []
        if not pairs:
            continue
        look = f"locl_cyrl_{key.lower()}"
        code.append(f"language {tags[0]};")
        code.append(f"lookup {look} {{")
        code += [f"\tsub {a} by {b};" for a, b in pairs]
        code.append(f"}} {look};")
        for t in tags[1:]:
            code.append(f"language {t};")
            code.append(f"lookup {look};")
    feats["locl"].code = feats["locl"].code.rstrip() + "\n" + "\n".join(code)
    feats["locl"].automatic = False


# ---------------------------------------------------------------- helpers for specialist sets

def lig(a, b, overlap_frac=0.12):
    def f(ctx):
        wa = ctx.adv(a)
        ov = wa * overlap_frac
        return dict(width=wa - ov + ctx.adv(b), comps=[E.comp(a), E.comp(b, E.shift(ctx, wa - ov, 0))])

    return f


def with_dot(base):
    def f(ctx):
        X0, Y0, X1, Y1 = ctx.bbox(base)
        px0, py0, px1, py1 = ctx.bbox("period")
        return dict(width=ctx.adv(base), comps=[E.comp(base), E.comp("period", E.shift(ctx, (X0 + X1) / 2 - (px0 + px1) / 2 + 8, (Y0 + Y1) / 2 - (py0 + py1) / 2))])

    return f


def stem_below(base, lc):
    def f(ctx):
        m = metrics(ctx)
        X0, Y0, X1, Y1 = ctx.bbox(base)
        c = (X0 + X1) / 2
        s = m["s"] if lc else m["S"]
        return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, c - s / 2, m["desc"] * (0.9 if lc else 0.7), c + s / 2, Y0 + 20)])

    return f


def curl_stem(base, side="right"):
    """Small loop at the foot of the stem (ȡ ȴ ȵ ȶ)."""

    def f(ctx):
        m = metrics(ctx)
        on = [q for q in ctx.pts_on(base) if abs(q[1]) < 2]
        xs = sorted(x for x, y in on)
        x1 = xs[-1] if side == "right" else xs[1] if len(xs) > 1 else xs[0]
        r = m["s"] * 0.7 + 20
        return dict(width=ctx.adv(base) + r * 0.9, comps=[E.comp(base)],
                    paths=CY.ring(ctx, x1 + r * 0.25, r * 0.15, r, r, m["s"] * 0.55, m["s"] * 0.5))

    return f


def circled(base):
    def f(ctx):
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

    return f


def dots(positions, scale=1.0):
    """Punctuation made of periods at (x, y) offsets in units of the dot."""

    def f(ctx):
        px0, py0, px1, py1 = ctx.bbox("period")
        d = (px1 - px0) * scale
        gap = d * 1.25
        comps = []
        xs = [p[0] for p in positions]
        for x, y in positions:
            comps.append(E.comp("period", E.shift(ctx, 40 - px0 + (x - min(xs)) * gap, y * gap)))
        w = 80 + (max(xs) - min(xs)) * gap + (px1 - px0)
        return dict(width=w, comps=comps)

    return f


def sheared(base, ang=12):
    t = math.tan(math.radians(ang))

    def f(ctx):
        m = metrics(ctx)
        return dict(width=ctx.adv(base) + 20, paths=transformed_paths(ctx, base, (1, 0, t, 1, -m["x"] / 2 * t, 0)))

    return f


def build(font):
    for m in font.masters:
        metrics(E.CTX[m.id])
    A = E.add_glyph
    idot = "idotless" if "idotless" in E.GLYPH else "dotlessi"

    # ---- historical / APA / Sino-Tibetan / transliteration phonetics
    A(font, N(0x029E), 0x029E, IPA.turned("k", "x"))                      # ʞ
    A(font, N(0xA7B0), 0xA7B0, IPA.turned("K", "C"))                      # Ʞ
    A(font, N(0x02A0), 0x02A0, E.stem_hook("q", "top-right", "right"))    # ʠ
    for cp, a, b in [(0x02A3, "d", "z"), (0x02A4, "d", "ezh"), (0x02A5, "d", bc(0x0291)), (0x02A6, "t", "s"),
                     (0x02A7, "t", "esh"), (0x02A8, "t", bc(0x0255)), (0x02A9, "f", bc(0x014B)), (0x02AA, "l", "s"),
                     (0x02AB, "l", "z")]:
        A(font, N(cp), cp, lig(a, b))
    A(font, N(0x0322), 0x0322, lambda c: dict(width=200, paths=[E.arc_stroke(c, 60 + 55, c.below_top - 60, 55, c.mark_t * 0.85, 180, 330)],
                                               anchors={"_bottom": (100, 0)}), ("Mark", "Nonspacing"))
    A(font, N(0x1D05), 0x1D05, IPA.small_cap("D"))                       # ᴅ
    A(font, N(0x1D00), 0x1D00, IPA.small_cap("A"))                       # ᴀ
    A(font, N(0x1D07), 0x1D07, IPA.small_cap("E"))                       # ᴇ
    A(font, N(0xA7AF), 0xA7AF, IPA.small_cap("Q"))                       # ꞯ
    A(font, N(0xAB65), 0xAB65, IPA.small_cap(bc(0x03A9)))                 # ꭥ
    A(font, N(0x1D7B), 0x1D7B, E.centred_bar(bc(0x026A), lambda c: c.xh * 0.5, lambda c, a, b_: (b_ - a) * 0.5))  # ᵻ
    A(font, "Usmall", None, IPA.small_cap("U"))
    A(font, N(0x1D7E), 0x1D7E, E.centred_bar("Usmall", lambda c: c.xh * 0.45, lambda c, a, b_: (b_ - a) * 0.55))  # ᵾ
    sup = lambda c: c.bbox("onesuperior")[1] + 10  # noqa: E731
    for cp, src, low in [(0x1D4D, "g", True), (0x1D4A, bc(0x0259), False), (0x02E2, "s", False), (0x02B4, bc(0x0279), False)]:
        yb = sup if not low else (lambda c: c.bbox("onesuperior")[1] + 10 + (-c.desc) * 0.62 * 0.62)
        A(font, N(cp), cp, E.scaled(src, 0.62, yb, E.SUP_STEM_RATIO * 0.95, 20))
    for cp, base in [(0x0221, "d"), (0x0234, "l"), (0x0235, "n"), (0x0236, "t")]:
        A(font, N(cp), cp, curl_stem(base))
    A(font, N(0x027F), 0x027F, CY.mirrored(bc(0x027E)))                   # ɿ
    A(font, N(0x0285), 0x0285, CY.mirrored("esh"))                         # ʅ
    A(font, N(0x02AE), 0x02AE, IPA.turned("h", "x"))
    A(font, N(0x02AF), 0x02AF, CY.tail_right(N(0x02AE), lc=True))
    A(font, N(0x02BD), 0x02BD, E.alias("quotereversed") if "quotereversed" in E.GLYPH else E.alias("quoteleft"))
    A(font, N(0x02BE), 0x02BE, lambda c: dict(width=180, paths=[E.arc_stroke(c, 60, c.cap - 80, 55, c.mark_t * 0.85, -90, 90)]))
    A(font, N(0x02BF), 0x02BF, lambda c: dict(width=180, paths=[E.arc_stroke(c, 120, c.cap - 80, 55, c.mark_t * 0.85, 90, 270)]))

    # disordered speech: modifiers, marks, letters
    A(font, N(0x02EC), 0x02EC, E.scaled("v", 0.5, lambda c: -c.xh * 0.45, E.SUP_STEM_RATIO, 20))
    A(font, N(0x02ED), 0x02ED, E.scaled("equal", 0.6, lambda c: c.cap * 0.62, E.SUP_STEM_RATIO, 20))
    for cp, fn in {
        0x0346: lambda t: [(60, 0, 200, t), (60, 0, 60 + t, 90), (200 - t, 0, 200, 90)],
        0x034A: lambda t: [(60, 40, 200, 40 + t)],
    }.items():
        A(font, N(cp), cp, IPA.mark_rects(fn, below=False))
    for cp, fn in {
        0x0347: lambda t: [(60, 0, 200, t), (60, 70, 200, 70 + t)],
        0x0349: lambda t: [(60, 0, 60 + t, 110), (60, 0, 170, t)],
        0x0354: lambda t: [(60, 50 - t / 2, 200, 50 + t / 2)],
        0x0355: lambda t: [(60, 50 - t / 2, 200, 50 + t / 2)],
    }.items():
        A(font, N(cp), cp, IPA.mark_rects(fn, below=True))
    for cp in (0x034B, 0x034C):  # homothetic / almost-equal above: two tildes
        def f(ctx):
            x0, y0, x1, y1 = ctx.bbox("tildecomb")
            ax, ay = E.anchor(ctx, "tildecomb", "_top")
            h = y1 - y0
            return dict(width=ctx.adv("tildecomb"), comps=[E.comp("tildecomb"), E.comp("tildecomb", E.shift(ctx, 0, h * 0.9))], anchors={"_top": (ax, ay)})
        A(font, N(cp), cp, f, ("Mark", "Nonspacing"))
    for cp, base, below in [(0x1ABB, "parenleft", False), (0x1ABD, "parenleft", True)]:
        def f(ctx, below=below):
            s = 0.32
            y = (ctx.below_top - 170) if below else (ctx.xh + 60)
            l = E.scaled("parenleft", s, lambda c: y, 1.0)(ctx)
            r = E.scaled("parenright", s, lambda c: y, 1.0)(ctx)
            if not l or not r:
                return None
            for p in r["paths"]:
                for n in p.nodes:
                    n.position = type(n.position)(n.position.x + 160, n.position.y)
            an = {"_bottom": (130, 0)} if below else {"_top": (130, ctx.xh)}
            return dict(width=0, paths=l["paths"] + r["paths"], anchors=an)
        A(font, N(cp), cp, f, ("Mark", "Nonspacing"))
    for cp, src in [(0x208D, "parenleft"), (0x208E, "parenright")]:
        A(font, N(cp), cp, E.scaled(src, E.SUP_SCALE, lambda c: -c.cap * 0.18, E.SUP_STEM_RATIO, 0))
    for cp, src in [(0x207A, "plus"), (0x207B, "minus"), (0x207C, "equal")]:
        A(font, N(cp), cp, E.scaled(src, E.SUP_SCALE, lambda c: c.bbox("onesuperior")[1] + 40, E.SUP_STEM_RATIO, 0))
    for cp, src in [(0x208A, "plus"), (0x208B, "minus"), (0x208C, "equal")]:
        A(font, N(cp), cp, E.scaled(src, E.SUP_SCALE, lambda c: -c.cap * 0.18 + 40, E.SUP_STEM_RATIO, 0))
    for cp, base in [(0x24B8, "C"), (0x24BB, "F"), (0x24BC, "G"), (0x24C1, "L"), (0x24C3, "N"), (0x24C5, "P"),
                     (0x24C7, "R"), (0x24C8, "S"), (0x24C9, "T"), (0x24CB, "V")]:
        A(font, N(cp), cp, circled(base))
    A(font, N(0x25EF), 0x25EF, lambda c: dict(width=c.cap + 200, paths=CY.ring(c, c.cap / 2 + 100, c.cap * 0.42, c.cap / 2 + 60, c.cap / 2 + 60, c.stem_lc * 0.7, c.stem_lc * 0.7)))
    A(font, N(0xA78E), 0xA78E, CY.tail_right(N(0x026C), lc=True))        # ꞎ (belt + retroflex, approximated)
    A(font, N(0x1DF04), 0x1DF04, E.centred_bar(bc(0x029F), lambda c: c.xh * 0.5, lambda c, a, b_: (b_ - a) * 0.45))
    A(font, N(0x1DF03), 0x1DF03, CY.mirrored("k"))                         # 𝼃 reversed k
    A(font, N(0x1DF07), 0x1DF07, CY.mirrored(bc(0x014B)))                  # 𝼇 reversed eng
    A(font, N(0x1DF02), 0x1DF02, IPA.turned(bc(0x0262), "x"))              # 𝼂 small cap turned G
    A(font, N(0x1DF01), 0x1DF01, CY.mirrored("g"))                         # 𝼁 reversed script g
    A(font, N(0x1DF06), 0x1DF06, E.centred_bar(bc(0x028E), lambda c: c.xh * 0.5, lambda c, a, b_: (b_ - a) * 0.4))
    A(font, N(0x1DF05), 0x1DF05, CY.tail_right(bc(0x026E), lc=True))
    A(font, N(0x1DF00), 0x1DF00, CY.tail_right(N(0x02A9), lc=True))
    for cp, src in [(0x10790, N(0x02A9)), (0x10799, N(0x02AA)), (0x1079A, N(0x02AB)), (0x1079C, N(0x1DF04)),
                    (0x1079D, N(0x026D)), (0x1079F, N(0x1DF05)), (0x107A1, N(0x1DF06)), (0x107AA, bc(0x0280))]:
        if src in E.GLYPH:
            A(font, N(cp), cp, E.scaled(src, 0.62, sup, E.SUP_STEM_RATIO * 0.95, 20))
    for cp, base in [(0x1D459, "l"), (0x1D453, "f"), (0x1D45D, "p")]:
        A(font, N(cp), cp, sheared(base))

    # combining arrows below and single parentheses (scaled from DM Sans' own glyphs)
    def small_mark(src, below, scale, xoff=0, rot=False):
        def f(ctx):
            if src not in E.GLYPH:
                return None
            x0, y0, x1, y1 = ctx.bbox(src)
            yb = (ctx.below_top - (y1 - y0) * scale - 10) if below else (ctx.xh + 60)
            sc = E.scaled(src, scale, lambda c: yb - y0 * scale, 1.0)(ctx)
            if not sc:
                return None
            w = (x1 - x0) * scale
            for p in sc["paths"]:
                for n in p.nodes:
                    n.position = type(n.position)(n.position.x - x0 * scale - w / 2 + xoff, n.position.y)
            an = {"_bottom": (xoff, 0)} if below else {"_top": (xoff, ctx.xh)}
            return dict(width=0, paths=sc["paths"], anchors=an)
        return f

    for cp, src, below, sc_, xo in [(0x034D, "leftRightArrow", True, 0.42, 0), (0x034E, "upArrow", True, 0.32, 0),
                                    (0x0362, "rightArrow", True, 0.5, 120), (0x1AC1, "parenleft", False, 0.3, -60),
                                    (0x1AC2, "parenright", False, 0.3, 60), (0x1AC3, "parenleft", True, 0.3, -60),
                                    (0x1AC4, "parenright", True, 0.3, 60)]:
        A(font, N(cp), cp, small_mark(src, below, sc_, xo), ("Mark", "Nonspacing"))

    # ---- Greek archaic / symbols (reliable forms only)
    for cp, src in [(0x03DC, "F"), (0x03F7, "Thorn"), (0x03F8, "thorn"), (0x03FA, "M"), (0x03FB, bc(0x043C)),
                    (0x03D0, bc(0x03B2)), (0x03F0, bc(0x03BA)), (0x03F1, bc(0x03C1)), (0x03D2, "Y")]:
        if src in E.GLYPH:
            A(font, N(cp), cp, E.alias(src))
    A(font, N(0x03DD), 0x03DD, IPA.small_cap("F"))
    for cp, base, lc in [(0x03D8, "O", False), (0x03D9, "o", True)]:
        A(font, N(cp), cp, stem_below(base, lc))
    for cp, base in [(0x037C, "c"), (0x037D, bc(0x0254)), (0x03FE, "C"), (0x03FF, bc(0x0186))]:
        A(font, N(cp), cp, with_dot(base))
    A(font, N(0x03FC), 0x03FC, E.stem_bar(bc(0x03C1), lambda c: c.desc * 0.5, reach=0.6))
    A(font, N(0x03D3), 0x03D3, accented(N(0x03D2), "acutecomb.case"))
    A(font, N(0x03D4), 0x03D4, accented(N(0x03D2), "dieresiscomb.case"))

    def heta(lc):
        def f(ctx):
            m = metrics(ctx)
            H = m["x"] if lc else m["C"]
            S, B = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            W = (m["nw"] if lc else m["Hw"]) * 0.8
            sb = m["sbl"] if lc else m["sbs"]
            return dict(width=W, paths=[R(ctx, sb, 0, sb + S, H), R(ctx, sb, H / 2 - B / 2, W - sb, H / 2 + B / 2), R(ctx, W - sb - S, H / 2 - 2, W - sb, H)])
        return f

    A(font, N(0x0370), 0x0370, heta(False))
    A(font, N(0x0371), 0x0371, heta(True))

    # ---- Cyrillic historical (reliable forms)
    A(font, N(0x0460), 0x0460, E.alias(bc(0xA7B6)))     # Ѡ
    A(font, N(0x0461), 0x0461, E.alias(bc(0x03C9)))     # ѡ
    A(font, N(0x0470), 0x0470, E.alias(bc(0x03A8)))     # Ѱ
    A(font, N(0x0471), 0x0471, E.alias(bc(0x03C8)))     # ѱ

    def yus(lc):
        def f(ctx):
            m = metrics(ctx)
            base = bc(0x028C) if lc else bc(0x039B)
            X0, Y0, X1, Y1 = ctx.bbox(base)
            S = m["s"] if lc else m["S"]
            c = (X0 + X1) / 2
            return dict(width=ctx.adv(base), comps=[E.comp(base)], paths=[R(ctx, c - S / 2, 0, c + S / 2, Y1 * 0.62)])
        return f

    A(font, N(0x0466), 0x0466, yus(False))
    A(font, N(0x0467), 0x0467, yus(True))

    def iotified(base, lc):
        def f(ctx):
            m = metrics(ctx)
            S, Bt = (m["s"], m["b"]) if lc else (m["S"], m["B"])
            H = m["x"] if lc else m["C"]
            sb = m["sbl"] if lc else m["sbs"]
            bx0 = ctx.bbox(base)[0]
            gap = (m["nw"] if lc else m["Hw"]) * 0.08
            dx = sb + S + gap - bx0 + S * 0.3
            return dict(width=dx + ctx.adv(base), comps=[E.comp(base, E.shift(ctx, dx, 0))],
                        paths=[R(ctx, sb, 0, sb + S, H), R(ctx, sb + S - 2, H / 2 - Bt / 2, dx + bx0 + S * 0.8, H / 2 + Bt / 2)])
        return f

    A(font, N(0x0468), 0x0468, iotified(N(0x0466), False))
    A(font, N(0x0469), 0x0469, iotified(N(0x0467), True))

    def ot(lc):
        def f(ctx):
            om = N(0x0461) if lc else N(0x0460)
            te = bc(0x0442)
            X0, Y0, X1, Y1 = ctx.bbox(om)
            sc = E.scaled(te, 0.55, lambda c: (c.xh if lc else c.cap) + 40, 1.0)(ctx)
            if not sc:
                return None
            tx0 = min(n.position.x for p in sc["paths"] for n in p.nodes)
            tx1 = max(n.position.x for p in sc["paths"] for n in p.nodes)
            dx = (X0 + X1) / 2 - (tx0 + tx1) / 2
            for p in sc["paths"]:
                for n in p.nodes:
                    n.position = type(n.position)(n.position.x + dx, n.position.y)
            return dict(width=ctx.adv(om), comps=[E.comp(om)], paths=sc["paths"])
        return f

    A(font, N(0x047E), 0x047E, ot(False))
    A(font, N(0x047F), 0x047F, ot(True))

    # ---- Coptic: Greek-derived letters (+ shei, dei); lowercase = small capitals
    coptic = [(0x2C80, "A"), (0x2C82, "B"), (0x2C84, bc(0x0393)), (0x2C86, bc(0x0394)), (0x2C88, bc(0x0404)),
              (0x2C8C, "Z"), (0x2C8E, "H"), (0x2C90, bc(0x0398)), (0x2C92, "I"), (0x2C94, "K"), (0x2C96, bc(0x039B)),
              (0x2C98, "M"), (0x2C9A, "N"), (0x2C9C, bc(0x039E)), (0x2C9E, "O"), (0x2CA0, bc(0x03A0)), (0x2CA2, "P"),
              (0x2CA4, "C"), (0x2CA6, "T"), (0x2CA8, "Y"), (0x2CAA, bc(0x03A6)), (0x2CAC, "X"), (0x2CAE, bc(0x03A8)),
              (0x2CB0, bc(0xA7B6)), (0x03E2, bc(0x0428)), (0x03EE, "dagger")]
    for cp, src in coptic:
        if src not in E.GLYPH:
            continue
        A(font, N(cp), cp, E.alias(src))
        A(font, N(cp + 1), cp + 1, IPA.small_cap(src))
    A(font, N(0x2CFF), 0x2CFF, E.alias("bar"))

    # ---- punctuation, editorial and metrical marks (simple geometric forms)
    for cp, pos in [(0x2056, [(0, 0), (1, 1.6), (2, 0)]), (0x2058, [(0, 1.3), (1, 2.6), (1, 0), (2, 1.3)]),
                    (0x2059, [(0, 0), (0, 2.6), (1, 1.3), (2, 0), (2, 2.6)]), (0x205A, [(0, 0), (0, 2.2)]),
                    (0x205B, [(0, 1.3), (1, 2.6), (1, 0), (2, 1.3)]), (0x205C, [(0, 1.3), (1, 2.6), (1, 0), (2, 1.3), (1, 1.3)]),
                    (0x205D, [(0, 0), (0, 1.6), (0, 3.2)]), (0x205E, [(0, 0), (0, 1.4), (0, 2.8), (0, 4.2)]),
                    (0x22EE, [(0, 0.6), (0, 2.2), (0, 3.8)])]:
        A(font, N(cp), cp, dots(pos))

    def circ_x(ctx):
        m = metrics(ctx)
        r = m["C"] * 0.36
        cx, cy = 60 + r, m["C"] * 0.36
        t = m["s"] * 0.75
        k = r * 0.7
        return dict(width=2 * r + 120, paths=CY.ring(ctx, cx, cy, r, r, t, t) +
                    [E.poly(ctx, [(cx - k, cy - k + t * 0.7), (cx - k + t * 0.7, cy - k), (cx + k, cy + k - t * 0.7), (cx + k - t * 0.7, cy + k)]),
                     E.poly(ctx, [(cx - k, cy + k - t * 0.7), (cx + k - t * 0.7, cy - k), (cx + k, cy - k + t * 0.7), (cx - k + t * 0.7, cy + k)])])

    A(font, N(0x2297), 0x2297, circ_x)
    A(font, N(0x2AFD), 0x2AFD, lig("slash", "slash", 0.35))
    A(font, N(0x2E17), 0x2E17, lambda c: dict(width=c.adv("hyphen"), paths=[E.poly(c, [(80, c.xh * 0.42), (c.adv("hyphen") - 80, c.xh * 0.52), (c.adv("hyphen") - 80, c.xh * 0.52 + c.bar), (80, c.xh * 0.42 + c.bar)]),
                                                                       E.poly(c, [(80, c.xh * 0.62), (c.adv("hyphen") - 80, c.xh * 0.72), (c.adv("hyphen") - 80, c.xh * 0.72 + c.bar), (80, c.xh * 0.62 + c.bar)])]))
    A(font, N(0x2E0F), 0x2E0F, lambda c: dict(width=c.adv("hyphen"), paths=[R(c, 60, -c.bar * 1.5, c.adv("hyphen") - 60, -c.bar * 0.5)]))

    def corner(cp, kind):
        def f(ctx):
            m = metrics(ctx)
            x0, y0, x1, y1 = ctx.bbox("bracketleft")
            t = m["s"] * 0.85
            w = (x1 - x0) * 1.15
            arm = w * 0.9
            if kind == "tl":
                paths = [R(ctx, 80, y1 - t, 80 + arm, y1), R(ctx, 80, y1 * 0.45, 80 + t, y1)]
            elif kind == "tr":
                paths = [R(ctx, 80, y1 - t, 80 + arm, y1), R(ctx, 80 + arm - t, y1 * 0.45, 80 + arm, y1)]
            elif kind == "bl":
                paths = [R(ctx, 80, y0, 80 + arm, y0 + t), R(ctx, 80, y0, 80 + t, y1 * 0.4)]
            else:
                paths = [R(ctx, 80, y0, 80 + arm, y0 + t), R(ctx, 80 + arm - t, y0, 80 + arm, y1 * 0.4)]
            return dict(width=arm + 160, paths=paths)
        return f

    for cp, kind in [(0x2E02, "tl"), (0x2E03, "tr"), (0x2E09, "tl"), (0x2E0A, "tr"), (0x2E0C, "bl"), (0x2E0D, "br"),
                     (0x300C, "tl"), (0x300D, "br")]:
        A(font, N(cp), cp, corner(cp, kind))
    for cp, src in [(0x3008, "angleleft"), (0x3009, "angleright")]:
        if src in E.GLYPH:
            A(font, N(cp), cp, E.alias(src))
    A(font, N(0x300A), 0x300A, lig("angleleft", "angleleft", 0.45))
    A(font, N(0x300B), 0x300B, lig("angleright", "angleright", 0.45))
    A(font, N(0x301A), 0x301A, lig("bracketleft", "bracketleft", 0.6))
    A(font, N(0x301B), 0x301B, lig("bracketright", "bracketright", 0.6))
    A(font, N(0x2E0B), 0x2E0B, lambda c: dict(width=c.xh * 0.6 + 120, paths=[R(c, 60, c.cap - c.xh * 0.6, 60 + c.xh * 0.6, c.cap),
                                                                             R(c, 60 + c.stem_lc * 0.7, c.cap - c.xh * 0.6 + c.stem_lc * 0.7, 60 + c.xh * 0.6 - c.stem_lc * 0.7, c.cap - c.stem_lc * 0.7, outer=False)]))

    def asterism(ctx):
        sc = E.scaled("asterisk", 0.62, lambda c: c.cap * 0.62, 1.0)(ctx)
        if not sc:
            return None
        x0, y0, x1, y1 = ctx.bbox("asterisk")
        w = (x1 - x0) * 0.62
        out = []
        for dx, dy in [(0, 0), (w * 1.05, 0), (w * 0.52, -w * 0.95)]:
            for p in sc["paths"]:
                q = E.clone_path(p)
                for n in q.nodes:
                    n.position = type(n.position)(n.position.x + dx + dy * ctx.t, n.position.y + dy)
                out.append(q)
        return dict(width=w * 2.05 + 140, paths=out)

    A(font, N(0x2042), 0x2042, asterism)
    A(font, N(0x0359), 0x0359, lambda c: (lambda sc: dict(width=0, paths=sc["paths"], anchors={"_bottom": (c.bbox("asterisk")[2] * 0.25, 0)}) if sc else None)(
        E.scaled("asterisk", 0.45, lambda c2: c2.below_top - 170, 1.0)(c)), ("Mark", "Nonspacing"))

    def metrical(spec):
        """⏑ breve, ⏒ long over short ... from bars (L) and breves (S)."""
        def f(ctx):
            m = metrics(ctx)
            t = m["s"] * 0.8
            W = 520
            paths, yy = [], ctx.xh * 0.05
            for part in spec[::-1]:
                row = []
                if part == "L":
                    row = [R(ctx, 60, yy, W - 60, yy + t)]
                    yy += t + 90
                else:
                    n = len(part)
                    seg = (W - 120) / n
                    for i in range(n):
                        cx = 60 + seg * (i + 0.5)
                        row.append(E.arc_stroke(ctx, cx, yy + seg * 0.42, seg * 0.42, t, 200, 340))
                    yy += seg * 0.42 + 90
                paths += row
            return dict(width=W, paths=paths)
        return f

    for cp, spec in [(0x23D1, ["S"]), (0x23D2, ["L", "S"]), (0x23D3, ["S", "L"]), (0x23D4, ["L", "SS"]),
                     (0x23D5, ["SS", "L"]), (0x23D6, ["SS"])]:
        A(font, N(cp), cp, metrical(spec))
