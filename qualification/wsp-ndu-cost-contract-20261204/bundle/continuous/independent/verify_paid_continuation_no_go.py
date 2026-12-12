"""Exact local witnesses for the stronger all-real-initial-cost obstruction.

Reads the ten frozen native outputs; no DP rerun, native forward or optimizer.
The original finite Q32 closure verdicts remain separate and unchanged.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math
import struct
import tarfile
import time

ROOT = Path('/workspace/scratch/30796b946204')
ARCHIVE = ROOT / 'native_ndu_gate/EXECUTION_EVIDENCE_V1.tar.xz'
ARCHIVE_SHA = 'c4efe6d0c198315520c009afcc35fcdb7d8f9f38f60eec7176f55f0423f0f09f'
CONTINUOUS_RESULT_SHA = '6b744b8e2c64753ad9cb7531b45ca1e5ea40e5aac1c580510a47d6474ca3e591'
S = 2**32


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def numbers(raw):
    b = bytes.fromhex(raw)
    need(len(b) % 8 == 0, 'F64 words')
    x = struct.unpack('<' + 'd' * (len(b)//8), b)
    need(all(math.isfinite(v) for v in x), 'finite words')
    return tuple(F(v) for v in x)


def exact_fee(raw):
    x, = numbers(raw)
    need(0 <= x <= 1, 'declared fee law')
    q, r = divmod(x.numerator*S, x.denominator)
    return q + int(2*r > x.denominator or (2*r == x.denominator and q % 2))


def witness(row):
    for label in ['baseline', 'candidate']:
        scores = numbers(row[label + '_scores_f64_le_hex'])
        need(max((a for a in range(6) if row['legal'][a]), key=lambda a:(scores[a], -a)) == row[label + '_action'], 'native action from actual scores')
    old, new = row['baseline_action'], row['candidate_action']
    if old not in (4, 5) or new not in (1, 2, 3):
        return None
    posterior = numbers(row['endpoint_f64_le_hex'])
    need(len(posterior) == 2 and 0 <= posterior[0] <= posterior[1] <= 1, 'endpoint band')
    win = posterior if old == 5 else (1-posterior[1], 1-posterior[0])
    branches = [e for e in row['branches'] if e['action'] == new]
    need(branches and row['legal'][new], 'candidate legal positive-support continuation')
    fees = [exact_fee(e['fee_f64_le_hex']) for e in branches]
    need(fees == [e['fee_q32'] for e in branches], 'exact Q32 fee reconstruction')
    minimum = min(fees)
    if minimum <= 0 or win[0] <= 0:
        return None
    cost_units = F(2*S) - F(minimum, 2)
    cost = cost_units / S
    need(0 <= cost < 2 and cost_units + minimum > 2*S, 'every candidate first branch saturates')
    gap = 2-cost
    baseline = (-1 + win[0]*gap, -1 + win[1]*gap)
    delta = (-win[1]*gap, -win[0]*gap)
    need(baseline[0] > -1 and delta[1] < 0, 'strictly negative exact upper difference')
    key = bytes.fromhex(row['state_key_hex'])
    need(sha(key) == row['state_sha256'] and json.loads(key) == row['state'], 'full state identity')
    finite_costs = {F(c['cost_q32']) for c in row['contexts']}
    return {'native_state_index':row['native_state_index'],'state_sha256':row['state_sha256'],
            'state':row['state'],'baseline_action':old,'candidate_action':new,
            'endpoint_f64_le_hex':row['endpoint_f64_le_hex'],
            'success_probability_interval':[str(x) for x in win],
            'first_branch_fees_q32':fees,'minimum_first_fee_q32':minimum,
            'initial_cost_q32_units':str(cost_units),'initial_cost':str(cost),
            'candidate_value_exact':'-1','baseline_value_interval':[str(x) for x in baseline],
            'delta_interval':[str(x) for x in delta],
            'initial_cost_present_in_original_finite_closure':cost_units in finite_costs,
            'world_complete_legal_closure_assumed_from_pinned_native_and_fraction_audit':True}


def main():
    start = time.monotonic()
    need(sha(ARCHIVE.read_bytes()) == ARCHIVE_SHA, 'retained evidence archive')
    continuous_raw = (ROOT / 'ndu_continuous_cost/RESULT.json').read_bytes()
    need(sha(continuous_raw) == CONTINUOUS_RESULT_SHA, 'stronger diagnostic report identity')
    continuous = json.loads(continuous_raw)
    need(continuous['status'] == 'COMPLETE' and len(continuous['cases']) == 10, 'all stronger-scope cases retained')
    stronger = {c['name']:c for c in continuous['cases']}
    output = []
    with tarfile.open(ARCHIVE, 'r:xz') as tar:
        execution = json.loads(tar.extractfile('execution-v1/EXECUTION.json').read())
        for case in execution['cases']:
            raw = tar.extractfile('execution-v1/' + case['response_path']).read()
            need(sha(raw) == case['response_sha256'], 'frozen native response')
            response = json.loads(raw); rows = []
            for wi, world in enumerate(response['quality']['worlds']):
                witnesses = [x for row in world['rows'] if (x := witness(row)) is not None]
                known = stronger[case['name']]['worlds'][wi]
                if witnesses:
                    need(known['status'] == 'FAIL_CERTIFIED_COUNTEREXAMPLE', 'independent structural obstruction agrees with full certificate failure')
                rows.append({'world_id':world['world_id'],'public_sha256':world['public_sha256'],
                    'eligible_states':len(witnesses),'all_witness_initial_costs_outside_original_finite_closure':all(not w['initial_cost_present_in_original_finite_closure'] for w in witnesses),
                    'simple_obstruction_explains_this_world':bool(witnesses),
                    'all_witnesses_sha256':sha(json.dumps(witnesses,sort_keys=True,separators=(',', ':')).encode()),
                    'first_in_native_state_order':witnesses[0] if witnesses else None,
                    'stronger_diagnostic_status':known['status'],
                    'original_world_finite_closure_accepted_unchanged':world['accepted']})
            need('identity' in case['name'] or any(w['eligible_states'] for w in rows), 'at least one sufficient witness in each changed case')
            output.append({'name':case['name'],'law':case['law'],'native_response_sha256':case['response_sha256'],
                'original_finite_quality_accepted_unchanged':case['accepted'],'worlds':rows})
    result = {'schema':'hepta.paid-continuation-continuous-cost-obstruction-witnesses.v1',
        'status':'PASS_STRUCTURAL_WITNESSES_VERIFIED','script_sha256':sha(Path(__file__).read_bytes()),
        'native_evidence_archive_sha256':ARCHIVE_SHA,'continuous_result_sha256':CONTINUOUS_RESULT_SHA,
        'construction':'C=2-f_min/2, using exact declared Q32 fees and sound native terminal posterior bounds',
        'diagnostic_selection':'Exhaustive action-pattern predicate on disclosed states; first witness reported in native order, no optimized model or new schedule',
        'cases':output,'new_model_forwards':0,'new_native_calls':0,'optimizer_calls':0,
        'interpretation':'Universal all-real-initial-cost dominance is impossible for each certified immediate-commit to positive-fee-continuation state. This does not negate finite legal-cost closure passes or imply impossibility for a different state/policy/objective.',
        'scope':'Normalized finite DAG, fixed cost-independent policy, nonnegative Q32 fees, unit discount, reward <=1 and utility max(-1,reward-total_cost).',
        'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()}
    path = ROOT / 'runtime_reference_owner_review/CONTINUOUS_COST_STRUCTURAL_WITNESSES.json'
    with path.open('x') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'status':result['status'],'path':str(path),'sha256':sha(path.read_bytes()),
                      'bytes':path.stat().st_size,'wall_seconds':result['wall_seconds'],
                      'case_counts':{c['name']:sum(w['eligible_states'] for w in c['worlds']) for c in output}}))


if __name__ == '__main__':
    main()
