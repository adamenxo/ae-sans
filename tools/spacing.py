"""Optical spacing for AE Sans (HT-Letterspacer-style area method).

Each side of a glyph gets the sidebearing that makes the white area between
the side and its neighbour boundary equal to a target area, measured inside
the glyph's zone (x-height for lowercase, cap height for capitals and
figures) with a limited depth, in de-slanted space. Targets are calibrated
per master from n (lowercase) and H (capitals) times a tightness factor, so
optical-size and weight differences of DM Sans are kept.

Usage:
  python3 spacing.py report <font.glyphs>
  python3 spacing.py apply <in.glyphs> <out.glyphs> <tightness> [space_factor]
"""
import sys
import unicodedata

import glyphsLib

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import extend as E  # noqa: E402

STEP = 6          # scanline spacing in units
DEPTH = 0.15      # max profile depth, fraction of zone height
SEG = 10          # points per curve when flattening


def flatten(ctx, name):
    """Outline as polylines in de-slanted space."""
    polys = []
    for p in E.all_paths(ctx, name):
        nodes = p.nodes
        pts = [(n.position.x - n.position.y * ctx.t - ctx.ish, n.position.y, n.type) for n in nodes]
        start = next((i for i, q in enumerate(pts) if q[2] != "offcurve"), None)
        if start is None:
            continue
        seq = pts[start + 1:] + pts[:start + 1]
        cur = pts[start][:2]
        poly = [cur]
        buf = []
        for x, y, t in seq:
            if t == "offcurve":
                buf.append((x, y))
                continue
            if t == "curve" and len(buf) == 2:
                (x1, y1), (x2, y2) = buf
                x0, y0 = cur
                for k in range(1, SEG + 1):
                    u = k / SEG
                    a, b_, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
                    poly.append((a * x0 + b_ * x1 + c * x2 + d * x, a * y0 + b_ * y1 + c * y2 + d * y))
            else:
                poly.append((x, y))
            cur = (x, y)
            buf = []
        polys.append(poly)
    return polys


def scan(polys, y):
    xs = []
    for poly in polys:
        n = len(poly)
        for i in range(n):
            (x0, y0), (x1, y1) = poly[i - 1], poly[i]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
    return (min(xs), max(xs)) if xs else None


def edges(polys):
    import numpy as np

    segs = []
    for poly in polys:
        for i in range(len(poly)):
            (xa, ya), (xb, yb) = poly[i - 1], poly[i]
            if ya != yb:
                segs.append((xa, ya, xb, yb))
    return np.array(segs, dtype=float).reshape(-1, 4)


def scan_rows(polys, ys):
    """Vectorised scanlines: arrays of leftmost / rightmost ink x per row
    (inf / -inf where a row has no ink)."""
    import numpy as np

    e = edges(polys)
    ys = np.asarray(ys, dtype=float)[:, None]
    if not len(e):
        return np.full(ys.shape[0], np.inf), np.full(ys.shape[0], -np.inf)
    xa, ya, xb, yb = e[:, 0], e[:, 1], e[:, 2], e[:, 3]
    hit = ((ya <= ys) & (ys < yb)) | ((yb <= ys) & (ys < ya))
    x = xa + (ys - ya) * (xb - xa) / (yb - ya)
    left = np.where(hit, x, np.inf).min(axis=1)
    right = np.where(hit, x, -np.inf).max(axis=1)
    return left, right


def side_areas(polys, y0, y1):
    """(X0, X1, white area inside the left profile, ... right profile) within
    the zone, profiles clipped at DEPTH of the zone height."""
    import numpy as np

    ys = np.arange(y0 + STEP / 2, y1, STEP)
    lft, rgt = scan_rows(polys, ys)
    ok = np.isfinite(lft)
    rows = list(zip(lft[ok], rgt[ok]))
    if len(rows) < 3:
        return None
    X0 = min(r[0] for r in rows)
    X1 = max(r[1] for r in rows)
    depth = (y1 - y0) * DEPTH
    n_empty = round((y1 - y0) / STEP) - len(rows)
    aL = sum(min(r[0] - X0, depth) for r in rows) * STEP + n_empty * depth * STEP
    aR = sum(min(X1 - r[1], depth) for r in rows) * STEP + n_empty * depth * STEP
    return X0, X1, aL, aR


