"""Shared helpers: build a KiCad 7 board from a parts table, autoroute, check, export."""
import json, os, subprocess, sys, csv, re, shutil
import pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM

LIB = '/usr/share/kicad/footprints/'
FR_JAR = os.environ.get('FREEROUTING_JAR', 'freerouting.jar')   # Freerouting 1.9.0 (https://github.com/freerouting/freerouting)


def mm(x, y):
    return VECTOR2I(FromMM(x), FromMM(y))


class Design:
    def __init__(self, name, w, h, outdir):
        self.name, self.w, self.h = name, w, h
        self.dir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.path = os.path.join(outdir, name + '.kicad_pcb')
        self.board = pcbnew.BOARD()
        self.nets = {}
        self.parts = []
        self.classes = {}

    # ---- nets
    def net(self, name):
        if name not in self.nets:
            ni = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    # ---- parts
    def add(self, ref, lib, fpname, value, x, y, rot=0, side='F', nets=None, lcsc='', mpn='',
            assemble='smt', anchor=None, hide_ref=False):
        """assemble: smt | tht (JLC through-hole) | hand (you solder) | dnp | none (mech)
        anchor: pad number that should land on (x, y) instead of the footprint origin."""
        fp = pcbnew.FootprintLoad(LIB + lib + '.pretty', fpname)
        assert fp is not None, (lib, fpname)
        fp.SetReference(ref)
        fp.SetValue(value)
        self.board.Add(fp)
        fp.SetPosition(mm(x, y))
        fp.SetOrientationDegrees(rot)
        if side == 'B':
            fp.Flip(fp.GetPosition(), True)
        if anchor is not None:
            if callable(anchor):
                ax, ay = anchor(fp)
            else:
                p = [p for p in fp.Pads() if p.GetNumber() == anchor][0].GetPosition()
                ax, ay = p.x, p.y
            pos = fp.GetPosition()
            fp.SetPosition(VECTOR2I(pos.x + FromMM(x) - ax, pos.y + FromMM(y) - ay))
        nets = nets or {}
        used = set()
        for pad in fp.Pads():
            n = nets.get(pad.GetNumber())
            if n:
                pad.SetNet(self.net(n))
                used.add(pad.GetNumber())
        missing = set(nets) - used
        assert not missing, (ref, 'pads not found', missing)
        if lcsc:
            fp.SetProperty('LCSC', lcsc)
        if mpn:
            fp.SetProperty('MPN', mpn)
        fp.SetProperty('Assembly', assemble)
        r = fp.Reference()
        r.SetTextSize(VECTOR2I(FromMM(0.8), FromMM(0.8)))
        r.SetTextThickness(FromMM(0.12))
        if hide_ref:
            r.SetVisible(False)
        fp.Value().SetVisible(False)
        self.parts.append(dict(ref=ref, fp=fp, lib=lib, fpname=fpname, value=value, lcsc=lcsc, mpn=mpn,
                               assemble=assemble, side=side))
        return fp

    def text(self, s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0, thick=None, mirror=None):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(mm(x, y))
        t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
        t.SetTextThickness(FromMM(thick or max(0.12, size * 0.15)))
        t.SetTextAngleDegrees(rot)
        if mirror is None:
            mirror = layer in (pcbnew.B_SilkS, pcbnew.B_Cu, pcbnew.B_Fab)
        t.SetMirrored(mirror)
        self.board.Add(t)
        return t

    def outline(self, r=1.5):
        w, h = self.w, self.h
        def line(x1, y1, x2, y2):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(mm(x1, y1)); s.SetEnd(mm(x2, y2))
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            self.board.Add(s)
        def arc(cx, cy, sx, sy, ang):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_ARC)
            s.SetCenter(mm(cx, cy)); s.SetStart(mm(sx, sy))
            s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
            s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
            self.board.Add(s)
        line(r, 0, w - r, 0); line(w, r, w, h - r); line(w - r, h, r, h); line(0, h - r, 0, r)
        arc(r, r, 0, r, 90); arc(w - r, r, w - r, 0, 90); arc(w - r, h - r, w, h - r, 90); arc(r, h - r, r, h, 90)

    def rect(self, x0, y0, x1, y1, layer=pcbnew.F_SilkS, width=0.15):
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(mm(*a)); s.SetEnd(mm(*b)); s.SetLayer(layer); s.SetWidth(FromMM(width))
            self.board.Add(s)

    def track(self, net, pts, width, layer=pcbnew.F_Cu):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(mm(x1, y1)); t.SetEnd(mm(x2, y2))
            t.SetWidth(FromMM(width)); t.SetLayer(layer); t.SetNet(self.net(net))
            t.SetLocked(True)
            self.board.Add(t)

    def via(self, net, x, y, dia=0.6, drill=0.3):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(mm(x, y)); v.SetWidth(FromMM(dia)); v.SetDrill(FromMM(drill))
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net(net)); v.SetLocked(True)
        self.board.Add(v)

    def zone(self, net, layer, pts=None, clearance=0.3, minw=0.25, prio=0, thermal=True):
        z = pcbnew.ZONE(self.board)
        z.SetLayer(layer)
        z.SetNet(self.net(net))
        pts = pts or [(0, 0), (self.w, 0), (self.w, self.h), (0, self.h)]
        o = z.Outline(); o.NewOutline()
        for x, y in pts:
            o.Append(FromMM(x), FromMM(y))
        z.SetLocalClearance(FromMM(clearance))
        z.SetMinThickness(FromMM(minw))
        z.SetAssignedPriority(prio)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(FromMM(0.3)); z.SetThermalReliefSpokeWidth(FromMM(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        self.board.Add(z)
        return z

    # ---- project file with net classes / rules
    def write_project(self):
        def nc(name, tw, cl, vd=0.6, vh=0.3):
            return {"bus_width": 12, "clearance": cl, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                    "name": name, "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": tw, "via_diameter": vd, "via_drill": vh, "wire_width": 6}
        classes = [nc("Default", getattr(self, "default_width", 0.25), 0.2)]
        patterns = []
        for cname, (tw, cl, vd, vh, nets) in self.classes.items():
            classes.append(nc(cname, tw, cl, vd, vh))
            for n in nets:
                patterns.append({"netclass": cname, "pattern": n})
        pro = {
            "board": {"design_settings": {
                "defaults": {},
                "rules": {"min_clearance": 0.15, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25,
                          "min_hole_to_hole": 0.25, "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1,
                          "min_silk_clearance": 0.0, "min_text_height": 0.7, "min_text_thickness": 0.1,
                          "min_through_hole_diameter": 0.3, "min_track_width": 0.15,
                          "min_via_annular_width": 0.13, "min_via_diameter": 0.5,
                          "solder_mask_to_copper_clearance": 0.0, "min_resolved_spokes": 1,
                          "allow_blind_buried_vias": False, "allow_microvias": False,
                          "use_height_for_length_calcs": True},
                "rule_severities": {"silk_over_copper": "ignore", "silk_overlap": "ignore",
                                    "silk_edge_clearance": "ignore", "lib_footprint_issues": "ignore",
                                    "lib_footprint_mismatch": "ignore", "text_height": "ignore",
                                    "text_thickness": "ignore", "footprint_type_mismatch": "ignore",
                                    "solder_mask_bridge": "warning"},
                "track_widths": [0.0, 0.25, 0.5, 1.0, 1.5], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}],
                "zones_allow_external_fillets": False}},
            "meta": {"filename": self.name + ".kicad_pro", "version": 1},
            "net_settings": {"classes": classes, "meta": {"version": 3}, "net_colors": None,
                             "netclass_assignments": None, "netclass_patterns": patterns},
            "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
            "sheets": [], "text_variables": {}}
        with open(os.path.join(self.dir, self.name + '.kicad_pro'), 'w') as f:
            json.dump(pro, f, indent=2)

    def save(self):
        self.write_project()
        json.dump(self.classes, open(self.path.replace('.kicad_pcb', '.classes.json'), 'w'))
        json.dump({'default_width': getattr(self, 'default_width', 0.25)}, open(self.path.replace('.kicad_pcb', '.rules.json'), 'w'))
        pcbnew.SaveBoard(self.path, self.board)


