"""E4 follow-up (20 Dec, after the run): Holm adjustment of the pre-registered one-sided H4 p-values over the 21
submissions. The pre-registration stated H4 per submission without a multiplicity rule; this adds the paper's usual
Holm family as a stricter reading. Reads summary_I1.json, writes h4_holm.json."""
import json
from pathlib import Path
D = Path(__file__).resolve().parent
a = json.load(open(D/'summary_I1.json'))
ps = sorted((v['gt']['boot']['p_H4'], k) for k, v in a.items()); m = len(ps); adj, prev = {}, 0.0
for i, (p, k) in enumerate(ps): prev = max(prev, min(1.0, (m - i)*p)); adj[k] = prev
out = {k: dict(S_ff=v['gt']['stats']['S_ff'], S_of=v['gt']['stats']['S_of'], ci=v['gt']['boot']['S_ff_minus_S_of_ci'],
               p=v['gt']['boot']['p_H4'], p_holm=adj[k]) for k, v in a.items()}
json.dump(dict(m=m, n_raw=sum(r['p'] < 0.05 for r in out.values()), n_holm=sum(r['p_holm'] < 0.05 for r in out.values()), rows=out),
          open(D/'h4_holm.json', 'w'), indent=1)
print('H4: %d of %d raw, %d after Holm' % (sum(r['p'] < 0.05 for r in out.values()), m, sum(r['p_holm'] < 0.05 for r in out.values())))
