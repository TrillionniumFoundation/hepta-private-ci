"""Read-only audit of frozen source identity and retained hold receipts.

Does not import the candidate, solve a new QP, run quadrature, or execute a
scientific driver. KKT and ledger equalities are recomputed from saved values.
"""
import argparse
from decimal import Decimal
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source-dir', required=True, type=Path)
parser.add_argument('--proof', required=True, type=Path)
parser.add_argument('--result', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
ROOT = args.source_dir
EXPECTED = {
    'hold_budget.py': '24d1851bec24cefa9fd2cfe4d02a356ecf79948b',
    'qualify_hold.py': '981f67a86a0c52bddf5b85cfbff61f15a3447160',
    'HOLD_PROTOCOL.json': '7127d348c4e511cc8ea221b8a9fc2f80cfd547c7',
    'HOLD_SOURCE_FREEZE.json': '8638a4aabc16120f22615e42e85e4caf7d90735e',
}
checks = []
def check(value, label):
    checks.append({'label': label, 'passed': bool(value)})
    if not value:
        raise AssertionError(label)

identities = {}
for name, expected in EXPECTED.items():
    body = (ROOT/name).read_bytes()
    git = hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()
    check(git == expected, 'provided Git blob: '+name)
    identities[name] = {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(), 'git_blob': git}
proof = args.proof.read_bytes()
proof_git = hashlib.sha1(b'blob '+str(len(proof)).encode()+b'\0'+proof).hexdigest()
check(proof_git == '1d08961013444b3cff1208c65b1c7e0b65716fc8', 'confirmed current proof blob')
identities['HOLD_RISK_BUDGET_ZH.md'] = {'sha256': hashlib.sha256(proof).hexdigest(), 'git_blob': proof_git}
raw = args.result.read_bytes()
result_git = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
check(result_git == 'c05317bd652a6768e09abeedf5ae350aa817e38d', 'retained result original blob')
result = json.loads(raw)
protocol = json.loads((ROOT/'HOLD_PROTOCOL.json').read_text())
freeze = json.loads((ROOT/'HOLD_SOURCE_FREEZE.json').read_text())
check(result['source_freeze'] == freeze, 'result binds the complete freeze')
for name, digest in freeze['files'].items():
    check(hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, 'frozen file: '+name)
check(result['status'] == 'passed' and result['assertions'] == 302, 'original 302-check result summary')
check(len(result['coefficient_results']) == result['coefficient_cases'] == 12, 'coefficient result count')
check(len(result['traces']) == result['held_actions'] == 18, 'held record count')
check(len(result['rejections']) == result['rejection_cases'] == 32, 'rejection record count')
check(set(protocol['guard_names']).issubset(result['rejections']), 'declared rejection names present')
check(result['sampled_paths'] == result['time_stepped_sde_runs'] == result['owner_writes'] == 0,
      'no unobserved physical execution claim')

for case, observed in zip(protocol['coefficient_cases'], result['coefficient_results']):
    name, *rest = case
    beta, diffusion, reset, wait, cap, duration, sa, sb = map(F, rest[:-1])
    weight = rest[-1]
    k = max(F(0), cap-beta)/diffusion
    high = 1/reset+max(F(0), beta-cap)/(6*diffusion)
    if weight == 0 or sa == sb:
        regime = 'zero'
    elif duration <= wait:
        regime = 'single_event'
    elif high <= k or sa <= 1/(diffusion*(high-k)**2):
        regime = 'first_only'
    elif sb >= 1/(diffusion*(high-k)**2):
        regime = 'constant'
    else:
        regime = 'crossing'
    lo, hi = map(F, observed['interval'])
    reference = F(observed['independent_integral'])
    check(observed['case'] == name and observed['regime'] == regime, 'coefficient branch: '+name)
    check(F(observed['high_exact']) == high and F(observed['first_constant_exact']) == k,
          'exact bound constants: '+name)
    check(0 <= lo <= reference <= hi and hi-lo < F('1e-85'), 'retained reference inside interval: '+name)
    if regime == 'zero':
        check(lo == hi == 0, 'structural zero: '+name)
    if regime == 'constant':
        check(lo <= high*(sa-sb) <= hi, 'rational constant integral: '+name)
    if 'unrun_sum_comparison_lower' in observed:
        check(hi <= F(observed['unrun_sum_comparison_lower']), 'saved upper/lower sum comparison: '+name)

profiles = {p['name']: p for p in protocol['profiles']}
grouped = {name: [] for name in profiles}
for row in result['traces']:
    grouped[row['profile']].append(row)
for name, profile in profiles.items():
    rows = grouped[name]
    check(len(rows) == len(profile['nominals']), 'finite grid trace count: '+name)
    caps = list(map(F, profile['caps']))
    epsilon, delta = F(profile['epsilon']), F(profile['delta'])
    initial = F(rows[0]['balance_before_exact']) if rows else F(0)
    previous = initial
    spent = F(0)
    for index, row in enumerate(rows):
        label = name+'/'+str(index)
        coefficients = list(map(F, row['coefficient_upper_exact']))
        action = list(map(F, row['action_exact']))
        projected = list(map(F, row['projection']['action']))
        wanted = list(map(F, profile['nominals'][index]))
        metric = [1/(2*F(cell[1])) for cell in profile['cells']]
        allowance, before, after, charge = map(F, [row['allowance_exact'], row['balance_before_exact'],
                                                 row['balance_after_exact'], row['charge_exact']])
        check(before == previous and after == before-charge, 'ledger continuity and debit: '+label)
        check(0 <= charge <= allowance <= before, 'non-replenishing allowance: '+label)
        check(row['step'] == index and F(row['absolute_start_exact']) == F(profile['grid'][index])
              and F(row['absolute_end_exact']) == F(profile['grid'][index+1]), 'fixed absolute grid: '+label)
        check(F(row['root_delta_exact']) == delta and F(row['epsilon_exact']) == epsilon, 'root identity: '+label)
        check(list(map(F, row['nominal_exact'])) == wanted, 'frozen nominal values: '+label)
        check(all(c >= 0 for c in coefficients), 'nonnegative risk coefficients: '+label)
        check(sum((c*(u-a) for c,u,a in zip(coefficients,caps,action)),F(0)) == charge,
              'independent actual action debit: '+label)
        for j,(u,a,v,z) in enumerate(zip(caps,action,row['action'],projected)):
            check(F.from_float(float(u)) == u, 'exact binary64 cap: '+label+'/'+str(j))
            check(F.from_float(v) == a and -u <= z <= a <= u, 'actual representable upward action: '+label+'/'+str(j))
            if profile['weights'][j] == 0:
                check(coefficients[j] == 0, 'zero-weight exact coefficient: '+label+'/'+str(j))
        projection = row['projection']
        eta, bound = F(projection['multiplier']), F(projection['bound'])
        gradient = [-c for c in coefficients]
        dot = sum((g*z for g,z in zip(gradient,projected)),F(0))
        check(bound == allowance-sum((c*u for c,u in zip(coefficients,caps)),F(0)), 'risk halfspace sign: '+label)
        check(dot == F(projection['risk_dot']) and dot <= bound and eta >= 0 and eta*(dot-bound) == 0,
              'independent halfspace complementary slackness: '+label)
        for j,(h,z,m,g,u) in enumerate(zip(metric,projected,wanted,gradient,caps)):
            residual = h*(z-m)+eta*g
            okay = True if u == 0 else (residual >= 0 if z == -u else residual <= 0 if z == u else residual == 0)
            check(-u <= z <= u and okay, 'independent box normal-cone KKT: '+label+'/'+str(j))
        objective = sum((h*(z-m)**2/2 for h,z,m in zip(metric,projected,wanted)),F(0))
        check(objective == F(projection['objective']), 'independent objective identity: '+label)
        check(F(projection['minimum_dot']) == -sum((c*u for c,u in zip(coefficients,caps)),F(0)),
              'zero-debit upper action feasible: '+label)
        check(row['physical_execution_observed'] is False and row['owner_writes'] == 0,
              'record execution scope: '+label)
        spent += charge
        check(spent <= initial and initial <= epsilon, 'pathwise total debit within root balance: '+label)
        previous = after
    check(previous == initial-spent, 'profile final ledger: '+name)

report = dict(schema='hcsn-hold-v2-independent-saved-record-audit-v1', status='passed',
              audit_checks=len(checks), identities=identities, result_git_blob=result_git,
              prior_scientific_assertions=302, scientific_driver_invocations=0,
              candidate_function_calls=0, quadrature_calls=0, qp_solves=0,
              retained_coefficient_records=12, retained_action_records=18,
              source_files_verified=len(freeze['files']), checks=checks,
              scope='Static proof/source review and exact algebra on retained finite records; no new scientific run or owner qualification')
args.output.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('checks','identities')},indent=2))