# ---------------------------------------------------------------- post steps (operate on files)
def load(path):
    """LoadBoard + apply net classes and design rules (the scripting loader ignores the .kicad_pro)."""
    b = pcbnew.LoadBoard(path)
    bds = b.GetDesignSettings()
    bds.m_MinClearance = FromMM(0.15); bds.m_TrackMinWidth = FromMM(0.15)
    bds.m_ViasMinSize = FromMM(0.5); bds.m_MinThroughDrill = FromMM(0.3)
    bds.m_CopperEdgeClearance = FromMM(0.3); bds.m_HoleClearance = FromMM(0.25)
    bds.m_HoleToHoleMin = FromMM(0.25); bds.m_ViasMinAnnularWidth = FromMM(0.13)
    bds.m_MinResolvedSpokes = 1
    ns = bds.m_NetSettings
    dn = ns.m_DefaultNetClass
    rules = path.replace('.kicad_pcb', '.rules.json')
    dw = json.load(open(rules))['default_width'] if os.path.exists(rules) else 0.25
    dn.SetTrackWidth(FromMM(dw)); dn.SetClearance(FromMM(0.2)); dn.SetViaDiameter(FromMM(0.6)); dn.SetViaDrill(FromMM(0.3))
    classes = json.load(open(path.replace('.kicad_pcb', '.classes.json')))
    for cname, (tw, cl, vd, vh, nets) in classes.items():
        nc = pcbnew.NETCLASS(cname)
        nc.SetTrackWidth(FromMM(tw)); nc.SetClearance(FromMM(cl)); nc.SetViaDiameter(FromMM(vd)); nc.SetViaDrill(FromMM(vh))
        ns.m_NetClasses[cname] = nc
        for n in nets:
            ni = b.FindNet(n)
            assert ni is not None, n
            ni.SetNetClass(nc)
    for code in ('DRCE_SILK_CLEARANCE', 'DRCE_OVERLAPPING_SILK', 'DRCE_LIB_FOOTPRINT_ISSUES', 'DRCE_LIB_FOOTPRINT_MISMATCH',
                 'DRCE_TEXT_HEIGHT', 'DRCE_TEXT_THICKNESS', 'DRCE_SILK_EDGE_CLEARANCE', 'DRCE_FOOTPRINT_TYPE_MISMATCH'):
        if hasattr(pcbnew, code):
            try:
                bds.m_DRCSeverities[getattr(pcbnew, code)] = pcbnew.RPT_SEVERITY_IGNORE
            except Exception as e:
                pass
    return b