def zone(ctx, cp):
    cat = unicodedata.category(chr(cp))
    if cat == "Ll" or cat == "Lo" or cat == "Lm":
        return "lc", (0, ctx.xh)
    if cat in ("Lu", "Lt", "Nd") or chr(cp).isdigit():
        return "uc", (0, ctx.cap)
    return None, (0, 0)


def plan(font, tight, figures_like_caps=True):
    """New (lsb, rsb) per glyph per master, from the area method."""
    out = {}
    for m in font.masters:
        ctx = E.CTX[m.id]
        H = ctx.layer("H")
        n_ = flatten(ctx, "n")
        h_ = flatten(ctx, "H")
        an = side_areas(n_, 0, ctx.xh)
        aH = side_areas(h_, 0, ctx.cap)
        lsb_n = an[0] - 0  # de-slanted lsb of n
        lsb_H = aH[0]
        # a straight side has ~zero inside-area, so the target is the n / H side area
        tgt = {"lc": lsb_n * tight * ctx.xh, "uc": lsb_H * tight * ctx.cap}
        for g in font.glyphs:
            if not g.unicode or ".tf" in g.name:
                continue
            cp = int(g.unicode, 16)
            kind, (y0, y1) = zone(ctx, cp)
            if not kind:
                continue
            L = g.layers[m.id]
            if not (L.paths or L.components):
                continue
            polys = flatten(ctx, g.name)
            r = side_areas(polys, y0, y1)
            if r is None:
                continue
            X0, X1, aL, aR = r
            H_ = y1 - y0
            lsb = (tgt[kind] - aL) / H_
            rsb = (tgt[kind] - aR) / H_
            out.setdefault(g.name, {})[m.id] = (X0, X1, lsb, rsb)
    return out


def report(path):
    font = load(path)
    p = plan(font, 1.0)
    mid = font.masters[[m.name for m in font.masters].index("24pt Regular")].id if "24pt Regular" in [m.name for m in font.masters] else font.masters[0].id
    ctx = E.CTX[mid]
    rows = []
    for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        name = E.cmap_names(font).get(ord(ch))
        if name not in p:
            continue
        X0, X1, lsb, rsb = p[name][mid]
        L = ctx.layer(name)
        cur_l, cur_r = X0, L.width - X1
        rows.append((ch, round(cur_l), round(lsb), round(cur_r), round(rsb)))
    print("char  DM-lsb  optical-lsb   DM-rsb  optical-rsb   (optical = equal white area, calibrated to n / H)")
    for r in rows:
        print("  %s   %5d   %5d        %5d   %5d" % r)
    import statistics
    dev = [abs(a - b) for _, a, b, c, d in rows for a, b in ((a, b), (c, d))]
    print("mean |DM - optical| per side:", round(statistics.mean(dev), 1), "units; max", max(dev))


def load(path):
    font = glyphsLib.GSFont(path)
    E.GLYPH.clear()
    E.GLYPH.update({g.name: g for g in font.glyphs})
    E.CTX.clear()
    E.PTS.clear()
    for m in font.masters:
        E.CTX[m.id] = E.Ctx(font, m)
    return font


# ---------------------------------------------------------------- fitting


FIT_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def fit_master(font, ctx):
    """Depth and inside-area weight that best reproduce DM Sans' own spacing in
    this master; the residuals are DM's inconsistencies."""
    global DEPTH
    cm = E.cmap_names(font)
    data = []
    for ch in FIT_CHARS:
        kind, (y0, y1) = zone(ctx, ord(ch))
        polys = flatten(ctx, cm[ord(ch)])
        data.append((ch, polys, y0, y1, ctx.layer(cm[ord(ch)]).width))
    best = None
    for d in (0.06, 0.08, 0.1, 0.12, 0.15, 0.18, 0.22):
        DEPTH = d
        meas = [(ch, side_areas(p, y0, y1), y1 - y0, W) for ch, p, y0, y1, W in data]
        nl = next(r for ch, r, h, W in meas if ch == "n")[0]
        Hl = next(r for ch, r, h, W in meas if ch == "H")[0]
        for w in (0.4, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8):
            dev = 0
            for ch, (X0, X1, aL, aR), h, W in meas:
                ref = nl if ch.islower() else Hl
                dev += abs(X0 - (ref - w * aL / h)) + abs((W - X1) - (ref - w * aR / h))
            if best is None or dev < best[0]:
                best = (dev, d, w)
    DEPTH = best[1]
    return best[1], best[2]


