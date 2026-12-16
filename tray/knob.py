"""Knob for the EC11 encoder (6 mm shaft with a flat, "D shaft"), in two colours: body and a ring on top.
usage: python knob.py body.stl ring.stl
Printed top face down (ring in the first three layers), no supports. z = 0 is the top face.
Sizes for a Prusa XL with a 0.4 mm nozzle: the bore is 0.4 mm over the shaft (0.15 was too tight in PETG)."""
import sys
import numpy as np
import trimesh
from shapely.geometry import Point, box as sbox
from shapely.ops import unary_union

D, H = 17.0, 15.5            # outer diameter, height (sits 1 mm above the front plate, shaft tip 14 mm out)
TOP = 2.0                    # solid top
SHAFT, FLAT = 6.0, 4.5       # shaft diameter, thickness across the flat
FIT = 0.4                    # added to the bore diameter (and to the flat); 0.15 was too tight in PETG (Dec 2026)
D_LEN = 6.5                  # length of the D section at the shaft tip; below it the bore is round
NUT_D, NUT_H = 12.6, 4.5     # pocket over the bushing nut (10 mm across flats = 11.5 across corners) and washer
FLUTES, FLUTE_R = 24, 0.55
CHAMFER = 0.8
INLAY = 0.5


def ext(poly, z0, z1):
    m = trimesh.creation.extrude_polygon(poly, z1 - z0); m.apply_translation((0, 0, z0)); return m


def build():
    r = D / 2
    outline = Point(0, 0).buffer(r, 96)
    grooves = unary_union([Point(r * np.cos(a), r * np.sin(a)).buffer(FLUTE_R, 12)
                           for a in np.linspace(0, 2 * np.pi, FLUTES, endpoint=False) + np.pi / FLUTES])
    body = ext(outline.difference(grooves), 0, H)
    # chamfer on the top edge (the edge on the bed): keep what lies inside a cone
    cone = trimesh.convex.convex_hull(np.array(
        [(rr * np.cos(a), rr * np.sin(a), z) for a in np.linspace(0, 2 * np.pi, 96, endpoint=False)
         for rr, z in ((r - CHAMFER, 0), (r + 1, CHAMFER + 1), (r + 1, H))]))
    body = trimesh.boolean.intersection([body, cone], engine='manifold')
    rb = (SHAFT + FIT) / 2
    dshape = Point(0, 0).buffer(rb, 64).intersection(sbox(-10, -10, 10, FLAT + FIT / 2 - SHAFT / 2))   # flat at +y
    cuts = [ext(dshape, TOP, TOP + D_LEN + 0.01), ext(Point(0, 0).buffer(rb + 0.15, 64), TOP + D_LEN, H + 1),
            ext(Point(0, 0).buffer(NUT_D / 2, 64), H - NUT_H, H + 1)]
    body = trimesh.boolean.difference([body] + cuts, engine='manifold')
    # accent: a ring on the top face (the encoder turns endlessly, so a pointer would mean nothing)
    ring = Point(0, 0).buffer(6.2, 96).difference(Point(0, 0).buffer(5.0, 96))
    pointer = trimesh.boolean.intersection([body, ext(ring, -1, INLAY)], engine='manifold')
    body = trimesh.boolean.difference([body, pointer], engine='manifold')
    body = max(body.split(only_watertight=False), key=lambda m: m.volume)      # drops a zero-volume sliver at the chamfer
    return body, pointer


if __name__ == '__main__':
    body, pointer = build()
    body.export(sys.argv[1]); pointer.export(sys.argv[2])
    print('body watertight', body.is_watertight, 'bodies', body.body_count, 'size', np.round(body.extents, 2),
          '| ring watertight', pointer.is_watertight, 'pieces', pointer.body_count, 'volume %.1f mm3' % pointer.volume)
    print('wall round the bore %.2f mm, round the nut pocket %.2f mm' % ((D - SHAFT - FIT) / 2, (D - NUT_D) / 2 - FLUTE_R))