def autoroute(path, passes=80):
    b = load(path)
    dsn = path.replace('.kicad_pcb', '.dsn'); ses = path.replace('.kicad_pcb', '.ses')
    for f in (dsn, ses):
        if os.path.exists(f): os.remove(f)
    assert pcbnew.ExportSpecctraDSN(b, dsn), 'DSN export failed'
    # KiCad's exporter files every net under kicad_default when classes are set by script: move them.
    classes = json.load(open(path.replace('.kicad_pcb', '.classes.json')))
    txt = open(dsn).read()
    i = txt.index('(class kicad_default'); j = txt.index('(circuit', i)
    head = txt[i:j]
    toks = head.split()
    for cname, (tw, cl, vd, vh, nets) in classes.items():
        for n in nets:
            assert n in toks or '"%s"' % n in toks, (n, 'not in DSN default class')
            toks = [t for t in toks if t not in (n, '"%s"' % n)]
        k = txt.index('(class %s\n' % cname)
        assert k > j
        txt = txt[:k] + '(class %s %s\n' % (cname, ' '.join(nets)) + txt[k + len('(class %s\n' % cname):]
    txt = txt[:i] + ' '.join(toks) + '\n      ' + txt[j:]
    open(dsn, 'w').write(txt)
    cmd = ['xvfb-run', '-a', 'java', '-jar', FR_JAR, '-de', dsn, '-do', ses, '-mp', str(passes), '-mt', '1']
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1500)
    tail = (r.stdout + r.stderr)[-1500:]
    assert os.path.exists(ses), 'no SES produced\n' + tail
    n = import_ses(b, ses)
    pcbnew.SaveBoard(path, b)
    return tail + '\nimported %d wires, %d vias' % n


def _sexp(text):
    tok = re.findall(r'\(|\)|"[^"]*"|[^\s()]+', text)
    def parse(i):
        out = []
        while i < len(tok):
            t = tok[i]
            if t == '(':
                sub, i = parse(i + 1); out.append(sub)
            elif t == ')':
                return out, i + 1
            else:
                out.append(t.strip('"')); i += 1
        return out, i
    return parse(0)[0][0]


