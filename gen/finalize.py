"""Turns a generated, routed board into a complete KiCad project:
- 3D model paths point to a project kicad/3dmodels folder if one exists (otherwise KiCad's own library),
- footprints get their library name, mounting holes are marked board-only,
- a schematic is generated from the board's netlist (one symbol per part, every pin wired by a net label) and
  linked to the footprints, with a project symbol library,
- the schematic's netlist is exported with kicad-cli and compared pin by pin with the board.
usage: finalize.py kicad/main_h/fan-controller-main-h.kicad_pcb"""
import sys, os, re, glob, json, uuid, subprocess, collections
import pcbnew

FPLIB = '/usr/share/kicad/footprints/'
SYMLIB = '/usr/share/kicad/symbols/'
NS = uuid.UUID('6f1d1a52-3f5e-4c53-9a59-0d7c6f1b2a10')
U = lambda *k: str(uuid.uuid5(NS, '/'.join(k)))
DEVICE = [(r'^R_\d', 'R', 90), (r'^C_\d', 'C', 90), (r'^CP_', 'C_Polarized', 90), (r'^L_', 'L', 90),
          (r'^LED_', 'LED', 0), (r'^Fuse_', 'Fuse', 90)]
ESP_PINS = {1: 'GND', 2: '3V3', 3: 'EN', 4: 'IO4', 5: 'IO5', 6: 'IO6', 7: 'IO7', 8: 'IO15', 9: 'IO16', 10: 'IO17', 11: 'IO18',
            12: 'IO8', 13: 'IO19/USB_D-', 14: 'IO20/USB_D+', 15: 'IO3', 16: 'IO46', 17: 'IO9', 18: 'IO10', 19: 'IO11',
            20: 'IO12', 21: 'IO13', 22: 'IO14', 23: 'IO21', 24: 'IO47', 25: 'IO48', 26: 'IO45', 27: 'IO0', 28: 'IO35',
            29: 'IO36', 30: 'IO37', 31: 'IO38', 32: 'IO39', 33: 'IO40', 34: 'IO41', 35: 'IO42', 36: 'RXD0', 37: 'TXD0',
            38: 'IO2', 39: 'IO1', 40: 'GND', 41: 'GND'}
FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) hide)'
q = lambda s: '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'


def fix_models(path):
    """3D models: use the copies in kicad/3dmodels (library models, plus simple blocks where the library has none)."""
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(path))), '3dmodels')
    txt = open(path).read()
    missing = set()

    def sub(m):
        rel = m.group(2)
        for ext in ('.wrl', '.step'):
            if os.path.exists(os.path.join(root, rel + ext)):
                return '(model "${KIPRJMOD}/../3dmodels/' + rel + ext + '"'
        missing.add(rel)
        return m.group(0)
    txt = re.sub(r'\(model "\$\{(KICAD\d_3DMODEL_DIR|KIPRJMOD)\}/(?:\.\./3dmodels/)?([^"]+?)\.(?:wrl|step)"', sub, txt)
    open(path, 'w').write(txt)
    return missing


def lib_of(name, cache={}):
    if name not in cache:
        hits = glob.glob(FPLIB + '*.pretty/' + name + '.kicad_mod')
        assert len(hits) == 1, (name, hits)
        cache[name] = os.path.basename(os.path.dirname(hits[0]))[:-7]
    return cache[name]


