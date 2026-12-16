"""Builds the double-width (140 mm) fan-controller tray for MAIN BOARD REV H from the blank 70 mm tray of the
3D-printed 1U rack.
usage: python tray.py "Tray - Blank v2.2.stl" out.stl      (needs: pip install trimesh manifold3d shapely)

Two copies of the blank tray are joined side by side (the rack's middle part has no divider between its two
slots), the two inner side walls are removed and the floor is closed. Front plate, outer walls, all four latch
fingers and all four runner ribs keep the original geometry. Added: display window, encoder hole, printing
clearances against the rack frame, a floor extended to 72 mm with low side walls, four screw posts and a rear
rest for the main board.
Rev H has no front board: the 1.9" display module and the KY-040 encoder module sit behind the front plate on
their own and are wired to the main board with XH-to-Dupont cables.
- Display: slides in from the right between two rails behind the window (a groove at its top and bottom edge),
  pin header at the LEFT end (turned 180 degrees against rev G, so its Dupont plug clears the main board's
  DISPLAY connector). A 30 mm piece of 1.75 mm filament, dropped into a hole in the top rail, keeps it from
  sliding out; the rack's ceiling keeps the pin in.
- Encoder: the KY-040's M7 bushing goes through the front plate and is held by its nut, header pointing left.
  Fit the display first: the encoder body sits in the display's way in.
- Rear rest: a gap under the SHT40 tongue, so the sensor is free all round. The fan cables leave over the rear
  edge of the board like the module's Ethernet cable.
All dimensions in mm, in tray coordinates: x from the left edge of the front plate (seen from the front),
y from the front face backwards, z as in the original file (floor top = 6.0)."""
import sys
import numpy as np
import trimesh
from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union

PITCH = 70.0             # width of one tray slot
# ---- main board (gen/main_board.py): 134 x 59 mm, lying flat, connectors at the rear
MAIN_W, MAIN_L = 134.0, 59.0
MAIN_X0 = 3.0            # tray x of the board's left edge
MAIN_Y0 = 28.0           # tray y of the board's front edge (rev H v2: 15 mm further back than rev G, room for the
                         # display and encoder plugs and the cables between plate and board)
MAIN_Z = 9.0             # underside of the board (3 mm above the floor: room for the through-hole pins)
MAIN_HOLES = [(4.0, 55.0), (48.6, 5.0), (130.0, 5.0), (130.0, 55.0)]   # board coordinates (y from the rear edge)
REST = [(0.7, 66.0), (94.0, 103.5), (126.5, 139.3)]   # rear rest under the board edge (gaps: door header and the
                                                       # SHT40 tongue at tray x 82.3-92.7, module pins)
DEPTH = MAIN_Y0 + MAIN_L # total tray depth: 87 mm
WALL_Z = 14.0            # height of the side walls behind the original 18 mm

# ---- display: 1.9" ST7789 module, board 62 x 29 x 1.6 mm, glass 50 x 26 x 1 mm on the front, centred on the board,
# 8-pin header at one short end, 1.25 mm from the edge. Measured by the owner (rev G); lying on its side, pins LEFT.
DISP_X0, DISP_X1 = 4.25, 66.25        # tray x of the board's ends
DISP_Y0, DISP_T = 6.3, 1.6            # front face of the board; the glass in front of it ends 2.3 mm behind the plate,
                                      # so it slides past the bosses behind the plate's corner screw holes (to y 5.0)
DISP_Z0, DISP_Z1 = 9.25, 38.25        # bottom and top edge (2.5 mm higher than rev G: the Dupont plug on the
                                      # header has to clear the head of the front-left board screw)
GLASS = 1.0
# Window = the panel's active area (42.7 x 22.7 mm) + 0.8 mm each side, placed from a photo of the first print: the
# old window (whole glass + 0.4 mm) showed the module's blue board and pin labels at its left-hand side.
WIN_W, WIN_H = 44.3, 24.3
WIN_C = (35.45, 24.1)                 # window centre (x, z)
BEVEL = 0.8                           # small: the plate's screw holes are 2.3 mm from the window's corners
RAIL_X1 = 72.0                        # the rails end here; the display slides in from the right
GROOVE = 0.15                         # clearance each side of the board in the rail grooves
PIN = (67.4, 7.1, 2.0)                # stop pin hole (x, y centre, side) for 1.75 mm filament, 0.2 mm from the board's
                                      # end, so the display cannot shift sideways behind the smaller window
