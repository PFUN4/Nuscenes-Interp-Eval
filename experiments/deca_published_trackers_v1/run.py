"""Interpolation-off check on more published trackers.
Same protocol as deca_fastpoly_v1, on CenterPoint's published val detections (deca_fastpoly_v1/fastpoly_inputs:
ordered detections and scene first/last tokens), each tracker's official code with its own nuScenes config unchanged:
  * PM: Poly-MOT (IROS 2023), github.com/lixiaoyu2000/Poly-MOT
  * ST: SimpleTrack (ECCV-W 2022), github.com/TuSimple/SimpleTrack
  * MC: MCTrack (2024), github.com/megvii-research/MCTrack
Arms per tracker T, with devkit interpolation on (I1) and off (I0), 7 classes: T (its tracks as written) and T_RULE
(+ the hand-set fragment linker of sections 12/17). Paired scene bootstrap (10,000 resamples). Nothing is tuned.
Usage: run.py T [--root PATH];  run.py eval ARM SPLIT INTERP;  run.py extract NAME RESULT_JSON INTERP."""
import os, sys
from pathlib import Path
def _root():
    """Work folder holding PCP-MV/ and the experiment folders. --root PATH or $TRACKING_ROOT; default: two levels up."""
    if '--root' in sys.argv:
        i = sys.argv.index('--root'); os.environ['TRACKING_ROOT'] = sys.argv[i + 1]; del sys.argv[i:i + 2]
    r = Path(os.environ.get('TRACKING_ROOT') or Path(__file__).resolve().parents[1]).resolve()
    if not (r/'PCP-MV').is_dir(): sys.exit('pass --root PATH: the folder that contains PCP-MV/ (got %s)' % r)
    os.environ['TRACKING_ROOT'] = str(r); return r
def _out(name):
    p = _root()/name; p.mkdir(parents=True, exist_ok=True); return p
ROOT = _root(); OUT = _out('deca_published_trackers_v1')
import json, copy, subprocess, time
from collections import defaultdict
import numpy as np
from scipy.optimize import linear_sum_assignment
DATA = str(ROOT/'PCP-MV/data/nuscenes'); REL = ROOT/'PCP-MV/tools/nusc_tracking/res'
DETS = ROOT/'centerpoint_val/infos_val_10sweeps_withvelo_filter_True.json'
V1, V2 = ROOT/'deca_gapfill_v1', ROOT/'deca_gapfill_v2'
CLASSES = ['bicycle', 'bus', 'car', 'motorcycle', 'pedestrian', 'trailer', 'truck']
GATE = {'car': 4, 'truck': 4, 'bus': 5.5, 'trailer': 3, 'pedestrian': 1, 'motorcycle': 13, 'bicycle': 3}  # released tracker's
S_HI, MAX_AGE, PRED_DECAY = 0.3, 6, 0.5
P0, QD, RD = np.diag([0.5, 0.5, 1., 1.]), np.array([0.05, 0.05, 0.5, 0.5]), np.diag([0.1, 0.1, 0.5, 0.5])
B, BOOT_SEED = 10000, 20261215

# ------------------------------------------------------------------ devkit evaluation and per-scene extraction (as v1/v2)
_v1 = (V1/'run.py').read_text(); _v2 = (V2/'run.py').read_text()
exec(_v1[_v1.index('def evaluate(arm, split, interp):'):_v1.index("if len(sys.argv) == 5 and sys.argv[1] == 'eval':")])
exec(_v2[_v2.index('def extract(name, path, interp):'):_v2.index("if len(sys.argv) == 5 and sys.argv[1] == 'extract':")])
if len(sys.argv) == 5 and sys.argv[1] == 'eval':
    evaluate(sys.argv[2], sys.argv[3], int(sys.argv[4])); sys.exit()
if len(sys.argv) == 5 and sys.argv[1] == 'extract':
    extract(sys.argv[2], sys.argv[3], int(sys.argv[4])); sys.exit()

