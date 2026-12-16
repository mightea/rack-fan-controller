"""Main controller board rev H: carrier for a Waveshare ESP32-S3-ETH module, simplified after the rev G bring-up.

What changed from rev G (and why):
- No RJ45 fan ports and no daughterboards. Four keyed 4-pin PC fan headers (Molex 47053 type) on the rear edge;
  the door fans plug in with ordinary 4-pin fan extension cables. Each zone has its own PWM MOSFET and PTC fuse.
- One SHT40 temperature/humidity sensor on the board itself, on a slotted tongue at the REAR edge: it faces the
  open back of the tray, where the rack air passes, and is far from the 5 V regulator. Optional 4-pin I2C header
  (front edge) for an external SHT40. The fan headers are simply numbered FAN 1-4 (1+2 and 3+4 share a PWM).
- No front board. The display and the encoder are off-the-shelf modules on JST-XH cables (pin order = the
  modules' own header order, so the cables are 1:1).
- Display reset has its own GPIO (GPIO40); the module's RUN/reset pin is not connected to anything.
- GPIO0 (the boot-mode strap, must be high at power-up) only carries the I2C clock: a 4.7k pull-up and the SHT40
  on the board itself. Nothing on a cable or a plug-in module can pull it low, so the ESP32 always starts normally.
- The encoder push button is on GPIO44 instead of GPIO0, so holding the knob at power-up can no longer put the
  ESP32 into download mode.
Same 134 x 59 mm outline and mounting holes as rev F/G, so it fits the existing tray.
View = from above, front of the rack at the BOTTOM of the drawing, rear edge (fans, power, door) at the top.
JLCPCB places the SMD parts; the through-hole parts are soldered by hand."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
from pcbgen import Design

R = ('Resistor_SMD', 'R_0603_1608Metric')
C = ('Capacitor_SMD', 'C_0603_1608Metric')
C8 = ('Capacitor_SMD', 'C_0805_2012Metric')
SOT6 = ('Package_TO_SOT_SMD', 'SOT-23-6')
SOT3 = ('Package_TO_SOT_SMD', 'SOT-23')
V = {'33': 'C23140', '330': 'C23138', '4.7k': 'C23162', '1k': 'C21190', '10k': 'C25804', '100k': 'C25803',
     '100nF': 'C14663', '10nF': 'C57112', '1nF': 'C1588', '10uF': 'C15850', '22uF': 'C45783'}

W, H = 134, 59
HOLES = [(4.0, 55.0), (48.6, 5.0), (130.0, 5.0), (130.0, 55.0)]

# ---- ESP32-S3-ETH module (Waveshare drawing): 72.8 x 21.0 mm, two rows of 20 pins 17.78 mm apart.
MOD_CX = 112.0
MOD_FRONT = 58.0
MOD_LEN, MOD_W, MOD_ROWS = 72.8, 21.0, 17.78
MOD_Y1 = MOD_FRONT - 3.24 - 19 * 2.54
# Seen from above with the jack at the top: left row = header pins 21..40, right row = header pins 1..20
# (Waveshare numbering). Same physical rows as rev G, which matched the module.
LEFT_NAMES = ['IO20', 'IO19', 'GND', 'IO48', 'IO47', 'IO46', 'IO45', 'GND', 'IO42', 'IO41', 'IO40', 'IO39', 'GND',
              'IO38', 'IO37', 'IO36', 'IO35', 'GND', 'IO34', 'IO33']
RIGHT_NAMES = ['VBUS', 'VSYS', 'GND', '3V3_EN', '3V3', 'IO21', 'IO17', 'GND', 'IO16', 'IO18', 'RUN', 'IO15', 'GND',
               'IO3', 'IO2', 'IO1', 'IO0', 'GND', 'IO44', 'IO43']
# GPIO45 (flash voltage strap) and GPIO33-37 (PSRAM) stay unused. RUN stays unconnected.
MOD_LEFT = {3: 'GND', 4: 'PWMA', 5: 'SDA', 6: 'BUZ', 8: 'GND', 9: 'TACH1', 10: 'TACH2', 11: 'TFT_RES', 12: 'TACH3',
            13: 'GND', 14: 'TACH4', 18: 'GND'}
MOD_RIGHT = {2: 'VSYS', 3: 'GND', 5: '3V3', 7: 'PWMB', 8: 'GND', 9: 'TFT_SCL', 10: 'TFT_SDA', 12: 'TFT_DC',
             13: 'GND', 14: 'TFT_BLK', 15: 'ENC_B', 16: 'ENC_A', 17: 'SCL', 18: 'GND', 19: 'ENC_SW', 20: 'DOOR'}
GPIO = {}
for names, nets in ((LEFT_NAMES, MOD_LEFT), (RIGHT_NAMES, MOD_RIGHT)):
    for i, nm in enumerate(names):
        if nm.startswith('IO') and (i + 1) in nets:
            GPIO[nets[i + 1]] = int(nm[2:])

# fan headers in a 2 x 2 block at the rear left: (label, x of pin 1, y of the pins, tach number, zone).
# 15 mm apart side by side and 11 mm front to back, so the plugs fit next to each other.
FANS = [('FAN 1', 4.0, 5.0, 1, 'A'), ('FAN 2', 19.0, 5.0, 2, 'A'),
        ('FAN 3', 4.0, 16.0, 3, 'B'), ('FAN 4', 19.0, 16.0, 4, 'B')]
# SHT40 tongue at the rear edge, between the door header and the module, cut free on three sides.
# TY0 = where the side slots start (1.4 mm from the rear edge), TY1 = inner end of the tongue.
SENS = (84.5, 4.0)
TX0, TX1, TY0, TY1 = SENS[0] - 4.2, SENS[0] + 4.2, 1.4, 9.0
DISP_X, ENC_X, CONN_Y = 59.0, 86.0, 54.6


def gpad(fp):
    return {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for p in fp.Pads()}


def slot(d, x0, y0, x1, y1):
    """Rounded slot milled through the board (closed outline on Edge.Cuts)."""
    r = min(x1 - x0, y1 - y0) / 2
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(d.board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]), pcbnew.FromMM(a[1])))
        s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]), pcbnew.FromMM(b[1])))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.1)); d.board.Add(s)
    def arc(c, st, ang):
        s = pcbnew.PCB_SHAPE(d.board); s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(pcbnew.VECTOR2I(pcbnew.FromMM(c[0]), pcbnew.FromMM(c[1])))
        s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(st[0]), pcbnew.FromMM(st[1])))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.1)); d.board.Add(s)
    if x1 - x0 >= y1 - y0:      # horizontal slot
        seg((x0 + r, y0), (x1 - r, y0)); seg((x0 + r, y1), (x1 - r, y1))
        arc((x1 - r, y0 + r), (x1 - r, y0), 180); arc((x0 + r, y0 + r), (x0 + r, y1), 180)
    else:                       # vertical slot
        seg((x0, y0 + r), (x0, y1 - r)); seg((x1, y0 + r), (x1, y1 - r))
        arc((x0 + r, y1 - r), (x1, y1 - r), 180); arc((x0 + r, y0 + r), (x0, y0 + r), 180)


def keepout(board, x0, y0, x1, y1):
    """No ground pour on the sensor tongue (tracks are allowed): less heat reaches the sensor through copper.
    Added after routing (run.py calls post_route), because the autorouter would treat it as a no-go area."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowVias(False); z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)


