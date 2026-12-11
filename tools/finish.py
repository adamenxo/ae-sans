"""Post-build: name the variable fonts, add STAT, cut static instances.

Usage: python3 finish.py <build_dir>
Expects <build_dir>/AESans[opsz,wght].ttf and AESans-Italic[opsz,wght].ttf.
Writes static fonts to <build_dir>/static/ with standard style names (AESans-Thin.ttf ...).
"""
import os
import sys

from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram
from fontTools.varLib.instancer import OverlapMode, instantiateVariableFont

WEIGHTS = [
    (100, "Thin"), (200, "ExtraLight"), (300, "Light"), (400, "Regular"), (500, "Medium"),
    (600, "SemiBold"), (700, "Bold"), (800, "ExtraBold"), (900, "Black"), (1000, "ExtraBlack"),
]
STATIC_OPSZ = 14
FAMILY = "AE Sans"
PS_FAMILY = "AESans"
VERSION = "Version 1.001"


def set_names(font, ids):
    name = font["name"]
    for nid, value in ids.items():
        name.removeNames(nameID=nid)
        if value is not None:
            name.setName(value, nid, 3, 1, 0x409)
    name.removeNames(platformID=1)  # Windows-platform names only (fontbakery mac-names)


def production_tables(font, win_ascent, win_descent):
    """Smart-dropout prep + gasp as in DM Sans, metrics that cover every glyph,
    and Unicode ranges that reflect the real coverage."""
    gasp = newTable("gasp")
    gasp.version = 1
    gasp.gaspRange = {0xFFFF: 0x000F}
    font["gasp"] = gasp
    prep = newTable("prep")
    prep.program = ttProgram.Program()
    prep.program.fromAssembly(["PUSHW[]", "511", "SCANCTRL[]", "PUSHB[]", "4", "SCANTYPE[]"])
    font["prep"] = prep
    os2 = font["OS/2"]
    os2.usWinAscent, os2.usWinDescent = win_ascent, win_descent
    os2.recalcUnicodeRanges(font)


def style_bits(font, weight, italic):
    os2, head = font["OS/2"], font["head"]
    bold = weight == 700
    regular = not italic and not bold  # every upright, non-bold member is its family's "Regular"
    sel = os2.fsSelection & ~0b1100001  # clear italic(0), bold(5), regular(6)
    sel |= 1 if italic else 0
    sel |= (1 << 5) if bold else 0
    sel |= (1 << 6) if regular else 0
    sel |= 1 << 7  # use typo metrics
    os2.fsSelection = sel
    os2.usWeightClass = weight
    head.macStyle = (1 if bold else 0) | (2 if italic else 0)
    if italic:
        font["post"].italicAngle = -10.0


def vf_finish(path, italic):
    font = TTFont(path)
    sub = "Italic" if italic else "Regular"
    set_names(font, {
        1: FAMILY, 2: sub, 3: f"{VERSION.split()[1]};NONE;{PS_FAMILY}-{sub}", 4: f"{FAMILY} {sub}",
        5: VERSION, 6: f"{PS_FAMILY}-{sub}", 16: None, 17: None,
        25: PS_FAMILY + ("Italic" if italic else ""),
    })
    style_bits(font, 400, italic)
    # named instances: one per weight at the default optical size
    fvar = font["fvar"]
    name = font["name"]
    template = fvar.instances[0]
    fvar.instances = []
    from fontTools.ttLib.tables._f_v_a_r import NamedInstance

    for w, label in WEIGHTS:
        inst = NamedInstance()
        style = label if not italic else ("Italic" if label == "Regular" else f"{label} Italic")
        inst.subfamilyNameID = name.addMultilingualName({"en": style}, font, mac=False)
        inst.postscriptNameID = name.addMultilingualName({"en": f"{PS_FAMILY}-{style.replace(' ', '')}"}, font, mac=False)
        inst.coordinates = {"opsz": STATIC_OPSZ, "wght": w}
        inst.flags = 0
        fvar.instances.append(inst)
    axes = [
        dict(tag="opsz", name="Optical size", values=[dict(value=v, name=f"{v}pt") for v in (9, 14, 18, 24, 36, 40)]),
        dict(tag="wght", name="Weight", values=[
            (dict(value=w, name=label, flags=2, linkedValue=700) if w == 400 else dict(value=w, name=label)) for w, label in WEIGHTS]),
        dict(tag="ital", name="Italic", values=[
            dict(value=1, name="Italic") if italic else dict(value=0, name="Roman", flags=2, linkedValue=1)]),
    ]
    buildStatTable(font, axes, elidedFallbackName="Regular", macNames=False)
    font["name"].removeUnusedNames(font)
    return font