# ---- the blank tray's four screw holes in the corners of the front plate are filled (not used)
PLATE_HOLES = [(5.6, 34.45), (64.4, 34.45), (75.59, 34.45), (134.39, 34.45)]
# ---- strain relief for the fan cables behind the board: the floor runs on behind the rear-left corner and carries
# two bridges for cable ties (a 4 x 3 mm tunnel along x under a 2 mm bar; the cables lie on the bar)
TIE_SHELF = (2.0, 44.0, 14.0)         # x from, x to, depth behind the board
TIES = [(9.0, 19.0), (25.0, 35.0)]    # x extents of the two bridges
# ---- encoder: KY-040, M7 x 0.75 bushing through the plate, held by its nut
ENC_XZ = (98.0, 20.5)
ENC_HOLE = 7.8

PLATE_T = 3.0
# ---- FDM allowances (Prusa XL, 0.4 mm nozzle, PETG or PLA). The tray prints FRONT PLATE DOWN.
# The rack's own trays are drawn line-to-line with the frame (no clearance at the front plate and between floor
# and ceiling). That is kept as a light press fit on two narrow crush ribs only; everything else gets clearance.

PILOT_H = 2.9                         # M3 pilot hole printed lying (main-board posts): comes out about 2.6-2.7
SLOT = {0: 0.0, 1: 0.15, 2: 0.35, 3: 0.35}   # +/- mm the post pilots are stretched along x: the board holes span
                                      # 126 mm and PETG shrinks 0.2-0.4 %, more than a 3.2 mm hole forgives
PLATE_TRIM_X, PLATE_TRIM_Z = 0.2, 0.15   # front plate against the frame opening (140.0 x 37.45), per edge
TOP_TRIM = 0.2                        # wall tops against the frame ceiling
CRUSH = 0.3                           # crush ribs on the wall tops: 0.1 mm interference, 1 mm wide, file to fit
RAIL_TRIM = 0.15                      # runner ribs and top tabs, per side (0.25 -> 0.4 mm in their grooves)
RAIL_TRIM_Z = 0.15                    # ... and in height (0.1 -> 0.25 mm)


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0))
    b.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return b


def cyl_z(x, y, z0, z1, r):
    c = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=72)
    c.apply_translation((x, y, (z0 + z1) / 2))
    return c


def cyl_y(x, z, y0, y1, r):
    c = trimesh.creation.cylinder(radius=r, height=y1 - y0, sections=72)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    c.apply_translation((x, (y0 + y1) / 2, z))
    return c


def U(parts):
    return trimesh.boolean.union(parts, engine='manifold')


def D(a, parts):
    return trimesh.boolean.difference([a] + parts, engine='manifold')


def intervals(mesh, z):
    """x extents of the solid along the line y = 10, height z (features wider than 20 mm are skipped)"""
    sec = mesh.section(plane_origin=(0, 10.0, 0), plane_normal=(0, 1, 0))
    area = unary_union([Polygon([(v[0], v[2]) for v in loop]).buffer(0) for loop in sec.discrete])
    hit = area.intersection(sbox(-10, z - 0.01, 1000, z + 0.01))
    out = sorted((g.bounds[0], g.bounds[2]) for g in getattr(hit, 'geoms', [hit]) if not g.is_empty)
    return [(a, b) for a, b in out if b - a < 20]


def hull(pts):
    return trimesh.convex.convex_hull(np.array(pts, dtype=float))


def display_rails(top):
    """Two rails behind the window that hold the display board by its long edges, open at the right-hand end.
    Printed front plate down, so every face that looks back at the plate (towards -y) is sloped at 45 degrees."""
    yf, yb = DISP_Y0 - GROOVE, DISP_Y0 + DISP_T + GROOVE        # groove: front and back face
    gz0, gz1 = DISP_Z0 - 0.25, DISP_Z1 + 0.2                    # groove bottom, groove roof (roof 0.8 mm thick)
    x0, x1 = 2.0, RAIL_X1                                        # from the left wall
    lip = 2.0                                                    # depth of the back lips
    zg = DISP_Z0 + 1.5                                          # bottom edge of the glass
    zgt = DISP_Z1 - 1.5                                         # top edge of the glass
    parts = [
        # bottom rail: front lip (in front of the board's 1.5 mm margin under the glass), groove floor, back lip
        box(x0, x1, PLATE_T - 0.1, yf, 5.9, zg - 0.5),
        box(x0, x1, PLATE_T - 0.1, yb, 5.9, gz0),
        hull([(x, y, z) for x in (x0, x1) for y, z in ((yb, 5.9), (yb, gz0), (yb + lip, 5.9), (yb + lip, gz0 + lip))]),
        # top rail: front lip, roof over the groove, back lip
        box(x0, x1, PLATE_T - 0.1, yf, zgt + 0.5, top),
        box(x0, x1, PLATE_T - 0.1, yb, gz1, top),
        hull([(x, y, z) for x in (x0, x1) for y, z in ((yb, gz1), (yb, top), (yb + lip, top), (yb + lip, gz1 - lip))]),
        # end stop at the left
        box(x0, DISP_X0 - 0.3, PLATE_T - 0.1, yb + lip, 5.9, 31.0),     # below the plate's corner screw hole
    ]
    return parts


