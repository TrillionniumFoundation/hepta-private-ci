import hashlib
import json
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'continuous_policy_repair_tv_bound_join_v1'
OUT.mkdir(exist_ok=True)


def read(path):
    return json.loads(path.read_text())


def pin(path):
    b = path.read_bytes()
    return {'path': str(path), 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()}


def f(p):
    return F(int(p[0]), int(p[1]))


def pair(v):
    return [str(v.numerator), str(v.denominator)]


def decimal(v):
    with localcontext() as c:
        c.prec = 45
        return str(Decimal(v.numerator) / Decimal(v.denominator))


strict_path = ROOT / 'continuous_policy_shared90_endpoint_repair_strict_real_v1/ROOT_NORMAL.json'
tv_path = ROOT / 'continuous_policy_root_subset_tv_independent_v1/ROOT_NORMAL.json'
s, t = read(strict_path), read(tv_path)
assert s['complete'] and t['complete'] and s['normal_exit_code'] == t['normal_exit_code'] == 0
assert s['all_three_roles_pass_original32_kappa_and24_guard']
assert t['new_upper_also_valid_for_original_LP_without_TV_rows']
ss = read(ROOT / 'continuous_policy_shared90_endpoint_repair_strict_real_v1/INPUT_FILES.json')['inputs']
tt = read(ROOT / 'continuous_policy_root_subset_tv_independent_v1/INPUT.json')['files']
for a, b in [('original_bundle', 'bundle'), ('prior_result', 'upper_result')]:
    assert all(ss[a][k] == tt[b][k] for k in ['path', 'bytes', 'sha256']), (a, b)
rows = []
assert [r['profile'] for r in s['profiles']] == [r['profile'] for r in t['profiles']]
for lower_row, upper_row in zip(s['profiles'], t['profiles']):
    low = f(lower_row['new_lower'])
    oldlow = f(lower_row['previous_lower'])
    oldhigh = f(lower_row['upper'])
    high = f(upper_row['selected_global_upper'])
    assert oldhigh == f(upper_row['previous_accepted_upper'])
    assert oldlow == f(upper_row['accepted_strict_lower_unchanged'])
    assert 0 <= oldlow <= low <= high <= oldhigh <= 1
    gap = high - low
    oldgap = oldhigh - oldlow
    rows.append({'profile': lower_row['profile'], 'previous_lower': pair(oldlow),
        'previous_upper': pair(oldhigh), 'new_lower': pair(low), 'new_upper': pair(high),
        'A_interval': lower_row['A_interval'], 'C_interval': lower_row['C_interval'],
        'C_minus_A_interval': lower_row['C_minus_A'], 'C_minus_B_interval': lower_row['C_minus_B'],
        'certified_optimality_gap_interval': {'lo': ['0', '1'], 'hi': pair(gap)},
        'lower_gain': pair(low-oldlow), 'upper_reduction': pair(oldhigh-high),
        'gap_upper_reduction_fraction': pair((oldgap-gap)/oldgap),
        'display_decimal_approximations_not_outward_bounds': {
            'lower': decimal(low), 'upper': decimal(high), 'gap_upper': decimal(gap),
            'C_minus_A_lower': decimal(f(lower_row['C_minus_A']['lo'])),
            'gap_upper_reduction_percent': decimal(100*(oldgap-gap)/oldgap)}})
record = {'schema': 'hepta.root.repair-tv-bound-join.v1', 'complete': True,
    'sources': {'strict_lower': pin(strict_path), 'strict_upper': pin(tv_path)},
    'same_original_catalogue_and_upper_problem_pins': True,
    'source_checkpoint': '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8',
    'scope': 'Original fixed eight-context72-node, real tanh/softmax shared115-F32-coefficient box4 head class with original32 kappa; lower also satisfies24 guards.',
    'profiles': rows, 'new_solver_model_or_kernel_executions': 0,
    'raw_science_or_old_receipts_modified': False,
    'new_TV_constraints_proved_responsible_for_upper_improvement': False,
    'global_optimality_proved': False, 'encoder_decoder_joint_training_complete': False,
    'actual_Torch_Hamilton16_or_fine64_law_proved': False}
(OUT / 'RESULT.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'result': pin(OUT / 'RESULT.json'), 'profiles': [{**r['display_decimal_approximations_not_outward_bounds'], 'profile': r['profile']} for r in rows]}, ensure_ascii=False))
