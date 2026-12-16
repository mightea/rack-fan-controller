"""Two-colour front (tray rev H): cuts a 0.5 mm deep inlay (a bar below the display, a ring round the knob, lettering) into the front face of the
tray and writes the tray body and the inlay as two STLs in the same coordinates.
usage: python bezel.py "Tray - Fan Controller (double width).stl" body.stl inlay.stl [preview.png]
In PrusaSlicer: import both files together and answer "Yes" to "load as a single object with multiple parts",
then give the inlay part the second extruder. Printed front plate down, 0.5 mm = the first three layers
(0.2 + 0.15 + 0.15); nothing thinner than 0.8 mm, so a 0.4 mm nozzle draws every stroke with two lines."""
import sys
import numpy as np
import trimesh
from shapely.geometry import Polygon, box as sbox, Point
from shapely.ops import unary_union
from shapely import affinity
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

X0 = 500.05                           # x of the tray's left edge in the rack's coordinates
DEPTH = 0.5                           # inlay depth
WIN = (13.3, 57.6, 11.95, 36.25)   # display window (x0, x1, z0, z1), from tray.py (rev H v2: active area + 0.8 mm)
BEVEL = 1.3                           # the window's bevel reaches this far outside it on the front face
ENC = (98.0, 20.5)                    # encoder shaft
FONT = FontProperties(family='DejaVu Sans', weight='bold')


def text(s, cap, x, z, anchor='l'):
    """outline of a string, cap height in mm, lower-left (or centre, or right end) of the baseline at (x, z)"""
    tp = TextPath((0, 0), s, size=100, prop=FONT)
    polys = [Polygon(p).buffer(0) for p in tp.to_polygons() if len(p) > 3]
    polys.sort(key=lambda p: -p.area)
    shape = None
    for p in polys:                                         # even-odd: holes of letters like A, O, R
        shape = p if shape is None else (shape.difference(p) if shape.contains(p.representative_point()) else shape.union(p))
    h = TextPath((0, 0), 'H', size=100, prop=FONT).get_extents().height
    shape = affinity.scale(shape, cap / h, cap / h, origin=(0, 0))
    w = shape.bounds[2]
    dx = {'l': -shape.bounds[0], 'c': -(shape.bounds[0] + w) / 2, 'r': -w}[anchor]
    return affinity.translate(shape, x + dx, z)


def design():
    parts = []
    # a bar below the display (rev H: the window sits 2.5 mm higher, so there is no room for the bar above it any more)
    for z in (WIN[2] - BEVEL - 1.5,):
        parts.append(sbox(WIN[0] - 2.0, z, WIN[1] + 2.0, z + 1.2).buffer(0.3, join_style=1).buffer(-0.3 + 1e-9))
    # ring round the knob (the encoder only steps through menus, so no scale)
    parts.append(Point(ENC).buffer(11.9, 96).difference(Point(ENC).buffer(10.7, 96)))
    # lettering right of the knob, clear of the screw hole in the top right corner
    parts.append(text('RACK', 6.0, 113.4, 22.0, 'l'))           # both words start at the left end of the rule
    parts.append(text('FANS', 6.0, 113.4, 13.0, 'l'))
    parts.append(sbox(113.4, 9.8, 138.1, 10.8))               # rule under the lettering
    return unary_union(parts)


def build(src):
    tray = trimesh.load(src, force='mesh'); tray.apply_translation((-X0, 0, 0))
    shape = design()
    solids = []
    for g in getattr(shape, 'geoms', [shape]):
        e = trimesh.creation.extrude_polygon(g, DEPTH)                                    # (x, z, depth)
        e.apply_transform(np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
        if e.volume < 0:
            e.invert()
        solids.append(e)
    inlay = trimesh.boolean.union(solids, engine='manifold')
    inside = trimesh.boolean.intersection([tray, inlay], engine='manifold')
    assert abs(inside.volume - inlay.volume) < 0.01, 'the inlay leaves the front plate somewhere'
    body = trimesh.boolean.difference([tray, inlay], engine='manifold')
    for m in (body, inlay):
        m.apply_translation((X0, 0, 0))
    return body, inlay, shape


if __name__ == '__main__':
    body, inlay, shape = build(sys.argv[1])
    body.export(sys.argv[2]); inlay.export(sys.argv[3])
    print('body watertight', body.is_watertight, 'bodies', body.body_count, '| inlay watertight', inlay.is_watertight,
          'pieces', inlay.body_count, 'volume %.0f mm3' % inlay.volume)
    thin = shape.buffer(-0.39).buffer(0.39)
    print('area lost by a 0.78 mm opening: %.1f %% (strokes thinner than 0.8 mm)' % (100 * (1 - thin.area / shape.area)))
    if len(sys.argv) > 4:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle, Circle
        fig, ax = plt.subplots(figsize=(15, 4.4))
        ax.add_patch(Rectangle((0.2, 3.15), 139.59, 37.15, color='#1a1a1a'))
        ax.add_patch(Rectangle((WIN[0] - BEVEL, WIN[2] - BEVEL), WIN[1] - WIN[0] + 2 * BEVEL, WIN[3] - WIN[2] + 2 * BEVEL, color='#2a2a2a'))
        ax.add_patch(Rectangle((WIN[0], WIN[2]), WIN[1] - WIN[0], WIN[3] - WIN[2], color='#0b2a4a'))
        for g in getattr(shape, 'geoms', [shape]):
            ax.fill(*g.exterior.xy, color='#ff7a1a', lw=0)
            for h in g.interiors:
                ax.fill(*h.xy, color='#1a1a1a', lw=0)
        ax.add_patch(Circle(ENC, 8.5, color='#111')); ax.add_patch(Circle(ENC, 7.6, color='#2b2b2b'))
        ax.set_xlim(-2, 142); ax.set_ylim(1, 42.5); ax.set_aspect('equal'); ax.axis('off')
        plt.tight_layout(); plt.savefig(sys.argv[4], dpi=110, facecolor='#d8d8d8')
