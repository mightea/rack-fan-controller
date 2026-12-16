"""Fit check + preview (rev H): puts simple blocks for the boards and their tall parts into the tray, tests them for
collisions with the tray and with each other, and (optionally) tests the tray in the rack's middle part.
usage: python fit_check.py tray.stl preview.png [blank_tray.stl middle_part.stl]"""
import sys, itertools
import numpy as np, trimesh
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

tray = trimesh.load(sys.argv[1], force='mesh')
assert tray.is_volume, 'the tray STL is not a closed solid'
x0 = tray.bounds[0][0] - 0.2          # the front plate is trimmed by 0.2 mm at each end
tray.apply_translation((-x0, 0, 0))
D, MX, MZ = 87.0, 3.0, 10.6           # tray depth, main board x offset, top of main board


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0))
    b.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return b


def U_(parts):
    return trimesh.boolean.union(parts, engine='manifold')


def main(bx0, bx1, by0, by1, h, h0=0.0):     # block on the main board, board coordinates, heights above its top
    return box(MX + bx0, MX + bx1, D - by1, D - by0, MZ + min(h, h0), MZ + max(h, h0))


# Rev H. Heights of the hand-soldered parts are typical catalogue values, including the mated plugs.
P = {  # name: (mesh, colour)
    'main board':        (box(MX, MX + 134, D - 59, D, 9.0, MZ), '#2e7d32'),
    'fan headers + plugs': (main(1.5, 29.2, 2.0, 19.0, 13.0), '#9e9e9e'),
    '12 V jack':         (main(54.75, 63.75, 0, 14.5, 11.0), '#424242'),
    'door plug':         (main(67.5, 75.0, 1.4, 7.6, 10.0), '#eeeeee'),
    'module sockets':    (main(101.8, 122.2, 5.2, 56.1, 8.5), '#263238'),
    # ESP32-S3-ETH module plugged into 8.5 mm female headers, jack end 14.8 mm behind the board
    'module board':      (main(101.5, 122.5, -14.8, 58.0, 10.1, 8.5), '#1b1b1b'),
    'module Ethernet jack': (main(104.0, 120.0, -14.8, 6.5, 23.6, 10.1), '#bdbdbd'),
    'module USB-C (below)': (main(107.5, 116.5, -14.8, -7.5, 5.2, 8.5), '#cfd8dc'),
    'fan header pins (below)': (U_([main(x, x + 8.4, y - 0.6, y + 0.6, -1.65, 7.0 - MZ) for x in (3.6, 18.6) for y in (5.0, 16.0)]), '#ffb300'),
    '12 V jack pins (below)':  (main(54.0, 62.0, 6.5, 15.0, -1.65, 7.0 - MZ), '#ffb300'),
    'socket pins (below)':     (main(101.8, 122.2, 5.2, 56.1, -1.65, 7.0 - MZ), '#ffb300'),
    'buzzer':            (trimesh.creation.cylinder(radius=6.1, height=6.5, sections=48), '#212121'),
    'bulk capacitor':    (main(54.35, 60.65, 31.15, 37.45, 7.7), '#5d4037'),
    'DISPLAY plug':      (main(56.5, 79.0, 51.3, 57.9, 12.0), '#eeeeee'),
    'ENCODER plug':      (main(83.5, 98.5, 51.3, 57.9, 12.0), '#eeeeee'),
    'I2C header (optional)': (main(31.0, 43.5, 51.3, 57.9, 12.0), '#eeeeee'),
    # M3 pan heads on the four board screws
    'screw head front left':  (box(7 - 2.75, 7 + 2.75, D - 55 - 2.75, D - 55 + 2.75, MZ, MZ + 2.4), '#9e9e9e'),
    'screw head front right': (box(133 - 2.75, 133 + 2.75, D - 55 - 2.75, D - 55 + 2.75, MZ, MZ + 2.4), '#9e9e9e'),
    'screw head rear left':   (box(51.6 - 2.75, 51.6 + 2.75, D - 5 - 2.75, D - 5 + 2.75, MZ, MZ + 2.4), '#9e9e9e'),
    'screw head rear right':  (box(133 - 2.75, 133 + 2.75, D - 5 - 2.75, D - 5 + 2.75, MZ, MZ + 2.4), '#9e9e9e'),
    # display module, pin header at the left end, Dupont plug of the XH cable on it
    'display module':    (box(4.25, 66.25, 6.3, 7.9, 9.25, 38.25), '#1565c0'),
    'display glass':     (box(10.25, 60.25, 5.3, 6.3, 10.75, 36.75), '#111111'),
    'display header':    (box(4.2, 6.8, 7.9, 10.4, 12.5, 35.0), '#263238'),
    'display Dupont plug': (box(4.2, 6.8, 10.4, 24.4, 13.55, 33.95), '#eeeeee'),
    'stop pin':          (box(66.52, 68.28, 6.22, 7.98, 9.1, 38.9), '#ff7a1a'),
    # KY-040: PCB 26.4 x 19 x 1.6, encoder centre 8 mm from the right-hand end, right-angle header at the left end
    'encoder body':      (box(91.8, 104.2, 3.02, 9.5, 13.8, 27.2), '#78909c'),
    'encoder shaft':     (trimesh.creation.cylinder(radius=3.0, height=17.0, sections=32,
                          transform=trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)) ), '#cfd8dc'),
    'encoder nut':       (trimesh.creation.cylinder(radius=5.75, height=2.0, sections=6,
                          transform=trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)) ), '#bdbdbd'),
    'KY-040 board':      (box(79.6, 106.0, 9.5, 11.1, 11.0, 30.0), '#1565c0'),
    'KY-040 header':     (box(73.6, 79.6, 9.0, 11.6, 14.15, 26.85), '#263238'),
    'KY-040 Dupont plug': (box(59.6, 73.6, 9.0, 11.6, 14.15, 26.85), '#eeeeee'),
}
P['encoder shaft'][0].apply_translation((98.0, -5.48, 20.5))
P['buzzer'][0].apply_translation((MX + 12.0, D - 47.5, MZ + 3.25))
P['encoder nut'][0].apply_translation((98.0, -1.0, 20.5))
bad = 0
for name, (m, _) in P.items():
    if name in ('encoder nut', 'encoder shaft'):
        continue                      # in front of the plate / through its hole
    v = trimesh.boolean.intersection([tray, m], engine='manifold').volume
    if v > 0.01:
        bad += 1; print('COLLISION with tray:', name, '%.2f mm3' % v)
