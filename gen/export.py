"""Export JLCPCB production files for one board: gerbers+drill zip, BOM csv, CPL csv."""
import sys, os, csv, subprocess, shutil, zipfile, re, collections
import pcbnew

# KiCad -> JLCPCB rotation offsets (their reel orientation differs from KiCad's footprint orientation for these
# packages). Taken from the commonly used community tables; JLCPCB's placement preview is the final word.
# rotation to add to KiCad's angle so that JLCPCB's part model lands the right way round; first match wins.
# Checked against the JLCPCB placement preview of the main board (Nov 2026).
ROT_FIX = [(r'^SOT-223', 180), (r'^T?SOT-23-[56]', 270), (r'^SOT-23', 180), (r'^SOIC-', 270), (r'^CP_Elec', 180),
           (r'^LQFP-', 270), (r'^IDC-Header', 270), (r'^RJ45_Connfly_DS1128', 180),
           (r'^FanPinHeader', 180)]
PKG = {'R_0603_1608Metric': '0603', 'C_0603_1608Metric': '0603', 'C_0805_2012Metric': '0805',
       'LED_0603_1608Metric': 'LED 0603', 'CP_Elec_6.3x7.7': 'SMD 6.3x7.7', 'Fuse_1812_4532Metric': '1812',
       'SOIC-8_3.9x4.9mm_P1.27mm': 'SOIC-8', 'L_Changjiang_FNR4030S': '4x4x3 mm',
       'ESP32-S3-WROOM-1': 'ESP32-S3-WROOM-1(U)', 'USB_C_Receptacle_HRO_TYPE-C-31-M-12': 'USB-C 16P SMD',
       'RJ45_Connfly_DS1128-09-S8xx-S_Horizontal': 'RJ45 THT', 'BarrelJack_Horizontal': 'DC-005 THT',
       'FanPinHeader_1x04_P2.54mm_Vertical': '4-pin fan header THT',
       'ASAIR_AM2302_P2.54mm_Vertical': 'AM2302 THT', 'SOT-223-3_TabPin2': 'SOT-223',
       'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical': 'JST XH 2-pin THT',
       'LQFP-48_7x7mm_P0.5mm': 'LQFP-48', 'Crystal_SMD_3225-4Pin_3.2x2.5mm': 'SMD3225-4P', 'L_0603_1608Metric': '0603',
       'RJ45_Hanrun_HR911105A_Horizontal': 'RJ45 magjack THT', 'ESP32-S3-WROOM-1U': 'ESP32-S3-WROOM-1U',
       'RJ45_Amphenol_54602-x08_Horizontal': 'RJ45 THT',
       'Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad': 'DFN-4 1.5x1.5', 'SOT-23': 'SOT-23',
       'JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical': 'JST XH 4-pin THT', 'JST_XH_B5B-XH-A_1x05_P2.50mm_Vertical': 'JST XH 5-pin THT',
       'JST_XH_B8B-XH-A_1x08_P2.50mm_Vertical': 'JST XH 8-pin THT', 'IDC-Header_2x05_P2.54mm_Vertical': '2x5 box header THT'}


# where to buy the hand-soldered parts (keyword in the part's MPN text -> link). All AliExpress, Nov 2026.
AE = 'https://www.aliexpress.com/item/%s.html'
SOURCES = [('RJ45 8P8C', AE % '1005007390821309'), ('DC-005', AE % '1005002631533365'),
           ('XH2.54', AE % '32869189894'), ('DC3 2x5', 'AliExpress: "DC3 IDC box header 2x5 straight"'),
           ('2x5 shrouded', 'AliExpress: "DC3 IDC box header 2x5 straight"'),
           ('PS1240P02BT', AE % '1005009329997127'), ('fan header', AE % '1005003241022331'),
           ('AM2302', AE % '1005006348286576'), ('ESP32-S3-ETH', AE % '1005008069448845'), ('Molex 47053', 'AliExpress: "4 pin PWM fan header motherboard 2.54mm" (keyed, two guide rails)'),
           ('1x20 female', 'AliExpress: "2.54mm 1x20 female header"')]