def static(vf_path, out_dir, italic, win):
    for w, label in WEIGHTS:
        vf = TTFont(vf_path)
        f = instantiateVariableFont(vf, {"opsz": STATIC_OPSZ, "wght": w}, updateFontNames=False, overlap=OverlapMode.REMOVE)
        # Standard style names (Thin ... ExtraBlack, each with an Italic). Regular and
        # Bold share the legacy family "AE Sans" so the Bold and Italic buttons link
        # to the real fonts; every other weight is its own legacy family.
        if italic:
            style = "Italic" if label == "Regular" else f"{label} Italic"
        else:
            style = label
        bold = w == 700
        legacy_family = FAMILY if w in (400, 700) else f"{FAMILY} {label}"
        legacy_sub = {(False, False): "Regular", (False, True): "Italic",
                      (True, False): "Bold", (True, True): "Bold Italic"}[(bold, italic)]
        ps = f"{PS_FAMILY}-{style.replace(' ', '')}"
        set_names(f, {
            1: legacy_family, 2: legacy_sub, 3: f"{VERSION.split()[1]};NONE;{ps}", 4: f"{FAMILY} {style}", 5: VERSION, 6: ps,
            16: FAMILY, 17: style, 25: None,
        })
        style_bits(f, w, italic)
        if "STAT" in f:
            del f["STAT"]
        wv = dict(value=w, name=label)
        if w == 400:
            wv.update(flags=2, linkedValue=700)  # elidable: "AE Sans Italic", not "AE Sans Regular Italic"
        iv = dict(value=1, name="Italic") if italic else dict(value=0, name="Roman", flags=2, linkedValue=1)
        buildStatTable(f, [dict(tag="wght", name="Weight", values=[wv]), dict(tag="ital", name="Italic", values=[iv])],
                       elidedFallbackName="Regular", macNames=False)
        production_tables(f, *win)
        f["name"].removeUnusedNames(f)
        path = os.path.join(out_dir, f"{ps}.ttf")
        f.save(path)
        hint(path)


def hint(path):
    """Autohint a static font (crisper small text on Windows). ttfautohint
    writes its own gasp/prep; keep the result only if it succeeds."""
    import ttfautohint

    tmp = path + ".hinted"
    try:
        ttfautohint.ttfautohint(in_file=path, out_file=tmp, default_script="latn", fallback_script="latn",
                                hint_composites=True, no_info=True, windows_compatibility=True)
        os.replace(tmp, path)
        f = TTFont(path)
        f["head"].flags |= 1 << 3  # hinted fonts force integer ppem (fontbakery bad-flags)
        f.save(path)
    except Exception as e:  # leave unhinted rather than fail the build
        print("hinting failed for", path, e)
        if os.path.exists(tmp):
            os.remove(tmp)


def web_fonts(build):
    """WOFF2 versions of every font plus a ready-to-use stylesheet."""
    from fontTools.ttLib import TTFont as _T

    web = os.path.join(build, "web")
    os.makedirs(web, exist_ok=True)
    css = ["/* AE Sans: SIL Open Font License 1.1 */"]
    for name in sorted(os.listdir(build)):
        if name.endswith(".ttf"):
            f = _T(os.path.join(build, name))
            f.flavor = "woff2"
            out = name.replace(".ttf", ".woff2")
            f.save(os.path.join(web, out))
            style = "italic" if "Italic" in name else "normal"
            css.append(f"@font-face {{\n  font-family: 'AE Sans';\n  src: url('{out}') format('woff2');\n"
                       f"  font-weight: 100 1000;\n  font-style: {style};\n  font-display: swap;\n}}")
    sdir = os.path.join(build, "static")
    wsdir = os.path.join(web, "static")
    os.makedirs(wsdir, exist_ok=True)
    for name in sorted(os.listdir(sdir)):
        if not name.endswith(".ttf"):
            continue
        f = _T(os.path.join(sdir, name))
        f.flavor = "woff2"
        f.save(os.path.join(wsdir, name.replace(".ttf", ".woff2")))
    with open(os.path.join(web, "ae-sans.css"), "w") as fh:
        fh.write("\n".join(css) + "\n")


def family_extremes(paths):
    """Max ascent/descent over every glyph at every axis extreme, so Windows
    clips nothing (tall stacked Vietnamese capitals exceed DM Sans' 1012)."""
    hi, lo = 0, 0
    for p in paths:
        for opsz in (9, 14, 24, 40):
            for w in (100, 200, 300, 400, 500, 600, 700, 800, 900, 1000):
                f = instantiateVariableFont(TTFont(p), {"opsz": opsz, "wght": w})
                glyf = f["glyf"]
                for g in f.getGlyphOrder():
                    gl = glyf[g]
                    gl.recalcBounds(glyf)
                    if gl.numberOfContours:
                        hi, lo = max(hi, gl.yMax), min(lo, gl.yMin)
    return hi + 10, -lo + 10  # small margin for rounding between instances


def main(build):
    up = os.path.join(build, "AESans[opsz,wght].ttf")
    it = os.path.join(build, "AESans-Italic[opsz,wght].ttf")
    win = family_extremes([up, it])
    print("win ascent/descent", win)
    for path, ital in ((up, False), (it, True)):
        f = vf_finish(path, ital)
        production_tables(f, *win)
        f.save(path)
    out = os.path.join(build, "static")
    os.makedirs(out, exist_ok=True)
    static(up, out, False, win)
    static(it, out, True, win)
    web_fonts(build)
    print("static fonts:", len(os.listdir(out)))


if __name__ == "__main__":
    main(sys.argv[1])
