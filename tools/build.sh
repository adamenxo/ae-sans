#!/usr/bin/env bash
# Full AE Sans build: DM Sans sources -> edited sources -> extended sources ->
# variable fonts -> static fonts, then checks.
set -euo pipefail
cd "$(dirname "$0")/.."
SRC=source/dm-sans

mkdir -p src/base build
python3 tools/make_ae_sans.py "$SRC/DMSans.glyphs" src/base/AESans.glyphs &
python3 tools/make_ae_sans.py "$SRC/DMSans-Italic.glyphs" src/base/AESans-Italic.glyphs &
wait
python3 tools/check_ae_sans.py "$SRC/DMSans.glyphs" src/base/AESans.glyphs
python3 tools/check_ae_sans.py "$SRC/DMSans-Italic.glyphs" src/base/AESans-Italic.glyphs

# No overshoot: round tops and bottoms sit exactly on their lines. Done on the
# DM Sans glyphs first, so everything built from them inherits it.
python3 tools/flatten.py apply src/base/AESans.glyphs src/base/AESans.glyphs 2>&1 | grep -v "^INFO\|^WARNING:" &
python3 tools/flatten.py apply src/base/AESans-Italic.glyphs src/base/AESans-Italic.glyphs 2>&1 | grep -v "^INFO\|^WARNING:" &
wait

python3 tools/extend.py src/base/AESans.glyphs src/AESans.glyphs src/new-upright.txt 2>&1 | grep -v "^INFO\|^WARNING:" &
python3 tools/extend.py src/base/AESans-Italic.glyphs src/AESans-Italic.glyphs src/new-italic.txt 2>&1 | grep -v "^INFO\|^WARNING:" &
wait

# Second overshoot pass over the full character set (new glyphs drawn from primitives)
python3 tools/flatten.py apply src/AESans.glyphs src/AESans.glyphs 2>&1 | grep -v "^INFO\|^WARNING:" &
python3 tools/flatten.py apply src/AESans-Italic.glyphs src/AESans-Italic.glyphs 2>&1 | grep -v "^INFO\|^WARNING:" &
wait

# Harmonised optical spacing (option C chosen: 72% of DM Sans' n sidebearing)
# plus collision guards for every pair that would come too close.
TIGHTNESS=0.72
python3 tools/spacing.py apply src/AESans.glyphs src/AESans.glyphs $TIGHTNESS "source/dm-sans/DMSans[opsz,wght].ttf" 2>&1 | grep -v "^INFO\|^WARNING:" | head -2 &
python3 tools/spacing.py apply src/AESans-Italic.glyphs src/AESans-Italic.glyphs $TIGHTNESS "source/dm-sans/DMSans-Italic[opsz,wght].ttf" 2>&1 | grep -v "^INFO\|^WARNING:" | head -2 &
wait

rm -rf build/*
FM="--filter DecomposeTransformedComponentsFilter --flatten-components"
fontmake -g src/AESans.glyphs -o variable --output-path "build/AESans[opsz,wght].ttf" $FM > build/fontmake-upright.log 2>&1 &
fontmake -g src/AESans-Italic.glyphs -o variable --output-path "build/AESans-Italic[opsz,wght].ttf" $FM > build/fontmake-italic.log 2>&1 &
wait
python3 tools/finish.py build

# Second guard pass: measure the compiled fonts (all statics + a grid of
# variable-font locations) and feed any too-close pair back into the sources.
for round in 1 2; do
  if python3 tools/collide.py --all build/needs.json build/static/*.ttf build/AESans*.ttf; then break; fi
  python3 tools/spacing.py guard src/AESans.glyphs build/needs.json 2>&1 | grep -v "^INFO\|^WARNING:" &
  python3 tools/spacing.py guard src/AESans-Italic.glyphs build/needs.json 2>&1 | grep -v "^INFO\|^WARNING:" &
  wait
  fontmake -g src/AESans.glyphs -o variable --output-path "build/AESans[opsz,wght].ttf" $FM > build/fontmake-upright.log 2>&1 &
  fontmake -g src/AESans-Italic.glyphs -o variable --output-path "build/AESans-Italic[opsz,wght].ttf" $FM > build/fontmake-italic.log 2>&1 &
  wait
  rm -rf build/static
  python3 tools/finish.py build
done
python3 tools/collide.py --all build/needs.json build/static/*.ttf build/AESans*.ttf
python3 tools/qa.py build/AESans*.ttf build/static/AESans-Regular.ttf build/static/AESans-BoldItalic.ttf build/static/AESans-ExtraBlack.ttf
python3 tools/check_overshoot.py --grid build/static/*.ttf build/AESans*.ttf || echo "overshoot check: features listed above are still off a line"