def device_symbol(name, cache={}):
    """Text of a symbol from KiCad's Device library, and its pin end points {number: (x, y)}."""
    if name not in cache:
        txt = open(SYMLIB + 'Device.kicad_sym').read()
        i = txt.index('(symbol "%s"' % name)
        depth, j = 0, i
        while True:
            depth += {'(': 1, ')': -1}.get(txt[j], 0)
            j += 1
            if depth == 0:
                break
        block = txt[i:j]
        pins = {m.group(3): (float(m.group(1)), float(m.group(2)))
                for m in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) \d+\)[\s\S]*?\(number "(\w+)"', block)}
        cache[name] = (block.replace('(symbol "%s"' % name, '(symbol "Device:%s"' % name, 1), pins)
    return cache[name]


def box_symbol(libname, pads, names):
    """A plain box with one pin per pad number, half on each side. Returns (text without lib prefix, pin positions)."""
    n = len(pads)
    nl = (n + 1) // 2
    hh = 2.54 * (nl - 1) / 2 + 2.54
    w = 10.16
    pos, pins = {}, []
    for i, p in enumerate(pads):
        left = i < nl
        y = hh - 2.54 - 2.54 * (i if left else i - nl)
        x = -(w + 2.54) if left else (w + 2.54)
        pos[p] = (x, y)
        pins.append('(pin passive line (at %.2f %.2f %d) (length 2.54) (name %s %s) (number %s %s))'
                    % (x, y, 0 if left else 180, q(names.get(p, '~')), FONT, q(p), FONT))
    body = ('(symbol %s (in_bom yes) (on_board yes)\n'
            '  (property "Reference" "U" (at 0 %.2f 0) %s)\n  (property "Value" "" (at 0 %.2f 0) %s)\n'
            '  (property "Footprint" "" (at 0 0 0) %s)\n  (property "Datasheet" "" (at 0 0 0) %s)\n'
            '  (symbol %s (rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) (fill (type background))))\n'
            '  (symbol %s\n    %s))'
            % ('"%s"', hh + 1.5, FONT, -hh - 1.5, FONT, HIDE, HIDE, q(libname + '_0_1'), -w, hh, w, -hh,
               q(libname + '_1_1'), '\n    '.join(pins)))
    return body, pos, hh


def build_schematic(path):
    b = pcbnew.LoadBoard(path)
    name = os.path.basename(path)[:-10]
    root = U(name, 'root')
    parts = []
    for fp in sorted(b.GetFootprints(), key=lambda f: (re.sub(r'\d', '', f.GetReference()), len(f.GetReference()), f.GetReference())):
        fpn = str(fp.GetFPID().GetLibItemName())
        if fpn.startswith('MountingHole') or not any(p.GetNumber() for p in fp.Pads()):     # holes, logos
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
            fp.SetFPID(pcbnew.LIB_ID(lib_of(fpn), fpn))
            continue
        lib = lib_of(fpn)
        fp.SetFPID(pcbnew.LIB_ID(lib, fpn))
        pads = collections.OrderedDict()
        for p in fp.Pads():
            if p.GetNumber():
                pads.setdefault(p.GetNumber(), p.GetNetname())
        key = lambda s: [(0, int(t), '') if t.isdigit() else (1, 0, t) for t in re.findall(r'\d+|\D+', s)]
        pads = collections.OrderedDict(sorted(pads.items(), key=lambda kv: key(kv[0])))
        asm = fp.GetProperty('Assembly') if fp.HasProperty('Assembly') else ''
        if asm in ('hand', 'dnp'):          # not in the JLCPCB files
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        parts.append(dict(fp=fp, ref=fp.GetReference(), value=fp.GetValue(), footprint=lib + ':' + fpn, fpn=fpn, pads=pads,
                          props={k: fp.GetProperty(k) for k in ('LCSC', 'MPN', 'Assembly') if fp.HasProperty(k)},
                          dnp=asm == 'dnp'))
    libsyms, ownlib, out = {}, [], []
    big = [p for p in parts if not any(re.match(pat, p['fpn']) and len(p['pads']) == 2 for pat, _, _ in DEVICE)]
    small = [p for p in parts if p not in big]

    def place(p, lib_id, x, y, rot, pinpos, label_side):
        """label_side(pad) -> 0 (label to the right of the pin end) or 180 (to the left)."""
        su = U(name, p['ref'])
        p['fp'].SetPath(pcbnew.KIID_PATH('/' + su))
        props = [('Reference', p['ref'], x, y - p.get('hh', 2.5) - 1.5, FONT), ('Value', p['value'], x, y + p.get('hh', 2.5) + 1.5, FONT),
                 ('Footprint', p['footprint'], x, y, HIDE), ('Datasheet', '', x, y, HIDE)]
        props += [(k, v, x, y, HIDE) for k, v in p['props'].items()]
        s = ['(symbol (lib_id %s) (at %.2f %.2f %d) (unit 1) (in_bom yes) (on_board yes) (dnp %s) (uuid %s)'
             % (q(lib_id), x, y, rot, 'yes' if p['dnp'] else 'no', su)]
        s += ['  (property %s %s (at %.2f %.2f %d) %s)' % (q(k), q(v), px, py, rot, eff) for k, v, px, py, eff in props]
        s += ['  (pin %s (uuid %s))' % (q(n), U(name, p['ref'], 'pin', n)) for n in p['pads']]
        s += ['  (instances (project %s (path %s (reference %s) (unit 1)))))' % (q(name), q('/' + root), q(p['ref']))]
        out.append('\n'.join(s))
        for n, net in p['pads'].items():
            lx, ly = pinpos[n]
            if rot == 90:                       # symbol turned a quarter turn: local (x, y) -> (-y, x)
                lx, ly = -ly, lx
            px, py = x + lx, y - ly
            if net:
                ang = label_side(lx)
                out.append('(global_label %s (shape passive) (at %.2f %.2f %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid %s)\n'
                           '  (property "Intersheetrefs" "${INTERSHEET_REFS}" (at 0 0 0) %s))'
                           % (q(net), px, py, ang, 'right' if ang == 180 else 'left', U(name, p['ref'], 'lbl', n), HIDE))
            else:
                out.append('(no_connect (at %.2f %.2f) (uuid %s))' % (px, py, U(name, p['ref'], 'nc', n)))

    # ---- big parts: boxes in columns
    x, y, colw, ymax = 55.0, 25.0, 85.0, 0
    paper_h = 560.0 if len(parts) > 40 else 170.0
    for p in big:
        sym = re.sub(r'[^A-Za-z0-9_.-]', '_', p['ref'] + '_' + p['fpn'])[:60]
        names = {str(k): v for k, v in ESP_PINS.items()} if p['fpn'].startswith('ESP32-S3-WROOM') else {}
        body, pos, hh = box_symbol(sym, list(p['pads']), names)
        p['hh'] = hh
        ownlib.append(body % sym)
        libsyms['fanctl:' + sym] = body % ('fanctl:' + sym)
        if y + 2 * hh + 8 > paper_h:
            x, y = x + colw, 25.0
        cy = round((y + hh + 4) / 1.27) * 1.27
        place(p, 'fanctl:' + sym, round(x / 1.27) * 1.27, cy, 0, pos, lambda lx: 180 if lx < 0 else 0)
        y = cy + hh + 8
    # ---- two-pin parts: grid
    x0 = x + colw + 10
    gx, gy = x0, 25.0
    for p in small:
        dev, rot = [(d, r) for pat, d, r in DEVICE if re.match(pat, p['fpn'])][0]
        block, pins = device_symbol(dev)
        libsyms['Device:' + dev] = block
        place(p, 'Device:' + dev, round(gx / 1.27) * 1.27, round(gy / 1.27) * 1.27, rot, pins, lambda lx: 180 if lx < 0 else 0)
        gy += 10.16
        if gy > paper_h:
            gx, gy = gx + 62.0, 25.0
    width = gx + 60
    paper = next(pn for pn, w, h in (('A4', 297, 210), ('A3', 420, 297), ('A2', 594, 420), ('A1', 841, 594), ('A0', 1189, 841))
                 if w >= width and h >= paper_h + 30)
    title = ('(title_block (title %s) (comment 1 "Generated from the board netlist (gen/finalize.py): one symbol per part, '
             'pins wired by net labels.") (comment 2 "Checked against the board pin by pin with kicad-cli."))' % q(name))
    sch = ('(kicad_sch (version 20230121) (generator eeschema)\n  (uuid %s)\n  (paper %s)\n  %s\n  (lib_symbols\n%s\n  )\n%s\n'
           '  (sheet_instances (path "/" (page "1")))\n)\n'
           % (root, q(paper), title, '\n'.join(libsyms.values()), '\n'.join(out)))
    d = os.path.dirname(path)
    open(os.path.join(d, name + '.kicad_sch'), 'w').write(sch)
    open(os.path.join(d, name + '-symbols.kicad_sym'), 'w').write(
        '(kicad_symbol_lib (version 20220914) (generator fanctl)\n%s\n)\n' % '\n'.join(ownlib))
    open(os.path.join(d, 'sym-lib-table'), 'w').write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "fanctl")(type "KiCad")(uri "${KIPRJMOD}/%s-symbols.kicad_sym")(options "")(descr "Symbols of this board"))\n)\n' % name)
    pro = os.path.join(d, name + '.kicad_pro')
    pj = json.load(open(pro))
    pj['sheets'] = [[root, '']]
    json.dump(pj, open(pro, 'w'), indent=2)
    pcbnew.SaveBoard(path, b)
    return parts


