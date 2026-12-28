"""Describe the unavoidable per-state deficit certified by saved exact dual weights."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json
ROOT=Path(__file__).resolve().parent
def frac(x):return F(int(x[0],16),int(x[1],16))
def pack(x):return [hex(x.numerator),hex(x.denominator)]
source=(ROOT/'CERTIFICATES.private.json').read_bytes();cases=json.loads(source);results=[]
for case in cases:
    if not case['all_legal_actions_terminal']:continue
    weights={k:frac(v) for k,v in case['weights'].items()};total=sum(weights.values(),F(0))
    assert total>0 and all(v>=0 for v in weights.values())
    margins={int(a):frac(v) for a,v in case['weighted_margins'].items()}
    assert margins and all(v<0 for v in margins.values())
    delta=-max(margins.values())/total
    assert delta>0
    # For every randomized distribution, the normalized weighted deficit is
    # at least delta; therefore at least one individual law deficit is >=delta.
    results.append({'world':case['world'],'state_index':case['state_index'],
        'minimum_unavoidable_max_law_deficit_lower_bound_exact':pack(delta),
        'minimum_unavoidable_max_law_deficit_lower_bound':float(delta),
        'all_terminal_actions_have_identical_weighted_margin':len(set(margins.values()))==1})
out={'source_private_certificate_sha256':hashlib.sha256(source).hexdigest(),
    'formula':'delta = -max_legal_action sum_law lambda_law * (reward_law - envelope_law) / sum_law lambda_law',
    'conclusion':'For every randomized action distribution at this terminal state, at least one law value is below its envelope by at least delta. This does not prove root-only infeasibility.',
    'cases':results,'policy_selected':False,'new_actor_calls':0,'new_policy_DP':0,'new_solver_calls':0,
    'new_worlds':0,'new_entropy':0,'minimum_bound':min(x['minimum_unavoidable_max_law_deficit_lower_bound'] for x in results),
    'maximum_bound':max(x['minimum_unavoidable_max_law_deficit_lower_bound'] for x in results)}
(ROOT/'NORMALIZED_SEPARATION_BOUND.private.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:out[k] for k in ['minimum_bound','maximum_bound','policy_selected','new_actor_calls','new_policy_DP']}))
