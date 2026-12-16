"""Silkscreen that is not tied to a single footprint: project name, open-hardware mark, designer credit,
connector labels on both sides and the fan-port warning. apply(board, name) replaces any earlier set; the
generators call it, and it can be run on an existing board file:
    branding.py kicad/main_h/fan-controller-main-h.kicad_pcb"""
import sys
import pcbnew
from pcbnew import VECTOR2I, FromMM

LIB = '/usr/share/kicad/footprints/Symbol.pretty'
PROJECT, DESIGNER = 'RACK FAN CONTROLLER', 'mightea'
CREDIT = 'open hardware - designed by ' + DESIGNER
WARN = 'FAN PORTS: 12 V - NOT ETHERNET'
F, B = pcbnew.F_SilkS, pcbnew.B_SilkS
KO = dict(knockout=True)
# texts: (text, x, y, size, layer[, options])      logos: (footprint, x, y, side)
# Bottom-side labels sit directly under the part they name (same x/y as on the top side).
BRAND = {
    'fan-controller-main': dict(
        texts=[
            # ---- top
            (PROJECT + '  rev G', 45.0, 53.6, 1.2, F), ('carrier for ESP32-S3-ETH / ESPHome', 45.0, 56.0, 0.9, F),
            (CREDIT, 45.0, 51.3, 0.9, F),
            (WARN, 22.9, 40.3, 1.4, F, KO),
            ('FAN B', 3.9, 33.6, 1.2, F), ('FAN A', 40.5, 33.6, 1.2, F),
            ('<- FRONT BOARD (J5)', 86.0, 47.3, 0.8, F), ('FRONT EDGE', 66.0, 58.1, 0.7, F), ('BUZZER', 14.5, 55.4, 0.8, F),
            # ---- bottom: title block
            (PROJECT, 72.0, 30.0, 2.4, B), ('main board rev G', 72.0, 33.6, 1.3, B), (CREDIT, 72.0, 36.4, 1.3, B),
            # ---- bottom: one label under each connector
            ('FAN B', 11.15, 21.3, 1.6, B), ('FAN A', 33.55, 21.3, 1.6, B),
            ('NOT ETHERNET', 11.15, 24.2, 1.1, B, KO), ('NOT ETHERNET', 33.55, 24.2, 1.1, B, KO),
            ('1', 15.6, 11.6, 0.8, B), ('1', 38.0, 11.6, 0.8, B),
            ('fan ports: 1 PWM   2 TACH a   3 TACH b   6 T/RH', 22.9, 27.2, 0.9, B),
            ('4+5 +12 V   7+8 GND', 22.9, 29.0, 0.9, B),
            ('12 V DC', 58.0, 18.6, 1.3, B), ('centre +', 58.0, 20.6, 0.8, B),
            ('DOOR', 71.25, 8.6, 1.1, B), ('DS18B20', 86.5, 7.6, 0.9, B),
            ('3V3  DQ  GND', 86.5, 1.6, 0.7, B),
            ('ESP32-S3-ETH', 112.0, 30.0, 1.6, B, dict(rot=90)), ('ETHERNET + USB', 112.0, 3.0, 1.0, B),
            ('FRONT BOARD (J5)', 83.1, 46.8, 1.0, B), ('1', 76.2, 54.3, 0.8, B),
            ('BUZZER', 14.5, 55.3, 0.9, B),
            ],
        logos=[('OSHW-Logo2_7.3x6mm_SilkScreen', 66.5, 53.2, 'F'), ('OSHW-Logo2_14.6x12mm_SilkScreen', 27.5, 43.5, 'B')]),
    'fan-controller-main-h': dict(
        texts=[
            (PROJECT + '  rev H', 22.0, 32.6, 1.2, F), ('carrier for ESP32-S3-ETH / ESPHome', 22.0, 35.0, 0.9, F),
            (CREDIT, 22.0, 37.2, 0.9, F),
            (PROJECT, 72.0, 30.0, 2.4, B), ('main board rev H', 72.0, 33.6, 1.3, B), (CREDIT, 72.0, 36.4, 1.3, B),
            ('fans: 1 GND  2 +12V  3 TACH  4 PWM', 16.0, 10.6, 0.9, B),
            ('12 V DC', 58.0, 18.6, 1.3, B), ('centre +', 58.0, 20.6, 0.8, B),
            ('DOOR', 71.25, 8.6, 1.1, B), ('I2C', 37.25, 50.0, 0.9, B),
            ('ESP32-S3-ETH', 112.0, 30.0, 1.6, B, dict(rot=90)), ('ETHERNET + USB', 112.0, 3.0, 1.0, B),
            ('DISPLAY', 67.75, 50.0, 1.0, B), ('ENCODER', 91.0, 50.0, 1.0, B), ('SHT40', 84.0, 13.0, 0.8, B),
            ('BUZZER', 14.5, 55.3, 0.9, B),
            ],
        logos=[('OSHW-Logo2_7.3x6mm_SilkScreen', 44.0, 33.5, 'F'), ('OSHW-Logo2_9.8x8mm_SilkScreen', 27.5, 43.5, 'B')]),
    'fan-controller-front': dict(
        texts=[(CREDIT, 30.0, 16.0, 0.9, F),
               (PROJECT, 30.0, 13.0, 1.6, B), (CREDIT, 30.0, 16.2, 1.0, B)],
        logos=[('OSHW-Logo2_7.3x6mm_SilkScreen', 114.0, 17.5, 'F'), ('OSHW-Logo2_9.8x8mm_SilkScreen', 55.0, 14.5, 'B')]),
    'fan-daughterboard': dict(
        texts=[(PROJECT, 29.0, 22.8, 1.3, B), ('designed by ' + DESIGNER, 33.5, 31.0, 1.0, B)],
        logos=[('OSHW-Logo2_7.3x6mm_SilkScreen', 19.5, 31.0, 'B')]),
}
# labels of earlier versions that this set replaces
LEGACY = {PROJECT, PROJECT + '  rev G', PROJECT + '  rev H', 'main board rev F', 'ETHERNET', '10/100 Mbit', 'TAG-CONNECT TC2030', 'TC2030', 'USB', 'JLCJLCJLCJLC', 'open hardware', 'fan board rev C', 'designed by ' + DESIGNER, 'FAN PORTS ARE NOT ETHERNET', 'FAN A', 'FAN B',
          'ETHERNET 10/100', 'FRONT BOARD', 'BUZZER', 'FRONT',
          'Fan port: 1 PWM  2 TACHa  3 TACHb  6 T/RH  4+5 +12V  7+8 GND   (not Ethernet)'}