def import_ses(b, ses):
    tree = _sexp(open(ses).read())
    routes = [x for x in tree if isinstance(x, list) and x[0] == 'routes'][0]
    res = [x for x in routes if isinstance(x, list) and x[0] == 'resolution'][0]
    k = {'um': 1e-3, 'mm': 1.0, 'mil': 0.0254}[res[1]] / float(res[2])   # -> mm
    netout = [x for x in routes if isinstance(x, list) and x[0] == 'network_out'][0]
    nw = nv = 0
    for net in netout[1:]:
        ni = b.FindNet(net[1])
        assert ni is not None, net[1]
        for item in net[2:]:
            if item[0] == 'wire':
                path = item[1]
                layer = b.GetLayerID(path[1]); width = float(path[2]) * k
                c = [float(v) * k for v in path[3:]]
                pts = list(zip(c[0::2], c[1::2]))
                for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                    t = pcbnew.PCB_TRACK(b)
                    t.SetStart(mm(x1, -y1)); t.SetEnd(mm(x2, -y2))
                    t.SetWidth(FromMM(width)); t.SetLayer(layer); t.SetNet(ni)
                    b.Add(t); nw += 1
            elif item[0] == 'via':
                m = re.search(r'_(\d+):(\d+)_um', item[1])
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(mm(float(item[2]) * k, -float(item[3]) * k))
                v.SetWidth(FromMM(int(m.group(1)) / 1000)); v.SetDrill(FromMM(int(m.group(2)) / 1000))
                v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(ni)
                b.Add(v); nv += 1
    return nw, nv


def fill_and_check(path):
    b = load(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    b = load(path)
    rpt = path.replace('.kicad_pcb', '_drc.rpt')
    pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = open(rpt).read()
    return txt


def stitch_ground(path, net='GND'):
    """A ground pour island on the top layer that holds pads but has no via or through-hole pad is cut off from
    the rest. Give each such island one via where both pours have room. Returns the number of vias added."""
    import math
    b = load(path)
    gnd = b.FindNet(net)
    zones = {z.GetLayer(): z for z in b.Zones() if z.GetNetCode() == gnd.GetNetCode()}
    if pcbnew.F_Cu not in zones or pcbnew.B_Cu not in zones:
        return 0
    top, bot = zones[pcbnew.F_Cu].GetFilledPolysList(pcbnew.F_Cu), zones[pcbnew.B_Cu].GetFilledPolysList(pcbnew.B_Cu)
    links = [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == gnd.GetNetCode()]
    links += [p.GetPosition() for fp in b.GetFootprints() for p in fp.Pads()
              if p.GetNetCode() == gnd.GetNetCode() and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    smd = [p for fp in b.GetFootprints() for p in fp.Pads()
           if p.GetNetCode() == gnd.GetNetCode() and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    ring = [(0, 0)] + [(0.6 * math.cos(a * math.pi / 6), 0.6 * math.sin(a * math.pi / 6)) for a in range(12)]
    added = 0
    for i in range(top.OutlineCount()):
        inside = lambda pt: top.Contains(pt, i)
        if any(inside(pt) for pt in links) or not any(inside(p.GetPosition()) for p in smd):
            continue
        bb = top.Outline(i).BBox()
        x0, x1, y0, y1 = ToMM(bb.GetLeft()), ToMM(bb.GetRight()), ToMM(bb.GetTop()), ToMM(bb.GetBottom())
        spot = None
        y = y0
        while y <= y1 and spot is None:
            x = x0
            while x <= x1:
                if all(inside(mm(x + dx, y + dy)) and bot.Contains(mm(x + dx, y + dy)) for dx, dy in ring):
                    spot = (x, y); break
                x += 0.25
            y += 0.25
        if spot:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(mm(*spot)); v.SetWidth(FromMM(0.6)); v.SetDrill(FromMM(0.3))
            v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(gnd)
            b.Add(v); added += 1
            print('  ground via added at (%.2f, %.2f)' % spot)
        else:
            print('  no room for a ground via in the island at x %.1f..%.1f y %.1f..%.1f' % (x0, x1, y0, y1))
    if added:
        pcbnew.SaveBoard(path, b)
    return added