def ref_sidebearings(font, ctx):
    n_ = side_areas(flatten(ctx, "n"), 0, ctx.xh)
    h_ = side_areas(flatten(ctx, "H"), 0, ctx.cap)
    return n_[0], h_[0]


def spaced_name(g):
    """Unicode category source for a glyph that should be optically spaced."""
    name = g.name
    if any(t in name for t in (".tf", ".numr", ".dnom", "superior", "inferior", ".case", "comb", ".sups", ".subs")):
        return None
    if g.unicode:
        return int(g.unicode, 16)
    base = E.GLYPH.get(name.split(".")[0])
    if base is not None and base.unicode:
        return int(base.unicode, 16)
    return None


# ---------------------------------------------------------------- apply


def apply(font, tight, space_factor=None):
    """Re-space letters and figures; tighten punctuation/symbols by the same
    absolute amount (half); return per-glyph per-master x shift."""
    shifts = {}
    widths = {}
    for m in font.masters:
        ctx = E.CTX[m.id]
        depth, w = fit_master(font, ctx)
        nl, Hl = ref_sidebearings(font, ctx)
        cut = nl * (1 - tight)  # absolute reduction at the n stem
        for g in font.glyphs:
            L = g.layers[m.id]
            if not (L.paths or L.components):
                continue
            cp = spaced_name(g)
            kind, (y0, y1) = zone(ctx, cp) if cp else (None, (0, 0))
            X0X1 = None
            if kind:
                polys = flatten(ctx, g.name)
                r = side_areas(polys, y0, y1)
                if r:
                    X0, X1, aL, aR = r
                    h = y1 - y0
                    ref = (nl if kind == "lc" else Hl) * tight
                    lsb, rsb = ref - w * aL / h, ref - w * aR / h
                    shifts.setdefault(g.name, {})[m.id] = lsb - X0
                    widths.setdefault(g.name, {})[m.id] = lsb + (X1 - X0) + rsb
                    continue
            # everything else with ink: same absolute tightening, halved
            if g.name in ("space", "nbspace", "uni00A0"):
                continue
            cat = unicodedata.category(chr(cp))[0] if cp else ""
            if cat in ("P", "S", "N") and L.width > 0 and tight < 1:
                d = cut * 0.5
                shifts.setdefault(g.name, {})[m.id] = -d
                widths.setdefault(g.name, {})[m.id] = L.width - 2 * d
        sp = E.GLYPH.get("space")
        if sp is not None and tight < 1:
            f = space_factor if space_factor is not None else (1 - (1 - tight) * 0.5)
            widths.setdefault("space", {})[m.id] = sp.layers[m.id].width * f
            if "uni00A0" in E.GLYPH or "nbspace" in E.GLYPH:
                nb = "uni00A0" if "uni00A0" in E.GLYPH else "nbspace"
                widths.setdefault(nb, {})[m.id] = sp.layers[m.id].width * f

    # composites follow their base letter exactly (keeps ď ť ľ room for the
    # accent, and á à ä always space like a)
    def base_of(g):
        L = g.layers[font.masters[0].id]
        if L.components and not L.paths and tuple(L.components[0].transform)[:4] == (1, 0, 0, 1):
            return L.components[0].name
        return None

    for _ in range(4):  # resolve nested composites
        for g in font.glyphs:
            b = base_of(g)
            if not b or b not in widths:
                continue
            for m in font.masters:
                if m.id not in widths[b]:
                    continue
                old_bw = E.GLYPH[b].layers[m.id].width
                shifts.setdefault(g.name, {})[m.id] = shifts[b][m.id]
                widths.setdefault(g.name, {})[m.id] = g.layers[m.id].width + (widths[b][m.id] - old_bw)

    # apply: own outline shift; components compensate for their base's shift
    from glyphsLib.types import Point

    for g in font.glyphs:
        for m in font.masters:
            L = g.layers[m.id]
            dx = shifts.get(g.name, {}).get(m.id, 0.0)
            for p in L.paths:
                for n in p.nodes:
                    n.position = Point(n.position.x + dx, n.position.y)
            for a in L.anchors:
                a.position = Point(a.position.x + dx, a.position.y)
            for c in L.components:
                inner = shifts.get(c.name, {}).get(m.id, 0.0)
                tr = list(c.transform)
                # inner shift is applied through the component's own matrix
                tr[4] += dx - (tr[0] * inner)
                tr[5] += -(tr[1] * inner)
                c.transform = tr
            if g.name in widths and m.id in widths[g.name]:
                L.width = round(widths[g.name][m.id])
            elif dx:
                L.width = round(L.width + 2 * dx)
            # round outline coordinates
            for p in L.paths:
                for n in p.nodes:
                    n.position = Point(round(n.position.x), n.position.y)
    E.PTS.clear()
    return shifts