def strain_relief():
    xa, xb, d = TIE_SHELF
    y0, y1 = DEPTH - 0.5, DEPTH + d
    parts = [box(xa, xb, y0, y1, 4.0, 6.0)]                       # floor behind the board, same 2 mm as the floor
    for ta, tb in TIES:
        yb0, yb1 = DEPTH + 4.0, DEPTH + 11.0                      # bridge block: 7 mm deep, top at z 11
        blk = hull([(x, y, z) for x in (ta, tb) for y, z in ((yb0 - 5.0, 5.9), (yb0, 11.0), (yb1, 11.0), (yb1, 5.9))])
        tunnel = box(ta - 1, tb + 1, yb0 + 1.5, yb0 + 5.5, 5.95, 9.0)   # 4 mm (y) x 3 mm (z), runs along x
        parts.append(D(blk, [tunnel]))
    return parts


def build(src):
    left = trimesh.load(src, force='mesh')
    x0 = left.bounds[0][0]
    left.apply_translation((-x0, 0, 0))
    # the second copy overlaps the first by 0.01 mm so that the two front plates fuse into one solid
    right = left.copy(); right.apply_translation((PITCH - 0.01, 0, 0))
    # join the two trays: close the gap in the floor, drop the inner walls
    blank = U([left, right, box(PITCH - 0.7, PITCH + 0.7, 2.9, 18.0, 4.0, 6.0)])
    blank = D(blank, [box(PITCH - 2.1, PITCH + 2.1, PLATE_T, 18.1, 6.0, 40.0)])

    # ---- longer floor: extrude the cross-section (floor, runner ribs, lower part of the outer walls)
    # cut behind the blank tray's floor lettering (it ends at y = 17.0), or the letters get extruded into stripes
    sec = blank.section(plane_origin=(0, 17.5, 0), plane_normal=(0, 1, 0))
    polys = [Polygon([(v[0], v[2]) for v in loop]).buffer(0) for loop in sec.discrete]   # the section has no holes
    prof = unary_union(polys).intersection(sbox(-1, 0, 2 * PITCH + 1, WALL_Z))
    add = []
    for g in getattr(prof, 'geoms', [prof]):
        e = trimesh.creation.extrude_polygon(g, DEPTH - 16.0)          # (x, z, along)
        e.apply_transform(np.array([[1, 0, 0, 0], [0, 0, 1, 16.0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
        if e.volume < 0:
            e.invert()
        add.append(e)
    # ---- main board: four screw posts and a rest under the rear edge
    posts = [(MAIN_X0 + bx, DEPTH - by) for bx, by in MAIN_HOLES]
    # printed front plate down, posts and rest stick out of a vertical wall: each gets a 45 degree underside
    for x, y in posts:
        c = cyl_z(x, y, 5.9, MAIN_Z, 3.5)
        tip = cyl_z(x, y - 3.5 * 2 ** 0.5 + 0.3, 5.9, MAIN_Z, 0.3)
        add.append(trimesh.convex.convex_hull(np.vstack([c.vertices, tip.vertices])))
    h = MAIN_Z - 5.9
    for xa, xb in REST:
        add.append(box(xa, xb, DEPTH - 2.0, DEPTH, 5.9, MAIN_Z))
        add.append(trimesh.convex.convex_hull(np.array(
            [(x, y, z) for x in (xa, xb) for y, z in ((DEPTH - 2.0, 5.9), (DEPTH - 2.0, MAIN_Z), (DEPTH - 2.0 - h, 5.9))])))
    body = U([blank] + add)

    cut = []
    for i, (x, y) in enumerate(posts):
        e = SLOT[i]
        ends = [cyl_z(x + d, y, 4.6, MAIN_Z + 1, PILOT_H / 2) for d in ((-e, e) if e else (0,))]
        cut.append(trimesh.convex.convex_hull(np.vstack([c.vertices for c in ends])))
    # display window with a bevel on the outside
    wx, wz = WIN_C
    a, b = WIN_W / 2, WIN_H / 2
    cut.append(box(wx - a, wx + a, -1, PLATE_T + 0.01, wz - b, wz + b))
    pts = [(wx + sx * (a + BEVEL + 0.5), -0.5, wz + sz * (b + BEVEL + 0.5)) for sx in (-1, 1) for sz in (-1, 1)] + \
          [(wx + sx * a, BEVEL, wz + sz * b) for sx in (-1, 1) for sz in (-1, 1)]
    cut.append(trimesh.convex.convex_hull(np.array(pts)))
    # encoder bushing
    cut.append(cyl_y(ENC_XZ[0], ENC_XZ[1], -1, PLATE_T + 1, ENC_HOLE / 2))

    # ---- clearances against the rack frame
    W = 2 * PITCH - 0.01
    zt, zb = blank.bounds[1][2], blank.bounds[0][2]
    for xa, xb in ((-1, PLATE_TRIM_X), (W - PLATE_TRIM_X, W + 1)):            # plate ends
        cut.append(box(xa, xb, -1, PLATE_T, zb - 1, zt + 1))
    cut.append(box(-1, W + 1, -1, PLATE_T, zt - PLATE_TRIM_Z, zt + 1))        # plate top and bottom edge
    cut.append(box(-1, W + 1, -1, PLATE_T, zb - 1, zb + PLATE_TRIM_Z))
    ceil = zt - 1.0                                                          # frame ceiling = wall tops (39.45)
    tabs = intervals(blank, ceil + 0.5)                # top tabs running in ceiling notches
    ribs = intervals(blank, 3.6)                       # runner ribs running in floor grooves
    edges = [-1.0] + [v for ta, tb in tabs for v in (ta + RAIL_TRIM, tb - RAIL_TRIM)] + [W + 1.0]
    for xa, xb in zip(edges[0::2], edges[1::2]):                             # everything between the tabs
        cut.append(box(xa, xb, PLATE_T, 18.2, ceil - TOP_TRIM, zt + 1))
    for ra, rb in ribs:
        for xa, xb in ((ra - 0.05, ra + RAIL_TRIM), (rb - RAIL_TRIM, rb + 0.05)):
            cut.append(box(xa, xb, PLATE_T, DEPTH + 1, 2.9, 3.999))
    cut.append(box(-1, W + 1, PLATE_T, DEPTH + 1, 2.9, zb + 0.1 + RAIL_TRIM_Z))           # rib undersides
    cut.append(box(-1, W + 1, PLATE_T, 18.2, zt - 0.1 - RAIL_TRIM_Z, zt + 1))             # tab tops

    # the blank tray's raised "Tray Blank" lettering on the floor (0.2 mm high), once per copy
    for k in (0, 1):
        cut.append(box(25.5 + k * PITCH, 44.5 + k * PITCH, PLATE_T + 0.5, 17.6, 6.0, 6.6))

    out = D(body, cut)
    crush = [box(xc - 0.5, xc + 0.5, PLATE_T + 1.0, 17.0, ceil - TOP_TRIM - 0.3, ceil - TOP_TRIM + CRUSH)
             for xc in (1.35, W - 1.35)]
    out = U([out] + crush + display_rails(ceil - TOP_TRIM) + strain_relief()
            + [cyl_y(x, z, 0.0, 5.0, 1.85) for x, z in PLATE_HOLES])
    out = D(out, [box(PIN[0] - PIN[2] / 2, PIN[0] + PIN[2] / 2, PIN[1] - PIN[2] / 2, PIN[1] + PIN[2] / 2,
                      DISP_Z0 - 0.4, 50)])
    out.apply_translation((x0, 0, 0))
    return out, dict(posts=posts, tabs=tabs, ribs=ribs, window=(wx - a, wx + a, wz - b, wz + b),
                     encoder=ENC_XZ, x0=x0)


if __name__ == '__main__':
    m, info = build(sys.argv[1])
    m.export(sys.argv[2])
    print('watertight', m.is_watertight, 'volume %.0f mm3' % m.volume, 'size', np.round(m.extents, 2), 'bodies', m.body_count)
    for k, v in info.items():
        print(k, np.round(np.array(v), 2).tolist())