skip = {('module board', 'module sockets'), ('module board', 'module Ethernet jack'), ('module board', 'module USB-C (below)'),
        ('encoder body', 'encoder shaft'), ('encoder nut', 'encoder shaft'), ('display module', 'display header'),
        ('display module', 'display glass'), ('display header', 'display Dupont plug'), ('KY-040 board', 'encoder body'),
        ('KY-040 board', 'KY-040 header'), ('KY-040 header', 'KY-040 Dupont plug'), ('main board', 'screw head front left'),
        ('main board', 'screw head front right'), ('main board', 'screw head rear left'), ('main board', 'screw head rear right')}
for (a, (ma, _)), (b, (mb, _)) in itertools.combinations(P.items(), 2):
    if (a, b) in skip or (b, a) in skip or ('main board' in (a, b) and 'below' in a + b):
        continue
    lo = np.maximum(ma.bounds[0], mb.bounds[0]); hi = np.minimum(ma.bounds[1], mb.bounds[1])
    if (hi - lo > 0.01).all() and trimesh.boolean.intersection([ma, mb], engine='manifold').volume > 0.01:
        bad += 1; print('COLLISION:', a, '/', b, np.round(hi - lo, 2))
# the display slides in from the right before the encoder is fitted: its whole path must be free
path = U_([box(4.25, 128.25, 6.3, 7.9, 9.25, 38.25), box(10.25, 122.25, 5.3, 6.3, 10.75, 36.75)])
v = trimesh.boolean.intersection([tray, path], engine='manifold').volume
print('display slide-in path: %.2f mm3 in the way' % v); bad += v > 0.01
allm = [tray] + [m for m, _ in P.values()]
lo = np.min([m.bounds[0] for m in allm], 0); hi = np.max([m.bounds[1] for m in allm], 0)
print('assembly envelope x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f' % (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
print('highest part top z = %.1f (latch tabs start at 38.45, frame ceiling 39.45)' % max(m.bounds[1][2] for m, _ in P.values()))

if len(sys.argv) > 4:
    blank = trimesh.load(sys.argv[3], force='mesh'); frame = trimesh.load(sys.argv[4], force='mesh')
    blank.apply_translation((-blank.bounds[0][0], 0, 0))
    two = trimesh.boolean.union([blank, blank.copy().apply_translation((70, 0, 0))], engine='manifold')
    for label, m in (('two blank trays', two), ('new tray       ', tray)):
        t = m.copy(); t.apply_translation((171.3, 0, 0))
        v = trimesh.boolean.intersection([frame, t], engine='manifold').volume
        print('%s: overlap with the rack middle part %.3f mm3' % (label, v))
print('RESULT:', 'no collisions' if not bad else '%d collision(s)' % bad)

L = np.array([0.35, -0.6, 0.75]); L /= np.linalg.norm(L)
tris, cols = [], []
for m, col in [(tray, '#d9d9de')] + [(m, c) for n, (m, c) in P.items() if 'pins (' not in n]:
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, 5.0)      # small faces, so the depth sorting works
    m = trimesh.Trimesh(v, f, process=False)
    sh = 0.55 + 0.45 * np.abs(m.face_normals @ L)
    tris.append(m.vertices[m.faces]); cols.append(np.clip(sh[:, None] * np.array(matplotlib.colors.to_rgb(col))[None, :], 0, 1))
tris, cols = np.concatenate(tris), np.concatenate(cols)
fig = plt.figure(figsize=(22, 8))
for k, (el, az, title) in enumerate([(30, -58, 'from the front'), (30, 122, 'from the rear'), (89.9, -90, 'from above (front at the bottom)')]):
    ax = fig.add_subplot(1, 3, k + 1, projection='3d', computed_zorder=True)
    ax.add_collection3d(Poly3DCollection(tris, facecolors=cols, edgecolors='none'))
    c = (lo + hi) / 2; r = (hi - lo).max() / 2 * 0.62
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(el, az); ax.set_title(title, fontsize=16); ax.set_axis_off()
plt.subplots_adjust(0, 0, 1, 0.95, 0, 0); plt.savefig(sys.argv[2], dpi=75)