TP = ROOT/'third_party'; FP_PY = ROOT/'envs/fastpoly/bin/python'
TRK = sys.argv[1]; assert TRK in ('PM', 'ST', 'MC'), 'usage: run.py PM|ST|MC'

def rule_link(results, frames):
    info = {t: (s, f, ts) for t, s, f, ts in frames}
    tracks = defaultdict(list)
    for t, rows in results.items():
        s, f, ts = info[t]
        for i, r in enumerate(rows): tracks[s, r['tracking_name'], r['tracking_id']].append((f, ts, t, i))
    for v in tracks.values(): v.sort()
    by = defaultdict(list)
    for k in tracks: by[k[0], k[1]].append(k)
    succ = {}
    for (s, c), ks in by.items():
        cand = []
        for kx in ks:
            ox = tracks[kx][-1]; rx = results[ox[2]][ox[3]]; px, vx = np.array(rx['translation'][:2]), np.array(rx['velocity'][:2])
            for ky in ks:
                oy = tracks[ky][0]; g = oy[0] - ox[0] - 1
                if ky == kx or g < 0 or g > 6: continue
                ry = results[oy[2]][oy[3]]; py, vy = np.array(ry['translation'][:2]), np.array(ry['velocity'][:2])
                d = float(np.linalg.norm(py - (px + 0.5*(vx + vy)*(oy[1] - ox[1])))); dn = d/np.sqrt(1 + g)
                if dn <= 1.0: cand.append((kx, ky, -np.log(1 - min(dn, 1.)/2)))
        if not cand: continue
        ends = sorted({a for a, _, _ in cand}); starts = sorted({b for _, b, _ in cand})
        ie, is_ = {k: i for i, k in enumerate(ends)}, {k: i for i, k in enumerate(starts)}
        C = np.full((len(ends), len(starts)), 1e6)
        for a, b, w in cand: C[ie[a], is_[b]] = w
        for a, b in zip(*linear_sum_assignment(C)):
            if C[a, b] < 1e6: succ[ends[a]] = starts[b]
    label = {k: '%s:%s' % (k[1], k[2]) for k in tracks}; has_pred = set(succ.values()); joins = 0
    for k in tracks:
        if k in has_pred: continue
        cur = k
        while cur in succ: cur = succ[cur]; label[cur] = label[k]; joins += 1
    out = {t: [dict(r) for r in rows] for t, rows in results.items()}
    for k, obs in tracks.items():
        for o in obs: out[o[2]][o[3]]['tracking_id'] = label[k]
    return out, joins

def write(arm, res, meta):
    (OUT/arm).mkdir(exist_ok=True); json.dump(dict(results=res, meta=meta), open(OUT/arm/'tracking_result.json', 'w'))
def metrics(d):
    s = json.load(open(Path(d)/'metrics_summary.json'))['label_metrics']
    out = {c: dict(amota=s['amota'][c], ids=s['ids'][c], fp=s['fp'][c], fn=s['fn'][c]) for c in CLASSES}
    out['mean'] = dict(amota=float(np.mean([out[c]['amota'] for c in CLASSES]))); return out
def run_jobs(jobs, par):
    pending, live, bad = [j for j in jobs if not Path(j[3]).exists()], [], {}
    while pending or live:
        while pending and len(live) < par:
            n, argv, log, _ = pending.pop(0); Path(log).parent.mkdir(parents=True, exist_ok=True)
            live.append((n, subprocess.Popen(['nice', '-n', '19', sys.executable, __file__] + argv,
                                             stdout=open(log, 'w'), stderr=subprocess.STDOUT)))
        time.sleep(10)
        for n, p in list(live):
            if p.poll() is not None:
                live.remove((n, p)); print('JOB', n, 'exit', p.returncode, flush=True)
                if p.returncode: bad[n] = p.returncode
    assert not bad, 'jobs failed: %s' % bad

