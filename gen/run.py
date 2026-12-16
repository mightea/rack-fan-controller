"""Build -> autoroute -> pour -> DRC for the main board rev H.  usage: run.py main_h [noroute]"""
import sys, os, re, importlib
sys.path.insert(0, os.path.dirname(__file__))
import pcbnew
import pcbgen

which = sys.argv[1]
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'kicad', which)
mod = importlib.import_module({'main_h': 'main_board_h'}[which])
d = mod.build(out)
print('built', d.path, len(d.parts), 'parts', len(d.nets), 'nets')
if 'noroute' not in sys.argv:
    tail = pcbgen.autoroute(d.path)
    print(tail[-600:])
    # add ground pours after routing
    b = pcbnew.LoadBoard(d.path)
    gnd = b.FindNet('GND')
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(gnd)
        o = z.Outline(); o.NewOutline()
        for x, y in [(0, 0), (d.w, 0), (d.w, d.h), (0, d.h)]:
            o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        z.SetLocalClearance(pcbnew.FromMM(0.3)); z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)   # SMD pads solid, through-hole pads with spokes
        z.SetThermalReliefGap(pcbnew.FromMM(0.3)); z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)
    if hasattr(mod, 'post_route'):
        mod.post_route(b)
    pcbnew.SaveBoard(d.path, b)
txt = pcbgen.fill_and_check(d.path)
if 'noroute' not in sys.argv and pcbgen.stitch_ground(d.path):
    txt = pcbgen.fill_and_check(d.path)
# The router sometimes leaves short stubs with a free end. Remove them, but only if nothing gets disconnected
# (a track that ends inside a wide track is also reported as "dangling" although it is connected).
import shutil
unconn = lambda t: int(re.search(r'Found (\d+) unconnected', t).group(1))
for _ in range(6):
    spots = [(float(x), float(y)) for x, y in re.findall(r'\[track_dangling\].*?@\(([\d.]+) mm, ([\d.]+) mm\)', txt, re.S)]
    if not spots or 'noroute' in sys.argv:
        break
    shutil.copy(d.path, d.path + '.bak')
    b = pcbnew.LoadBoard(d.path)
    kill = [t for t in b.GetTracks() if not t.IsLocked() and t.Type() == pcbnew.PCB_TRACE_T and any(
        min(abs(pcbnew.ToMM(p.x) - x) + abs(pcbnew.ToMM(p.y) - y) for p in (t.GetStart(), t.GetEnd())) < 0.01 for x, y in spots)]
    if not kill:
        break
    for t in kill:
        b.Remove(t)
    pcbnew.SaveBoard(d.path, b)
    new = pcbgen.fill_and_check(d.path)
    if unconn(new) > unconn(txt):
        shutil.copy(d.path + '.bak', d.path)
        txt = pcbgen.fill_and_check(d.path)
        print('kept', len(kill), 'track(s) reported as dangling: they are needed')
        break
    txt = new
    print('removed', len(kill), 'dangling stub(s)')
if os.path.exists(d.path + '.bak'):
    os.remove(d.path + '.bak')
m = re.findall(r'\*\* Found (\d+) (.*?) \*\*', txt)
print(m)
kinds = {}
for k in re.findall(r'^\[(\w+)\]', txt, re.M):
    kinds[k] = kinds.get(k, 0) + 1
print(kinds)

# complete the KiCad project: 3D model paths, schematic, footprint links (see finalize.py)
if 'noroute' not in sys.argv:
    import subprocess
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'finalize.py'), d.path])