# ---------------------------------------------------------------- collisions

ROW = 8


def full_profile(ctx, name):
    import numpy as np

    polys = flatten(ctx, name)
    ys = np.arange(-400, 1400, ROW) + 0.5
    return scan_rows(polys, ys)


def kern_value(font, mid, lg, rg):
    k = font.kerning.get(mid, {})
    L, Rg = E.GLYPH[lg], E.GLYPH[rg]
    lgrp = "@MMK_L_" + L.rightKerningGroup if L.rightKerningGroup else None
    rgrp = "@MMK_R_" + Rg.leftKerningGroup if Rg.leftKerningGroup else None
    for a, b in ((lg, rg), (lg, rgrp), (lgrp, rg), (lgrp, rgrp)):
        if a and b and a in k and b in k[a]:
            return k[a][b]
    return 0


def collision_pass(font, names, min_gap_frac=0.12, fix=True):
    """Check every ordered pair in `names` in every master; where the closest
    approach (kerning included) is below min gap, add a glyph-pair kern."""
    import numpy as np

    report = []
    for m in font.masters:
        ctx = E.CTX[m.id]
        min_gap = max(8, ctx.stem_lc * min_gap_frac)
        prof = {n: full_profile(ctx, n) for n in names}
        widths = {n: E.GLYPH[n].layers[m.id].width for n in names}
        k = font.kerning.setdefault(m.id, {})
        Lm = np.array([prof[n][0] for n in names])  # glyph x rows
        accented = {n for n in names if (E.GLYPH[n].unicode and unicodedata.decomposition(chr(int(E.GLYPH[n].unicode, 16))) and
                                         not unicodedata.decomposition(chr(int(E.GLYPH[n].unicode, 16))).startswith("<"))}
        def script(n):
            cp = int(E.GLYPH[n].unicode, 16)
            if 0x0370 <= cp <= 0x03FF or 0x1F00 <= cp <= 0x1FFF:
                return "grek"
            if 0x0400 <= cp <= 0x052F:
                return "cyrl"
            return "latn" if unicodedata.category(chr(cp))[0] == "L" else "common"

        sc = {n: script(n) for n in names}
        for a in names:
            ra = prof[a][1]
            if not np.isfinite(ra).any():
                continue
            kv = np.array([kern_value(font, m.id, a, b) for b in names], dtype=float)
            D = widths[a] + kv[:, None] + Lm - ra[None, :]
            D[~np.isfinite(D)] = np.inf
            gaps = D.min(axis=1)
            for j in np.nonzero(gaps < min_gap)[0]:
                b = names[j]
                if a in accented and b in accented:
                    continue  # accent against accent (îî, ťï): not real text
                if "common" not in (sc[a], sc[b]) and sc[a] != sc[b]:
                    continue  # mixed scripts in one word: not real text
                gap = gaps[j]
                need = int(np.ceil(min_gap - gap))
                report.append((m.name, a, b, round(float(gap)), need))
                if fix:
                    k.setdefault(a, {})[b] = int(kv[j]) + need
    return report