# ------------------------------------------------------------------ 1-2. tracks on CenterPoint val detections
base_val = json.load(open(REL/'tracking_result.json')); META = base_val['meta']; del base_val

# ------------------------------------------------------------------ 1. Fast-Poly inputs, built from the val frame list
base_val = json.load(open(REL/'tracking_result.json')); META = base_val['meta']; del base_val
val_frames, si = [], -1
for f in json.load(open(REL/'frames_meta.json'))['frames']:
    if f['first']: si += 1; fi = 0
    val_frames.append((f['token'], si, fi, f['timestamp'])); fi += 1
IN = ROOT/'deca_fastpoly_v1/fastpoly_inputs'
if not (IN/'val_centerpoint.json').exists():
    dets = json.load(open(DETS))
    assert set(dets['results']) >= {t for t, *_ in val_frames}, 'detections do not cover every val sample'
    first = [t for t, s_, f, _ in val_frames if f == 0]
    end = [val_frames[i][0] for i in range(len(val_frames)) if i + 1 == len(val_frames) or val_frames[i + 1][2] == 0]
    assert len(first) == len(end) == 150 and len(val_frames) == 6019
    json.dump(first, open(IN/'first_token.json', 'w')); json.dump(end, open(IN/'end_token.json', 'w'))
    json.dump(dict(results={t: dets['results'][t] for t, *_ in val_frames}, meta=dets['meta']), open(IN/'val_centerpoint.json.tmp', 'w'))
    os.replace(IN/'val_centerpoint.json.tmp', IN/'val_centerpoint.json'); del dets

# ------------------------------------------------------------------ 2. run the tracker (its own config)
RAW = OUT/('raw_' + TRK); RAW.mkdir(exist_ok=True)
def run_tracker():
    """Steps (cmd, cwd, extra env) and the path of the nuScenes-format result each tracker writes."""
    py = [str(FP_PY)]
    if TRK == 'PM':
        return [(py + ['test.py', '--nusc_path', DATA + '/', '--config_path', 'config/nusc_config.yaml',
                       '--detection_path', str(IN/'val_centerpoint.json'), '--first_token_path', str(IN/'first_token.json'),
                       '--result_path', str(RAW), '--eval_path', str(RAW/'own_eval') + '/'], TP/'Poly-MOT', {})], RAW/'results.json'
    if TRK == 'ST':      # 2 Hz key-frame setting (our detections are key-frame only), config giou.yaml as the README says
        st, d2 = TP/'SimpleTrack', OUT/'simpletrack_data_2hz'; pre = st/'preprocessing/nuscenes_data'
        env = {'PYTHONPATH': str(st)}; a = ['--raw_data_folder', DATA + '/', '--data_folder', str(d2) + '/', '--mode', '2hz']
        steps = [(py + [f + '.py'] + a, pre, env) for f in ('token_info', 'time_stamp', 'sensor_calibration', 'ego_pose', 'gt_info', 'raw_pc')]   # raw_pc: the loader opens it even when unused
        steps += [(py + ['detection.py'] + a + ['--det_name', 'cp', '--file_path', str(IN/'val_centerpoint.json'), '--velo'], pre, env),
                  (py + ['tools/main_nuscenes.py', '--name', 'SimpleTrack2Hz', '--det_name', 'cp', '--config_path', 'configs/nu_configs/giou.yaml',
                         '--result_folder', str(RAW), '--data_folder', str(d2) + '/', '--process', '8'], st, env),
                  (py + ['tools/nuscenes_result_creation.py', '--name', 'SimpleTrack2Hz', '--result_folder', str(RAW),
                         '--data_folder', str(d2) + '/'], st, env),
                  (py + ['tools/nuscenes_type_merge.py', '--name', 'SimpleTrack2Hz', '--result_folder', str(RAW)], st, env)]
        return steps, RAW/'SimpleTrack2Hz/results/results.json'
    if TRK == 'MC':      # its own converter (nuscenes_main, called with CenterPoint val instead of the hard-coded test set), then main.py
        mc = TP/'MCTrack'; base = OUT/'mctrack_base'; dets = OUT/'mctrack_dets'/'centerpoint'; dets.mkdir(parents=True, exist_ok=True)
        if not (dets/'val.json').exists(): os.symlink(IN/'val_centerpoint.json', dets/'val.json')
        cfg = mc/'config/nuscenes.yaml'; txt = cfg.read_text()
        assert 'DETECTIONS_ROOT: "data/base_version/nuscenes/"' in txt and 'DETECTOR: centerpoint' in txt and 'SPLIT: "val"' in txt
        link = mc/'data/base_version/nuscenes'; link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink() or link.exists(): link.unlink()     # always re-point: a stale link would feed another run's detections
        os.symlink(base, link); assert link.resolve() == base.resolve()
        conv = ("import sys; sys.path.insert(0, 'preprocess'); from convert_nuscenes import nuscenes_main; "
                "nuscenes_main(%r, %r, 'centerpoint', %r, 'val')" % (DATA + '/', str(dets.parent) + '/', str(base) + '/'))
        steps = [(py + ['-c', conv], mc, {}), (py + ['main.py', '--dataset', 'nuscenes', '-p', '8'], mc, {})]
        return steps, None        # main.py writes results/nuscenes/<timestamp>/results.json
    raise SystemExit(TRK)
