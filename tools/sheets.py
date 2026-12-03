"""Write specimen configs: full character set per style, split into
redesigned / unchanged DM Sans / new (by script).

Usage: python3 sheets.py <outdir>
"""
import json
import os
import sys
import unicodedata

import glyphsLib
from fontTools.ttLib import TTFont

sys.path.insert(0, os.path.dirname(__file__))
from make_ae_sans import STRAIGHTEN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def script_of(cp):
    n = unicodedata.name(chr(cp), "")
    if 0x0400 <= cp <= 0x052F or 0x1C80 <= cp <= 0x1C8F or 0xA640 <= cp <= 0xA69F:
        return "Cyrillic"
    if 0x2C80 <= cp <= 0x2CFF or 0x03E2 <= cp <= 0x03EF:
        return "Coptic"
    if 0x0370 <= cp <= 0x03FF or 0x1F00 <= cp <= 0x1FFF:
        return "Greek"
    if (0x0250 <= cp <= 0x02FF or 0x1D00 <= cp <= 0x1DBF or 0xA700 <= cp <= 0xA71F or "MODIFIER" in n
            or 0x1DF00 <= cp <= 0x1DFFF or 0x10780 <= cp <= 0x107BF):
        return "Phonetic (IPA) and modifier letters"
    cat = unicodedata.category(chr(cp))
    if cat.startswith("L"):
        return "Latin"
    if cat.startswith("M"):
        return "Combining accents"
    return "Figures, punctuation, currency and symbols"


ORDER = ["Latin", "Cyrillic", "Greek", "Coptic", "Phonetic (IPA) and modifier letters", "Combining accents",
         "Figures, punctuation, currency and symbols"]


def classes(style):
    dm = f"{ROOT}/source/DMSans{'-Italic' if style == 'italic' else ''}[opsz,wght].ttf"
    ae = f"{ROOT}/build/AESans{'-Italic' if style == 'italic' else ''}[opsz,wght].ttf"
    src = f"{ROOT}/src/AESans{'-Italic' if style == 'italic' else ''}.glyphs"
    edited = {n for n, *_ in STRAIGHTEN} | {"y", "g", "g.ss03"}
    f = glyphsLib.GSFont(src)
    G = {g.name: g for g in f.glyphs}
    memo = {}

    def uses(n):
        if n not in memo:
            memo[n] = False
            memo[n] = n in edited or any(uses(c.name) for L in G[n].layers for c in L.components)
        return memo[n]

    old = set(TTFont(dm).getBestCmap())
    new_cmap = set(TTFont(ae).getBestCmap())
    uni = {int(g.unicode, 16): g.name for g in f.glyphs if g.unicode}
    changed = sorted(c for c in old if uses(uni[c]))
    same = sorted(c for c in old if not uses(uni[c]))
    new = sorted(new_cmap - old)
    return changed, same, new


def main(out):
    os.makedirs(out, exist_ok=True)
    for style in ("upright", "italic"):
        changed, same, new = classes(style)
        fam = "AE" if style == "upright" else "AEI"
        url = f"file://{ROOT}/build/AESans{'-Italic' if style == 'italic' else ''}[opsz,wght].ttf"
        fs = "italic" if style == "italic" else "normal"
        by = {}
        for c in new:
            by.setdefault(script_of(c), []).append(c)
        total = len(changed) + len(same) + len(new)
        label = "AE Sans" + (" Italic" if style == "italic" else "")
        sections = [
            dict(title=f"1. Redesigned from DM Sans (straight junctions, filled y, new g, and every accented form built on them)",
                 family=fam, style=fs, cps=changed, cell=50),
            dict(title="2. Unchanged from DM Sans", family=fam, style=fs, cps=same, cell=50),
        ]
        for i, sc in enumerate([s for s in ORDER if s in by]):
            sections.append(dict(title=f"3{chr(97 + i)}. New in AE Sans: {sc}", family=fam, style=fs, cps=by[sc], cell=50))
        cfg = dict(out=f"{out}/charset-{style}.png", width=1800, scale=1,
                   title=f"{label}: full character set ({total} characters: {len(changed) + len(same)} from DM Sans, {len(new)} new)",
                   subtitle="Regular weight, 14pt optical size. Dotted circles show where combining accents attach. Grey code = Unicode value.",
                   fonts=[dict(family=fam, url=url, style=fs)], sections=sections)
        json.dump(cfg, open(f"{out}/cfg-{style}.json", "w"))
        print(style, "redesigned", len(changed), "unchanged", len(same), "new", len(new), {k: len(v) for k, v in by.items()})


if __name__ == "__main__":
    main(sys.argv[1])