def main():
    cmd = sys.argv[1]
    if cmd == "report":
        report(sys.argv[2])
        return
    if cmd == "guard":
        font = load(sys.argv[2])
        n = guard_from_json(font, sys.argv[3])
        print(f"guarded {n} pairs from compiled-font check")
        font.save(sys.argv[2])
        return
    if cmd == "apply":
        src, dst, tight = sys.argv[2], sys.argv[3], float(sys.argv[4])
        font = load(src)
        apply(font, tight)
        if len(sys.argv) > 5:
            n = kern_refit(font, sys.argv[5])
            print(f"kerning refit: {n} kerning entries adjusted (entry-master)")
        names = collision_names(font)
        rep = collision_pass(font, names)
        print(f"tightness {tight}: collision fixes {len(rep)} (pair-master)")
        worst = sorted(rep, key=lambda r: r[3])[:12]
        for r in worst:
            print("   ", r)
        font.save(dst)


def guard_from_json(font, path):
    """Second guard pass from compiled-font measurements: add the measured
    shortfall to the pair in every master, so it holds across the whole
    design space, not only at the masters."""
    import json

    needs = json.load(open(path))
    cm = E.cmap_names(font)
    n = 0
    for pair, need in needs.items():
        a, b = (cm.get(ord(c)) for c in pair)
        if not a or not b:
            continue
        for m in font.masters:
            k = font.kerning.setdefault(m.id, {})
            k.setdefault(a, {})[b] = int(kern_value(font, m.id, a, b)) + int(need)
        n += 1
    return n


# ---------------------------------------------------------------- kerning refit

KERN_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
              ".,:;'\"‘’“”-?!()/&")


def _pair_area(rr, ll, adv, zone_rows, depth):
    import numpy as np

    gap = adv + ll - rr
    ok = np.isfinite(gap) & zone_rows
    if ok.sum() < 3:
        return None, 0
    return float(np.minimum(np.maximum(gap[ok], 0), depth).sum()), int(ok.sum())