def verify(path, parts):
    """Export the schematic's netlist and compare every pin with the board."""
    sch = path.replace('.kicad_pcb', '.kicad_sch')
    net = path.replace('.kicad_pcb', '.net')
    r = subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', net, sch], capture_output=True, text=True)
    assert os.path.exists(net), r.stdout + r.stderr
    txt = open(net).read()
    os.remove(net)
    got = {}
    for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "((?:[^"\\]|\\.)*)"\)([\s\S]*?)(?=\(net \(code|\Z)', txt):
        for n in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2)):
            got[(n.group(1), n.group(2))] = m.group(1)
    bad = []
    want = {(p['ref'], n): netname for p in parts for n, netname in p['pads'].items()}
    for k, w in want.items():
        g = got.get(k)
        if w:
            if g != w:
                bad.append((k, w, g))
        elif g is not None and not g.startswith('unconnected-'):
            bad.append((k, w, g))
    extra = set(got) - set(want)
    return len(want), bad, extra


if __name__ == '__main__':
    path = sys.argv[1]
    miss = fix_models(path)
    parts = build_schematic(path)
    miss |= fix_models(path)
    n, bad, extra = verify(path, parts)
    print(os.path.basename(path), '-', len(parts), 'parts,', n, 'pins compared,', len(bad), 'differences,', len(extra), 'extra pins;',
          '3D models missing for: %s' % sorted(miss) if miss else 'all 3D models found')
    for item in bad[:15]:
        print('   DIFF', item)
    sys.exit(1 if bad or extra else 0)