if not (RAW/'results.json').exists():
    t0 = time.time(); steps, final = run_tracker()
    with open(OUT/('tracker_%s.log' % TRK), 'a') as lg:
        for cmd, cwd, env in steps:
            if TRK == 'MC' and cmd[1] == '-c' and (OUT/'mctrack_base'/'centerpoint'/'val.json').exists(): continue
            lg.write('STEP %s\n' % ' '.join(cmd[:2])); lg.flush()
            r = subprocess.run(['nice', '-n', '19'] + cmd, cwd=cwd, env=dict(os.environ, **env), stdout=lg, stderr=subprocess.STDOUT)
            assert r.returncode == 0, 'step failed (%d): %s; see tracker log' % (r.returncode, cmd[:2])
    if TRK == 'MC': final = max((TP/'MCTrack/results/nuscenes').glob('*/results.json'), key=os.path.getmtime)
    if final != RAW/'results.json': os.replace(final, RAW/'results.json')
    print('TRACKER %s done after %.0f s' % (TRK, time.time() - t0), flush=True)
    assert (RAW/'results.json').exists(), 'tracker wrote no results; see tracker log'
fp = json.load(open(RAW/'results.json'))['results']
assert set(fp) == {t for t, *_ in val_frames}
fp = {t: [dict(r, tracking_score=float(r['tracking_score'])) for r in rows if r['tracking_name'] in CLASSES] for t, rows in fp.items()}
write(TRK, fp, META)
fr, nj = rule_link(fp, val_frames); write(TRK + '_RULE', fr, META); del fr
print('TRACKS written; boxes %d; rule joins %d' % (sum(map(len, fp.values())), nj), flush=True); del fp

# ------------------------------------------------------------------ 3. official evaluations and per-scene tables
ARMS = (TRK, TRK + '_RULE')
BOOT = {'%s_I%d' % (a, i): (OUT/a/'tracking_result.json', i, OUT/a/('val_I%d' % i)) for a in ARMS for i in (1, 0)}
jobs = []
for a in ARMS:                     # CenterPoint-based tracks need ~10-15 GB per job
    for i in (1, 0):
        d = OUT/a/('val_I%d' % i); n = '%s_I%d' % (a, i)
        jobs.append(('eval %s I%d' % (a, i), ['eval', a, 'val', str(i)], d/'eval.log', d/'metrics_summary.json'))
        jobs.append(('extract ' + n, ['extract', n, str(OUT/a/'tracking_result.json'), str(i)], OUT/'boot'/n/'extract.log', OUT/'boot'/n/'per_scene.json'))