def kern_refit(font, dm_vf, max_change=40):
    """Keep DM Sans' kerning intent under the new spacing: each kerned core pair
    gets the same tightness relative to nn / HH as it had in DM Sans."""
    import os
    import statistics
    import sys as _s
    import tempfile

    import numpy as np
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    _s.path.insert(0, os.path.dirname(__file__))
    import collide as CO

    opsz_map = {0: 9, 100: 24, 200: 40}
    wght_map = {20: 100, 70: 300, 84: 400, 171: 1000}
    cm = E.cmap_names(font)
    chars = [c for c in KERN_CHARS if ord(c) in cm]
    ys = np.arange(-400, 1400, ROW) + 0.5
    changed = 0
    tmp = tempfile.mkdtemp()
    for m in font.masters:
        ctx = E.CTX[m.id]
        loc = {"opsz": opsz_map[m.axes[0]], "wght": wght_map[m.axes[1]]}
        path = os.path.join(tmp, "dm.ttf")
        instantiateVariableFont(TTFont(dm_vf), loc).save(path)
        dm = TTFont(path)
        dgs, dcm = dm.getGlyphSet(), dm.getBestCmap()
        hbf = hb.Font(hb.Face(hb.Blob.from_file_path(path)))

        def dm_adv(a, b):
            buf = hb.Buffer()
            buf.add_str(a + b)
            buf.guess_segment_properties()
            hb.shape(hbf, buf, {"liga": False})
            return buf.glyph_positions[0].x_advance if len(buf.glyph_positions) == 2 else None

        dprof = {c: CO.profile(CO.polylines(dgs, dcm[ord(c)]), ys) for c in chars if ord(c) in dcm}
        aprof = {c: full_profile(ctx, cm[ord(c)]) for c in chars}
        zl = (ys >= 0) & (ys <= ctx.xh)
        zu = (ys >= 0) & (ys <= ctx.cap)
        depth_l, depth_u = ctx.xh * 0.25, ctx.cap * 0.25

        def ref(prof, adv_fn, c):
            r, _ = _pair_area(prof[c][1], prof[c][0], adv_fn(c, c), zl if c.islower() else zu, depth_l if c.islower() else depth_u)
            return r

        dm_ref = {"l": ref(dprof, dm_adv, "n"), "u": ref(dprof, dm_adv, "H")}
        ae_adv0 = lambda a, b: E.GLYPH[cm[ord(a)]].layers[m.id].width + kern_value(font, m.id, cm[ord(a)], cm[ord(b)])  # noqa: E731
        ae_ref = {"l": ref(aprof, ae_adv0, "n"), "u": ref(aprof, ae_adv0, "H")}
        k = font.kerning.get(m.id, {})
        deltas = {}
        for a in chars:
            for b in chars:
                ga, gb = cm[ord(a)], cm[ord(b)]
                kv = kern_value(font, m.id, ga, gb)
                if kv == 0 or a not in dprof or b not in dprof:
                    continue
                lower = a.islower() and b.islower()
                zone_ = zl if lower else zu
                depth = depth_l if lower else depth_u
                dadv = dm_adv(a, b)
                if dadv is None:
                    continue
                d_area, _ = _pair_area(dprof[a][1], dprof[b][0], dadv, zone_, depth)
                a_area, rows = _pair_area(aprof[a][1], aprof[b][0], E.GLYPH[ga].layers[m.id].width + kv, zone_, depth)
                if d_area is None or a_area is None or rows < 3:
                    continue
                key = "l" if lower else "u"
                target = d_area / dm_ref[key] * ae_ref[key]
                delta = (target - a_area) / (rows * ROW)
                delta = max(-max_change, min(max_change, delta))
                # which kerning entry supplies this pair
                L_, R_ = E.GLYPH[ga], E.GLYPH[gb]
                lg = "@MMK_L_" + L_.rightKerningGroup if L_.rightKerningGroup else None
                rg = "@MMK_R_" + R_.leftKerningGroup if R_.leftKerningGroup else None
                for x, y in ((ga, gb), (ga, rg), (lg, gb), (lg, rg)):
                    if x and y and x in k and y in k[x]:
                        deltas.setdefault((x, y), []).append(delta)
                        break
        # glyph-specific pairs copied to accented forms (T+ạ from T+a) follow
        derived = {}
        for g in font.glyphs:
            L = g.layers[m.id]
            if L.components and not L.paths and tuple(L.components[0].transform)[:4] == (1, 0, 0, 1):
                b = L.components[0].name
                for _ in range(5):
                    Lb = E.GLYPH[b].layers[m.id]
                    if Lb.components and not Lb.paths and tuple(Lb.components[0].transform)[:4] == (1, 0, 0, 1):
                        b = Lb.components[0].name
                    else:
                        break
                derived.setdefault(b, []).append(g.name)
        for (x, y), ds in deltas.items():
            d = round(statistics.median(ds))
            if abs(d) < 3:
                continue
            k[x][y] = int(k[x][y] + d)
            changed += 1
            xs = [x] + ([] if x.startswith("@") else derived.get(x, []))
            ys_ = [y] + ([] if y.startswith("@") else derived.get(y, []))
            for xx in xs:
                for yy in ys_:
                    if (xx, yy) != (x, y) and xx in k and yy in k[xx]:
                        k[xx][yy] = int(k[xx][yy] + d)
    return changed


def collision_names(font):
    """Letters, figures, common punctuation and accented letters per script."""
    cm = E.cmap_names(font)
    chars = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
             ".,:;!?'\"()[]{}-–—/&*«»‘’“”"
             "àáâãäåçèéêëìíîïñòóôõöùúûüýÿąćęłńśźżčďěňřšťůžőűğışțđ"
             "ÀÁÂÄÇÈÉÊÌÍÎÏÑÒÓÔÖÙÚÛÜÝŁŚŹŻČŠŽ"
             "ạảấầẩẫậắằặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹơưƠƯ"
             "абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯіїєґІЇЄҐјљњћђџЈЉЊЋЂЏ"
             "αβγδεζηθικλμνξοπρσςτυφχψωάέήίόύώΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ")
    return [cm[ord(c)] for c in dict.fromkeys(chars) if ord(c) in cm]


if __name__ == "__main__":
    main()
