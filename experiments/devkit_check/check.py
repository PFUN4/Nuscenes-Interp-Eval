"""Integration check v2 for the devkit PR (branch commit 098dd46).
v1 failed before any comparison: upstream master's mot.py needs motmetrics==1.4.0, our environment has 1.1.3.
Here sdk/ is the PR branch exported with git archive, with ONLY eval/tracking/mot.py replaced by the installed
devkit's copy (motmetrics 1.1.3 compatible; event bookkeeping only). loaders.py and evaluate.py are the PR's.
Both arms: interpolate_predictions=False must equal our I0, and the default (True) must equal our I1 (official)."""
import sys, json, hashlib, subprocess
F = '/path/to/work'; S = F + '/deca_devkit_pr_check/sdk/python-sdk'
sys.path.insert(0, S)
for f in ('loaders.py', 'evaluate.py'):  # the PR's files, byte-identical to the branch
    a = open(S + '/nuscenes/eval/tracking/' + f, 'rb').read()
    b = subprocess.run(['git', '-C', F + '/nuscenes-devkit-pr', 'show', '098dd46:python-sdk/nuscenes/eval/tracking/' + f],
                       capture_output=True, check=True).stdout
    assert a == b, f
import nuscenes.eval.tracking.evaluate as E
assert E.__file__.startswith(S), E.__file__
from nuscenes.eval.common.config import config_factory
sub = F + '/deca_second_detector_v1/PUB'; M = ('amota', 'amotp', 'mota', 'tp', 'fp', 'ids')
ok = True
for interp, ref in ((False, 'val_I0'), (True, 'val_I1')):
    out = F + '/deca_devkit_pr_check/out_' + ref
    E.TrackingEval(config=config_factory('tracking_nips_2019'), result_path=sub + '/tracking_result.json', eval_set='val',
                   output_dir=out, nusc_version='v1.0-trainval', nusc_dataroot=F + '/PCP-MV/data/nuscenes',
                   verbose=False, interpolate_predictions=interp).main(render_curves=False)
    a = json.load(open(out + '/metrics_summary.json'))['label_metrics']
    b = json.load(open(sub + '/' + ref + '/metrics_summary.json'))['label_metrics']
    d = max(abs(a[m][c] - b[m][c]) for m in M for c in a['amota'])
    good = d <= 1e-12; ok &= good
    print(f'PR CHECK interpolate_predictions={interp} vs {ref}: max diff {d}', 'OK' if good else 'MISMATCH', flush=True)
print('PR CHECK ALL', 'OK' if ok else 'FAILED', flush=True)
sys.exit(0 if ok else 1)