KNOCKOUT_EXISTING = {'fan-daughterboard': {'NOT ETHERNET'}}     # existing warning made prominent


def apply(board, name):
    # replace an earlier set
    own = {t[0] for t in BRAND[name]['texts']} | LEGACY
    keep = KNOCKOUT_EXISTING.get(name, set())
    old = [d for d in board.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT) and d.GetText() not in keep
           and (d.GetText() in own or DESIGNER in d.GetText())]
    old += [fp for fp in board.GetFootprints() if fp.GetReference().startswith('LOGO')]
    for item in old:
        board.Delete(item)
    for d in board.GetDrawings():
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetText() in keep:
            d.SetIsKnockout(True)
            d.SetTextSize(VECTOR2I(FromMM(1.1), FromMM(1.1))); d.SetTextThickness(FromMM(0.18))
    spec = BRAND[name]
    for item in spec['texts']:
        s, x, y, size, layer = item[:5]
        opt = item[5] if len(item) > 5 else {}
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s); t.SetPosition(VECTOR2I(FromMM(x), FromMM(y))); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(max(0.15, size * 0.15)))
        t.SetMirrored(layer == B)
        if opt.get('rot'):
            t.SetTextAngleDegrees(opt['rot'])
        if opt.get('knockout'):
            t.SetIsKnockout(True)
        board.Add(t)
    for i, (fpname, x, y, side) in enumerate(spec['logos']):
        fp = pcbnew.FootprintLoad(LIB, fpname)
        fp.SetReference('LOGO%d' % (i + 1)); fp.SetValue('OSHW')
        fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        board.Add(fp)
        fp.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
        if side == 'B':
            fp.Flip(fp.GetPosition(), True)
        fp.SetFPID(pcbnew.LIB_ID('Symbol', fpname))
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    return len(spec['texts']) + len(spec['logos'])


if __name__ == '__main__':
    import os
    path = sys.argv[1]
    b = pcbnew.LoadBoard(path)
    n = apply(b, os.path.basename(path)[:-10])
    pcbnew.SaveBoard(path, b)
    print(os.path.basename(path), n, 'silkscreen items added')
