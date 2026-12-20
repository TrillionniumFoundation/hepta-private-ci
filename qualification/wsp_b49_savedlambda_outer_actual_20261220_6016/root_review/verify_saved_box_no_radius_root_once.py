"""Compare saved exact scalars. No original dual, norm, rows or models rerun."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import time

p = Path(__file__).resolve().parent
cpu0, wall0 = time.process_time(), time.monotonic()
def pinned(path, size, digest):
    raw = path.read_bytes()
    assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)
def frac(x): return Fraction(int(x['numerator']), int(x['denominator']))
def record(x): return {'numerator':str(x.numerator),'denominator':str(x.denominator)}

geometry = pinned(p/'recovery/original_records/RESTORED_GEOMETRY.json',7651,
    'e42efca4c72a755217ad25828b7b5af577212bb260edf165883108b2308e3f6e')
result = pinned(p.parent/'b49_savedlambda_outer_execution_v1/scientific/RESULT.json',13827,
    'bde586464bcd02a0383501c840c54b602488d36500c9a07c37577ba358b9a2a7')
full = frac(geometry['baseline_full196_to_R_squared'])
q = frac(geometry['fixed_Q147_to_R_squared'])
assert 0 <= q <= full < 1
answer = result['answer']
assert frac(answer['original_eta']) == Fraction(1,2)
assert answer['all_exact_reference_logits_inside_clip'] is True
assert answer['native_fixed_savedQ_theorem_domain_excluded'] is True
rows = []
for domain in answer['domains']:
    if not domain['name'].startswith(('C_', 'N_')):
        continue
    assert domain['stated_target_necessary_inclusion_established'] is True
    g = frac(domain['dual_lower_bound'])
    gap = 2*g - Fraction(81,4)
    assert gap > 0
    rows.append({'name':domain['name'],'dual_lower_bound':record(g),
        'twice_g_minus_eta_box_upper_bound':record(gap),
        'entire_eta_box_excluded_without_R4':True})
assert len(rows) == 2
out = {'schema':'wsp-root-saved-scalars-eta-box-without-radius-v1',
    'status':'EXACT_SAVED_SCALAR_COMPARISONS_PASSED',
    'baseline_full196_to_R_squared':record(full),'fixed_Q147_to_R_squared':record(q),
    'baseline_B49_squared_lt_one_from_nonnegative_Q':True,
    'dimension':49,'eta':record(Fraction(1,2)),
    'all_eta_box_points_twice_f_strictly_below':record(Fraction(81,4)),
    'proof':'||d0||<1 and ||x||2<=sqrt(49)/2=7/2 give 2f=||d0+x||2^2<81/4; weak duality gives 2f>=2g for any feasible point.',
    'domains':rows,'old_geometry_or_outer_RESULT_modified':False,
    'original_49_norm_terms_recomputed':0,'lambda_or_H_rows_read':0,
    'original_dual_recomputed':0,'solver_Actor_DP_training_calls':0,
    'scope':'same saved H,Q0..3,2271 protected labels,legal masks,first-legal order; ideal and specified native chain only; eta remains 1/2',
    'NumPy_Actor_exclusion_admitted':False,
    'CPU_seconds':time.process_time()-cpu0,'wall_seconds':time.monotonic()-wall0}
target=p/'ROOT_EXACT_ETA_BOX_NO_RADIUS_REVIEW.json'
with target.open('x') as f:
    json.dump(out,f,ensure_ascii=False,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({'status':out['status'],'domains':len(rows),'bytes':target.stat().st_size,
    'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'CPU_seconds':out['CPU_seconds']}))