run_jobs(jobs, par=1)    # runs beside part B; keeps total memory under the 50 GB limit
M = {}
V = {}
for n, (_, _, d) in BOOT.items(): V[n] = metrics(d)
for n, r in V.items():
    print('VAL %-12s mean %.2f  ' % (n, 100*r['mean']['amota']) + ' '.join('%s %.2f' % (c[:4], 100*r[c]['amota']) for c in CLASSES), flush=True)

# ------------------------------------------------------------------ 4. paired scene bootstrap (v2's exact, vectorised AMOTA)
SRC = {}
L = 40; REC = np.linspace(0.1, 1, L).round(12)
TB = {}
for a in BOOT:
    sc = json.load(open((OUT/'boot'/a)/'per_scene.json')); TB[a] = {c: {s['token']: s for s in sc[c]} for c in CLASSES}
scenes = sorted(set.intersection(*[set(TB[a][c]) for a in BOOT for c in CLASSES])); K = len(scenes)
exec(_v2[_v2.index('def prep(a, c):'):_v2.index('PP = {(a, c): prep(a, c) for a in BOOT for c in CLASSES}')])
PP = {(a, c): prep(a, c) for a in BOOT for c in CLASSES}
for a, (_, _, d) in BOOT.items():
    off = json.load(open(Path(d)/'metrics_summary.json'))['label_metrics']['amota']
    dm = max(abs(off[c] - amota_vec(PP[a, c], np.ones(K))[0]) for c in CLASSES)
    print('VALIDATE %-12s max |official - recomputed| %.2e' % (a, dm), flush=True); assert dm < 2e-3
rng = np.random.default_rng(BOOT_SEED)
draws = {a: np.zeros((B, len(CLASSES))) for a in BOOT}
for b in range(B):
    w = np.bincount(rng.integers(0, K, K), minlength=K).astype(float)
    for a in BOOT:
        for k, c in enumerate(CLASSES): draws[a][b, k] = amota_vec(PP[a, c], w)[0]
point = {a: np.array([amota_vec(PP[a, c], np.ones(K))[0] for c in CLASSES]) for a in BOOT}
T = TRK
COMP = [(T+'_I1', T+'_I0'), (T+'_RULE_I1', T+'_I1'), (T+'_RULE_I0', T+'_I0'), (T+'_RULE_I1', T+'_RULE_I0')]
boot = {}
for a, b0 in COMP:
    key = '%s - %s' % (a, b0); r = {}
    for k, c in enumerate(CLASSES + ['mean']):
        if c == 'mean': d = 100*(draws[a].mean(1) - draws[b0].mean(1)); pt = 100*(point[a].mean() - point[b0].mean())
        else: d = 100*(draws[a][:, k] - draws[b0][:, k]); pt = 100*(point[a][k] - point[b0][k])
        r[c] = dict(delta=float(pt), ci95=[float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))], p_le_0=float(np.mean(d <= 0)))
    boot[key] = r; m = r['mean']
    print('BOOT %-26s mean %+.2f [%+.2f, %+.2f] p(<=0) %.4f | ' % (key, m['delta'], *m['ci95'], m['p_le_0']) +
          ' '.join('%s %+.2f' % (c[:4], r[c]['delta']) for c in CLASSES), flush=True)
json.dump(dict(tracker=TRK,
               rule_joins=nj, detections=str(DETS), val=V,
               point={a: dict(zip(CLASSES, map(float, v)), mean=float(v.mean())) for a, v in point.items()},
               bootstrap=boot, B=B, seed=BOOT_SEED, scenes=K), open(OUT/('summary_%s.json' % TRK), 'w'), indent=1)
print('DONE', flush=True)