def export(pcb, out, name):
    os.makedirs(out, exist_ok=True)
    g = os.path.join(out, 'gerber'); shutil.rmtree(g, ignore_errors=True); os.makedirs(g)
    layers = 'F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'
    subprocess.run(['kicad-cli', 'pcb', 'export', 'gerbers', pcb, '-o', g + '/', '-l', layers, '--subtract-soldermask',
                    '--no-x2', '--exclude-value'], check=True, capture_output=True)
    subprocess.run(['kicad-cli', 'pcb', 'export', 'drill', pcb, '-o', g + '/', '--format', 'excellon',
                    '--excellon-units', 'mm', '--excellon-separate-th', '--excellon-oval-format', 'alternate'],
                   check=True, capture_output=True)
    files = sorted(os.listdir(g))
    zpath = os.path.join(out, f'{name}_gerbers.zip')
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(os.path.join(g, f), f)
    shutil.rmtree(g)

    b = pcbnew.LoadBoard(pcb)
    groups = collections.OrderedDict()
    cpl, manual = [], []
    for fp in sorted(b.GetFootprints(), key=lambda f: (re.sub(r'\d', '', f.GetReference()), len(f.GetReference()), f.GetReference())):
        ref = fp.GetReference()
        asm = fp.GetProperty('Assembly') if fp.HasProperty('Assembly') else 'none'
        lcsc = fp.GetProperty('LCSC') if fp.HasProperty('LCSC') else ''
        mpn = fp.GetProperty('MPN') if fp.HasProperty('MPN') else ''
        fpn = str(fp.GetFPID().GetLibItemName())
        if asm == 'none':
            continue
        if asm in ('hand', 'dnp'):
            manual.append([ref, fp.GetValue(), mpn, 'bottom layer (B)' if fp.IsFlipped() else 'top layer (F)',
                           'solder by hand' if asm == 'hand' else 'optional, not populated',
                           next((u for k, u in SOURCES if k in mpn), '')])
            continue
        key = (fp.GetValue(), fpn, lcsc)
        groups.setdefault(key, dict(refs=[], mpn=mpn, asm=asm))['refs'].append(ref)
        rot = fp.GetOrientationDegrees()
        for pat, add in ROT_FIX:
            if re.match(pat, fpn):
                rot += add
                break
        pos = fp.GetPosition()
        # centre of the pads is what the pick-and-place wants for parts whose origin is pin 1
        if asm == 'tht':
            pl = [p for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]      # JLCPCB: centre of the plated pads
            xs = [p.GetPosition().x for p in pl]; ys = [p.GetPosition().y for p in pl]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        else:
            cx, cy = pos.x, pos.y
        cpl.append([ref, f'{pcbnew.ToMM(cx):.3f}mm', f'{-pcbnew.ToMM(cy):.3f}mm', 'Top', f'{rot % 360:.0f}'])
    if groups:
        with open(os.path.join(out, f'{name}_BOM.csv'), 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'MPN', 'Type'])
            for (val, fpn, lcsc), gd in groups.items():
                w.writerow([val, ','.join(gd['refs']), PKG.get(fpn, fpn), lcsc, gd['mpn'], 'THT' if gd['asm'] == 'tht' else 'SMD'])
        with open(os.path.join(out, f'{name}_CPL.csv'), 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
            w.writerows(cpl)
    if manual:
        with open(os.path.join(out, f'{name}_hand-soldered.csv'), 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['Designator', 'Part', 'Suggested part', 'Side', 'Note', 'Where to buy'])
            w.writerows(manual)
    return files, len(groups), len(cpl)


if __name__ == '__main__':
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for sub, nm in (('main_h', 'fan-controller-main-h'),):
        if not os.path.exists(os.path.join(root, 'kicad', sub, nm + '.kicad_pcb')):
            continue
        r = export(os.path.join(root, 'kicad', sub, nm + '.kicad_pcb'), os.path.join(root, 'production', sub), nm)
        print(nm, r)
