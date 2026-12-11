"""Check AE Sans source edits in every master. Exit code 1 on any failure.

Usage: python3 check_ae_sans.py <DMSans.glyphs> <AESans.glyphs>
"""
import math
import sys

import glyphsLib

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from make_ae_sans import CROSSBAR_GLYPHS, STRAIGHTEN, crossbar_bottoms, r_arm_end  # noqa: E402


def ux(font, layer, node):
    t = math.tan(math.radians(font.masters[layer.associatedMasterId].italicAngle or 0))
    return round(node.position.x - node.position.y * t)


def outline(layer):
    return [[(n.position.x, n.position.y, n.type) for n in p.nodes] for p in layer.paths]


def main(src_path, ae_path):
    src, ae = glyphsLib.GSFont(src_path), glyphsLib.GSFont(ae_path)
    fails = []

    for name, pi, ji, ei in STRAIGHTEN:
        for layer in ae.glyphs[name].layers:
            nodes = layer.paths[pi].nodes
            if name == "g.ss03":
                continue  # outline moved to g; checked below
            if abs(ux(ae, layer, nodes[ji]) - ux(ae, layer, nodes[ei])) > 1:
                fails.append(f"{name}/{layer.name}: edge {ji}-{ei} not vertical")

    for layer in ae.glyphs["y"].layers:
        nodes = layer.paths[0].nodes
        if len(nodes) != 9:
            fails.append(f"y/{layer.name}: notch node still present")

    for lg in ae.glyphs["g"].layers:
        p = lg.paths[0].nodes
        if abs(ux(ae, lg, p[4]) - ux(ae, lg, p[5])) > 1:
            fails.append(f"g/{lg.name}: top-right spur not vertical")
        old_g = src.glyphs["g"].layers[lg.layerId]
        if outline(ae.glyphs["g.ss03"].layers[lg.layerId]) != outline(old_g):
            fails.append(f"g.ss03/{lg.name}: not the original double-storey g")
    if ae.glyphs["g"].unicode != "0067" or ae.glyphs["gbreve"].layers[0].components[0].name != "g":
        fails.append("g unicode or accented g composites broken")

    # r arm end and t/f crossbars meet at the same thickness (25/75 split of the DM Sans difference)
    for m in ae.masters:
        t = math.tan(math.radians(m.italicAngle or 0))
        arm = r_arm_end(ae.glyphs["r"].layers[m.id], t)
        arm0 = r_arm_end(src.glyphs["r"].layers[m.id], t)
        bar0 = m.xHeight - {round(src.glyphs["t"].layers[m.id].paths[pi].nodes[ni].position.y)
                            for pi, ni in crossbar_bottoms(src.glyphs["t"].layers[m.id], m.xHeight)}.pop()
        want = bar0 + 0.25 * (arm0 - bar0)
        if abs(arm - want) > 1.01:
            fails.append(f"r/{m.name}: arm end {arm:.0f}, expected {want:.1f}")
        for name in CROSSBAR_GLYPHS:
            layer = ae.glyphs[name].layers[m.id]
            ys = {round(layer.paths[pi].nodes[ni].position.y) for pi, ni in crossbar_bottoms(layer, m.xHeight)}
            if len(ys) != 1 or abs((m.xHeight - ys.pop()) - want) > 1.01:
                fails.append(f"{name}/{m.name}: crossbar not {want:.1f}")

    changed = {n for n, *_ in STRAIGHTEN} | {"y", "g", "g.ss03"} | set(CROSSBAR_GLYPHS)
    # g.ss03 now holds the original double-storey g (checked above); g is the
    # narrowed single-storey design, so it is not compared with g.ss03.
    for g in ae.glyphs:
        if g.name in changed:
            continue
        for la in g.layers:
            if outline(la) != outline(src.glyphs[g.name].layers[la.layerId]):
                fails.append(f"{g.name}/{la.name}: changed unexpectedly")
                break

    if ae.familyName != "AE Sans":
        fails.append("family name not AE Sans")

    print("\n".join(fails) if fails else "all checks passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main(*sys.argv[1:3])
