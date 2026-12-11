# AE Sans

A free, open-source sans-serif by Adam Enzo, based on [DM Sans](https://github.com/googlefonts/dm-fonts).

![AE Sans overview](specimens/overview.png)

- **Redesigned letters:** straight stem junctions (a b d m n p q r u), a squared t, a filled y, a narrower single-storey g, a straight-stemmed G, and an r whose arm end matches the t and f crossbars in thickness.
- **Exact alignment, no overshoot:** round letters (o, e, g, O, S, 0 and the rest) stop exactly on the baseline, x-height, cap height, ascender and descender, the same as flat letters like x, H and p.
- **Harmonised, tight spacing:** optical spacing at 72% of DM Sans' sidebearings, with collision guards checked at every weight and size.
- **1,840 characters:** Latin (including Vietnamese, African, Pinyin), Cyrillic (Russian to Central Asian, Bulgarian and Serbian local forms, cursive italics), Greek (monotonic and polytonic), IPA and phonetics, core Coptic, currencies, fractions, superscripts and symbols.
- **20 styles:** Thin (100) to ExtraBlack (1000), each with a true italic, plus variable fonts with weight (100–1000) and optical size (9–40pt) axes.

## Install on your computer

Install **either** the static fonts **or** the variable fonts, not both, or apps will list AE Sans twice.

- `fonts/static/`: 20 files, Thin (100) to ExtraBlack (1000), each with an Italic. Best for Photoshop, Word and most desktop apps; they are hinted for crisp small text on Windows. In apps with a single font list, such as Word, Regular and Bold appear together as "AE Sans" (Bold is its Bold button) and the other weights appear as "AE Sans Thin", "AE Sans Light" and so on.
- `fonts/variable/`: 2 files with every weight and optical size. Best for design tools that support variable fonts.

In Photoshop, choose the real italic from the style menu (for example "Bold Italic") rather than the faux-italic button.

## Use on a website

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/adamenxo/ae-sans@main/fonts/web/ae-sans.css">
```

```css
body { font-family: 'AE Sans', sans-serif; }
```

Any weight from 100 to 1000 works, plus `font-style: italic`.

## OpenType features

| Feature | What it does |
|---|---|
| `ss01`–`ss10` | DM Sans' stylistic sets (for example `ss03` restores the double-storey g, `ss02` the single-storey a) |
| `locl` | Bulgarian forms (all styles) and Serbian/Macedonian italic forms, when text is tagged with that language |
| `frac`, `numr`, `dnom` | Fractions (any digits, for example 57/89) |
| `sups`, `subs`, `sinf` | Superscript and subscript figures |
| `case` | Accents shaped for capitals |
| `tnum`, `pnum`, `zero` | Tabular, proportional and slashed-zero figures |

## Rebuild from source

`source/` holds the editable AE Sans sources (Glyphs format) and the DM Sans originals they are generated from. `tools/build.sh` regenerates everything: the letter edits, overshoot removal, new characters, spacing, kerning refit, collision guards, variable and static fonts, hinting, web fonts and the quality checks.

```bash
pip install -r requirements.txt
```

```bash
bash tools/build.sh
```

Output goes to `build/`.

## Licence

AE Sans is licensed under the [SIL Open Font License 1.1](OFL.txt). You can use, modify and share it freely, including for commercial work. If you distribute the fonts, include `OFL.txt` and keep them free: the fonts may not be sold on their own.

Copyright 2026 Adam Enzo (AE Sans). Copyright 2014 The DM Sans Project Authors. DM Sans was designed by Colophon Foundry and Jonny Pinhorn.