def post_route(board):
    keepout(board, TX0, 0, TX1, TY1)


def build(outdir):
    d = Design('fan-controller-main-h', W, H, outdir)
    d.classes = {'Input': (1.0, 0.25, 1.2, 0.8, ['VIN', '+12V']),
                 'Power': (1.0, 0.25, 1.2, 0.8, ['P12A', 'P12B']),
                 'Rail': (0.5, 0.2, 0.6, 0.3, ['SW', '5V', 'VSYS']),
                 'V33': (0.4, 0.2, 0.6, 0.3, ['3V3']),
                 'Gnd': (0.3, 0.2, 0.6, 0.3, ['GND'])}
    d.default_width = 0.2
    d.outline()
    for i, (x, y) in enumerate(HOLES):
        d.add(f'H{i+1}', 'MountingHole', 'MountingHole_3.2mm_M3', 'M3', x, y, assemble='none', hide_ref=True)
    T = d.text

    # ---------------- four fan headers (standard PC pinout: 1 GND, 2 +12 V, 3 tach, 4 PWM)
    for label, x0, y, n, z in FANS:
        fp = d.add(f'J{20+n}', 'Connector', 'FanPinHeader_1x04_P2.54mm_Vertical', label, x0, y, 0,
                   nets={'1': 'GND', '2': f'P12{z}', '3': f'T{n}_C', '4': f'FPWM{z}'},
                   mpn='4-pin PWM fan header, keyed (Molex 47053-1000 type)', assemble='hand', hide_ref=True)
        for pad in fp.Pads():
            if pad.GetNumber() == '1':
                pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        # tach: 4.7k pull-up to 3.3 V at the header, 10k + 10 nF filter (100 us) into the GPIO: it removes the
        # spikes that the 25 kHz PWM wire couples into the tach wire of a long fan cable. The 10k also limits the
        # current into the GPIO clamp to < 1 mA if 12 V ever lands on the tach pin.
        xr = x0 + 10.5
        d.add(f'R{20+n}', *R, '4.7k', xr, y - 1.0, 90, nets={'1': f'T{n}_C', '2': '3V3'}, lcsc=V['4.7k'], hide_ref=True)
        d.add(f'R{30+n}', *R, '10k', xr + 1.55, y - 1.0, 90, nets={'1': f'T{n}_C', '2': f'TACH{n}'}, lcsc=V['10k'], hide_ref=True)
        d.add(f'C{30+n}', *C, '10nF', xr + 1.55, y + 2.0, 90, nets={'1': f'TACH{n}', '2': 'GND'}, lcsc=V['10nF'], hide_ref=True)
        T(label, x0 + 3.81, y - 4.3, 0.8)
        T('G 12 T P', x0 + 3.81, y + 4.6, 0.6)

    # ---------------- PWM, one open-drain MOSFET per zone (the fans pull their PWM input up themselves).
    # GPIO high = MOSFET on = PWM line low. Reset / no firmware = MOSFET off = fans at full speed (fail-safe).
    for z, yq, qn, rn in (('A', 6.0, 3, 40), ('B', 17.0, 4, 42)):
        d.add(f'Q{qn}', *SOT3, '2N7002', 39.5, yq, 0, nets={'1': f'G{z}', '2': 'GND', '3': f'FPWM{z}'}, lcsc='C8545')
        d.add(f'R{rn}', *R, '330', 36.0, yq - 1.0, 0, nets={'1': f'G{z}', '2': f'PWM{z}'}, lcsc=V['330'], hide_ref=True)
        d.add(f'R{rn+1}', *R, '100k', 36.0, yq + 1.0, 0, nets={'1': f'G{z}', '2': 'GND'}, lcsc=V['100k'], hide_ref=True)
    # one PTC fuse and one 10 uF per zone
    for z, xf, fn, cn in (('A', 12.0, 1, 40), ('B', 30.0, 2, 41)):
        d.add(f'F{fn}', 'Fuse', 'Fuse_1812_4532Metric', 'PTC 2.6A 16V', xf, 25.5, 0,
              nets={'1': '+12V', '2': f'P12{z}'}, lcsc='C20814', mpn='SMD1812P260TF/16')
        d.add(f'C{cn}', *C8, '10uF 25V', xf + 5.2, 25.5, 90, nets={'1': f'P12{z}', '2': 'GND'}, lcsc=V['10uF'], hide_ref=True)
    T('FUSE 1+2', 12.0, 28.6, 0.7); T('FUSE 3+4', 30.0, 28.6, 0.7)

    # ---------------- power input: barrel jack -> reverse-polarity P-FET (unchanged from rev G)
    j1 = d.add('J1', 'Connector_BarrelJack', 'BarrelJack_Horizontal', '12V DC 5.5x2.1', 59.25, 13.7, 270,
               nets={'1': 'VIN', '2': 'GND', '3': 'GND'}, mpn='DC-005 barrel jack 5.5 x 2.1 mm', assemble='hand')
    for pad in j1.Pads():
        if pad.GetNumber() in ('2', '3'):
            pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    d.add('Q1', 'Package_SO', 'SOIC-8_3.9x4.9mm_P1.27mm', 'AO4407A', 57.0, 24.5, 0,
          nets={'1': '+12V', '2': '+12V', '3': '+12V', '4': 'Q1G', '5': 'VIN', '6': 'VIN', '7': 'VIN', '8': 'VIN'},
          lcsc='C16072')
    d.add('R1', *R, '100k', 57.0, 28.9, 0, nets={'1': 'Q1G', '2': 'GND'}, lcsc=V['100k'])
    d.add('C1', 'Capacitor_SMD', 'CP_Elec_6.3x7.7', '220uF 25V', 57.5, 34.3, 0, nets={'1': '+12V', '2': 'GND'},
          lcsc='C696188', mpn='RVT1E221M0607')
    T('12V DC', 59.3, 17.0, 0.8); T('center +', 59.3, 18.4, 0.7)

    # ---------------- 5 V buck for the module (unchanged from rev G)
    bx, by = -36.0, 17.5
    d.add('U2', 'Package_TO_SOT_SMD', 'TSOT-23-6', 'AP63205WU-7', 86.0 + bx, 26.5 + by, 0,
          nets={'1': '5V', '2': '+12V', '3': '+12V', '4': 'GND', '5': 'SW', '6': 'BST'}, lcsc='C2071056')
    d.add('C2', *C8, '10uF 25V', 86.0 + bx, 29.6 + by, 0, nets={'1': '+12V', '2': 'GND'}, lcsc=V['10uF'])
    d.add('C3', *C, '100nF', 86.0 + bx, 31.5 + by, 0, nets={'1': '+12V', '2': 'GND'}, lcsc=V['100nF'])
    d.add('C4', *C, '100nF', 87.6 + bx, 23.4 + by, 0, nets={'1': 'BST', '2': 'SW'}, lcsc=V['100nF'])
    d.add('L1', 'Inductor_SMD', 'L_Changjiang_FNR4030S', '4.7uH', 92.0 + bx, 24.6 + by, 0, nets={'1': 'SW', '2': '5V'},
          lcsc='C167874', mpn='FNR4030S4R7MT')
    d.add('C5', *C8, '22uF', 96.6 + bx, 23.4 + by, 90, nets={'1': '5V', '2': 'GND'}, lcsc=V['22uF'])
    d.add('C6', *C8, '22uF', 98.8 + bx, 23.4 + by, 90, nets={'1': '5V', '2': 'GND'}, lcsc=V['22uF'])
    d.add('R10', *R, '1k', 80.6 + bx, 25.6 + by, 90, nets={'1': 'PWR_A', '2': '5V'}, lcsc=V['1k'])
    d.add('D1', 'LED_SMD', 'LED_0603_1608Metric', 'power', 80.6 + bx, 28.8 + by, 90, nets={'2': 'PWR_A', '1': 'GND'}, lcsc='C2286')
    d.add('D3', 'Diode_SMD', 'D_SOD-123', 'B5819W', 96.0, 12.0, 0, nets={'2': '5V', '1': 'VSYS'}, lcsc='C8598')
    d.add('C7', *C8, '10uF 25V', 96.0, 15.0, 0, nets={'1': 'VSYS', '2': 'GND'}, lcsc=V['10uF'])
    T('PWR', 42.9, 46.3, 0.7, rot=90)

    # ---------------- ESP32-S3-ETH module on two rows of 20 pins
    xl, xr = MOD_CX - MOD_ROWS / 2, MOD_CX + MOD_ROWS / 2
    for ref, x, nets, val in (('J11', xl, MOD_LEFT, 'ESP32-S3-ETH header pins 21-40'),
                              ('J12', xr, MOD_RIGHT, 'ESP32-S3-ETH header pins 1-20')):
        d.add(ref, 'Connector_PinHeader_2.54mm', 'PinHeader_1x20_P2.54mm_Vertical', val, x, MOD_Y1, 0,
              nets={str(k): v for k, v in nets.items()}, mpn='ESP32-S3-ETH (Waveshare), 2x 1x20 female header 2.54 mm',
              assemble='hand', hide_ref=True)
        for pad in d.parts[-1]['fp'].Pads():
            if nets.get(int(pad.GetNumber())) == 'GND':
                pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    d.add('C8', *C, '100nF', 126.0, 16.7, 90, nets={'1': 'GND', '2': '3V3'}, lcsc=V['100nF'], hide_ref=True)
    d.add('C9', *C8, '10uF 25V', 126.0, 20.0, 90, nets={'1': '3V3', '2': 'GND'}, lcsc=V['10uF'], hide_ref=True)

    # ---------------- door contact input (reed switch between the two pins), unchanged from rev G
    d.add('J8', 'Connector_JST', 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', 'DOOR', 70.0, 4.2, 0,
          nets={'1': 'DOOR_C', '2': 'GND'}, mpn='XH2.54 2-pin header, straight (JST B2B-XH-A type)', assemble='hand', hide_ref=True)
    u5 = d.add('U5', *SOT6, 'USBLC6-2SC6', 71.5, 11.6, 0,
               nets={'1': 'DOOR_C', '6': 'DOOR_C', '2': 'GND', '5': '3V3'}, lcsc='C7519')
    for pad in u5.Pads():
        if pad.GetNumber() == '2':
            pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    d.add('R11', *R, '10k', 68.1, 15.4, 0, nets={'1': 'DOOR_C', '2': '3V3'}, lcsc=V['10k'], hide_ref=True)
    d.add('R12', *R, '1k', 71.3, 15.4, 0, nets={'1': 'DOOR_C', '2': 'DOOR'}, lcsc=V['1k'], hide_ref=True)
    d.add('C14', *C, '100nF', 75.3, 11.6, 90, nets={'1': 'DOOR', '2': 'GND'}, lcsc=V['100nF'], hide_ref=True)
    T('DOOR', 71.3, 8.8, 0.7)

    # ---------------- I2C: SHT40 on the board, optional header for an external sensor on a cable
    d.add('J7', 'Connector_JST', 'JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical', 'I2C EXT', 33.5, CONN_Y, 0,
          nets={'1': '3V3', '2': 'SDA', '3': 'SCL', '4': 'GND'},
          mpn='XH2.54 4-pin header, straight (optional external SHT40 breakout)', assemble='dnp', hide_ref=True)
    T('3V3 SDA SCL GND', 37.25, CONN_Y - 3.6, 0.6); T('I2C (optional)', 37.25, 58.2, 0.7)
    # three separate slots (outlines must not touch): left, right and inner; the inner one leaves a 3.3 mm bridge
    # on the right for the four traces, and a small 0.8 mm web in the left corner keeps the tongue stiff.
    sx, sy = SENS
    slot(d, TX0 - 1.0, TY0, TX0, TY1 + 1.0)
    slot(d, TX1, TY0, TX1 + 1.0, TY1 + 1.0)
    slot(d, TX0 + 0.8, TY1, sx + 0.9, TY1 + 1.0)
    d.add('U6', 'Sensor_Humidity', 'Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad', 'SHT40-AD1B', sx, sy, 0,
          nets={'1': 'SDA', '2': 'SCL', '3': '3V3', '4': 'GND'}, lcsc='C2909890', mpn='Sensirion SHT40-AD1B-R2')
    # the tongue is routed by hand (thin tracks, no pour) and leaves through the bridge in four lanes.
    # The tracks leave the pads sideways: the footprint has a no-track area under the package.
    lane = {'SDA': sx + 1.35, 'SCL': sx + 1.95, '3V3': sx + 2.6, 'GND': sx + 3.5}
    d.track('SCL', [(sx - 0.7, sy + 0.4), (sx - 1.2, sy + 0.4), (sx - 1.2, sy + 1.4), (lane['SCL'], sy + 1.4),
                    (lane['SCL'], 12.0)], 0.2)
    d.via('SCL', lane['SCL'], 12.0)
    d.track('SDA', [(sx - 0.7, sy - 0.4), (sx - 2.0, sy - 0.4), (sx - 2.0, sy + 2.0), (lane['SDA'], sy + 2.0),
                    (lane['SDA'], 10.8)], 0.2)
    d.via('SDA', lane['SDA'], 10.8)
    d.track('3V3', [(sx + 0.7, sy + 0.4), (sx + 1.3, sy + 0.4)], 0.2)
    d.track('3V3', [(sx + 1.3, sy + 0.4), (lane['3V3'], sy + 0.4), (lane['3V3'], 10.4)], 0.4)
    d.via('3V3', lane['3V3'], 10.4)
    d.track('GND', [(sx + 0.7, sy - 0.4), (sx + 1.3, sy - 0.4)], 0.2)
    d.track('GND', [(sx + 1.3, sy - 0.4), (lane['GND'], sy - 0.4), (lane['GND'], 11.6)], 0.3)
    d.via('GND', lane['GND'], 11.6)

    def rule(x0, y0, x1, y1, pour):
        z = pcbnew.ZONE(d.board)
        z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowCopperPour(pour)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
        o = z.Outline(); o.NewOutline()
        for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
            o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        d.board.Add(z)
    # no tracks in the thin strip of board between the slot ends and the rear edge
    rule(TX0 - 1.5, 0, TX1 + 1.5, TY0 + 0.6, True)
    # and a margin along the outside of the slots (the router does not keep its distance to inner cut-outs)
    rule(TX0 - 1.6, TY0 + 0.6, TX0 + 0.15, TY1 + 1.6, False)
    rule(TX1 - 0.35, TY0 + 0.6, TX1 + 1.6, TY1 + 1.6, False)
    rule(TX0 + 0.4, TY1 - 0.4, sx + 0.95, TY1 + 1.4, False)
    d.add('C15', *C, '100nF', sx + 6.6, 13.2, 0, nets={'1': '3V3', '2': 'GND'}, lcsc=V['100nF'], hide_ref=True)
    d.add('R16', *R, '4.7k', sx - 3.5, 13.0, 0, nets={'1': 'SDA', '2': '3V3'}, lcsc=V['4.7k'], hide_ref=True)
    d.add('R17', *R, '4.7k', sx - 3.5, 14.8, 0, nets={'1': 'SCL', '2': '3V3'}, lcsc=V['4.7k'], hide_ref=True)
    T('T / RH', sx - 0.5, 7.6, 0.7)

    # ---------------- display module on a cable. XH 8-pin in the order of the common 1.9" ST7789 module header:
    # GND VCC SCL SDA RES DC CS BLK. CS is tied to GND here (the bus only has the display on it).
    disp = ['GND', '3V3', 'TFT_SCL_C', 'TFT_SDA_C', 'TFT_RES', 'TFT_DC_C', 'GND', 'TFT_BLK_C']
    d.add('J5', 'Connector_JST', 'JST_XH_B8B-XH-A_1x08_P2.50mm_Vertical', 'DISPLAY', DISP_X, CONN_Y, 0,
          nets={str(i + 1): n for i, n in enumerate(disp)}, mpn='XH2.54 8-pin header, straight (JST B8B-XH-A type)',
          assemble='hand', hide_ref=True)
    for i, (a, b) in enumerate((('TFT_SCL_C', 'TFT_SCL'), ('TFT_SDA_C', 'TFT_SDA'), ('TFT_DC_C', 'TFT_DC'), ('TFT_BLK_C', 'TFT_BLK'))):
        d.add(f'R{50+i}', *R, '33', DISP_X + 5.0 + 2.5 * i, 48.6, 90, nets={'1': a, '2': b}, lcsc=V['33'], hide_ref=True)
    # display reset on GPIO40; the 10k keeps the display out of reset while the ESP32 starts.
    d.add('R54', *R, '10k', DISP_X + 15.0, 48.6, 90, nets={'1': 'TFT_RES', '2': '3V3'}, lcsc=V['10k'], hide_ref=True)
    d.add('C16', *C, '100nF', DISP_X + 17.5, 48.6, 90, nets={'1': '3V3', '2': 'GND'}, lcsc=V['100nF'], hide_ref=True)
    for i, lab in enumerate(['G', 'V', 'CL', 'DA', 'RS', 'DC', 'CS', 'BL']):
        T(lab, DISP_X + 2.5 * i, CONN_Y - 3.6, 0.6)
    T('DISPLAY', DISP_X + 8.75, 58.2, 0.8)

    # ---------------- encoder module on a cable. XH 5-pin in the KY-040 header order: GND + SW DT CLK.
    enc = ['GND', '3V3', 'ENC_SW', 'ENC_B', 'ENC_A']
    d.add('J6', 'Connector_JST', 'JST_XH_B5B-XH-A_1x05_P2.50mm_Vertical', 'ENCODER', ENC_X, CONN_Y, 0,
          nets={str(i + 1): n for i, n in enumerate(enc)}, mpn='XH2.54 5-pin header, straight (JST B5B-XH-A type)',
          assemble='hand', hide_ref=True)
    for i, n in enumerate(['ENC_SW', 'ENC_A', 'ENC_B']):
        x = ENC_X + 2.0 + 3.0 * i
        d.add(f'R{6+i}', *R, '10k', x, 47.4, 0, nets={'1': '3V3', '2': n}, lcsc=V['10k'], hide_ref=True)
        d.add(f'C{11+i}', *C, '10nF', x, 49.2, 0, nets={'1': 'GND', '2': n}, lcsc=V['10nF'], hide_ref=True)
    for i, lab in enumerate(['G', '+', 'SW', 'DT', 'CLK']):
        T(lab, ENC_X + 2.5 * i, CONN_Y - 3.6, 0.6)
    T('ENCODER', ENC_X + 5.0, 58.2, 0.8)

    # ---------------- buzzer (unchanged from rev G)
    zy = 47.5
    d.add('BZ1', 'Buzzer_Beeper', 'Buzzer_TDK_PS1240P02BT_D12.2mm_H6.5mm', 'piezo buzzer', 12.0, zy, 0,
          nets={'1': '+12V', '2': 'BUZ_D'}, mpn='TDK PS1240P02BT piezo, 12.2 mm, 5 mm pitch', assemble='hand', hide_ref=True)
    d.add('R13', *R, '1k', 22.5, zy - 3.5, 0, nets={'1': '+12V', '2': 'BUZ_D'}, lcsc=V['1k'], hide_ref=True)
    d.add('Q2', *SOT3, '2N7002', 26.5, zy, 0, nets={'1': 'BUZ_G', '2': 'GND', '3': 'BUZ_D'}, lcsc='C8545')
    d.add('R14', *R, '330', 30.5, zy - 1.0, 0, nets={'1': 'BUZ_G', '2': 'BUZ'}, lcsc=V['330'], hide_ref=True)
    d.add('R15', *R, '10k', 30.5, zy + 1.0, 0, nets={'1': 'BUZ_G', '2': 'GND'}, lcsc=V['10k'], hide_ref=True)
    d.track('BUZ_G', [(29.675, zy - 1.0), (29.675, zy + 1.0)], 0.25)
    T('BUZZER', 14.5, 55.4, 0.8)

    # ---------------- silkscreen
    x0m, x1m = MOD_CX - MOD_W / 2, MOD_CX + MOD_W / 2
    d.rect(x0m, 0.4, x1m, MOD_FRONT, pcbnew.F_SilkS, 0.15)
    T('ESP32-S3-ETH', MOD_CX, 33.0, 1.3, rot=90)
    T('RJ45 + USB end', MOD_CX, 2.6, 0.8)
    T('SD end', MOD_CX, 56.6, 0.7)
    for i in range(20):
        y = MOD_Y1 + 2.54 * i
        if (i + 1) in MOD_LEFT:
            T(LEFT_NAMES[i].replace('IO', ''), xl + 3.0, y, 0.7)
        if (i + 1) in MOD_RIGHT:
            T(RIGHT_NAMES[i].replace('IO', '').replace('VSYS', '5V'), xr - 3.0, y, 0.7)

    import branding
    branding.apply(d.board, d.name)
    d.save()
    return d


if __name__ == '__main__':
    build(sys.argv[1])
