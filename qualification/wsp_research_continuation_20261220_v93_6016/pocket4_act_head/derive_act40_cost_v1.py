"""After-only implication of saved exact row bounds; no tensor decoding."""
from pathlib import Path
from fractions import Fraction
import ast
import hashlib
import json
import os
import resource
import signal
import sys
import time

R = Path(__file__).resolve().parent
T, C = time.monotonic(), time.process_time()


def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def q(obj):
    return Fraction(int(obj['numerator']), int(obj['denominator']))


def encode(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator), 'display': float(x)}


def timeout(*unused):
    raise TimeoutError('five-second saved-output implication cap')


def main(expected):
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
    resource.setrlimit(resource.RLIMIT_AS, (128*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(max(0, 15-os.nice(0)))
    signal.signal(signal.SIGALRM, timeout); signal.alarm(5)
    raw = (R/'COST_IMPLICATION_FROZEN.json').read_bytes()
    assert pin(raw)['sha256'] == expected
    f = json.loads(raw)
    assert pin(Path(__file__).read_bytes()) == f['source']
    data = {name: (R/name).read_bytes() for name in f['inputs']}
    for name, value in data.items():
        assert pin(value) == f['inputs'][name]
    result = json.loads(data['actual_radius_v1/RESULT.json'])
    rows = json.loads(data['actual_radius_v1/PER_ROW.json'])['rows']
    assert result['status'] == 'COMPLETED' and pin(data['actual_radius_v1/PER_ROW.json']) == result['row_witness']
    assert len(rows) == 40 and [r['ordinal'] for r in rows] == list(range(32,72))
    nodes = [x for x in ast.parse(data['inputs/resident_model_source.py']).body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PROFILE' for t in x.targets)]
    assert len(nodes) == 1
    costs = {k.value: Fraction.from_float(ast.literal_eval(v)) for k,v in zip(nodes[0].value.keys,nodes[0].value.values) if isinstance(k,ast.Constant) and k.value in ('action_cost_wrong','action_cost_escalate')}
    assert costs == {'action_cost_wrong':Fraction(3), 'action_cost_escalate':Fraction(1,2)}
    totals = {}
    for support in ('64','256'):
        invariant = []
        for row in rows:
            margin = q(row['anchor_target_margin'])
            bound_squared = q(row['supports'][support]['maximum_margin_improvement_squared'])
            gap = q(row['supports'][support]['negative_margin_squared_minus_bound_squared'])
            assert gap == margin*margin-bound_squared
            if margin and gap > 0:
                invariant.append(row['ordinal'])
        totals[support] = {'invariant_rows':len(invariant),'ordinals':invariant,
                           'all40_invariant':len(invariant)==40}
    observed = sum(costs['action_cost_escalate'] if r['captured_original_action_class']==1 else (costs['action_cost_wrong'] if r['target']==1 else Fraction(0)) for r in rows)
    always_escalate = len(rows)*costs['action_cost_escalate']
    same = all(r['captured_original_action_class']==r['anchor_real_class_at_saved_hidden'] for r in rows)
    answer = {'schema':'wsp.ACT40.saved-radius-cost-implication.v1','status':'COMPLETED',
              'protocol':pin(raw),'source':f['source'],'inputs':f['inputs'],
              'after_only_not_new_preregistered_model_evaluation':True,
              'supports':totals,'captured_classes_equal_anchor_classes':same,
              'all_captured_classes_ACT0':all(r['captured_original_action_class']==0 for r in rows),
              'wrong_ACT_cost':encode(costs['action_cost_wrong']),
              'ESCALATE_cost':encode(costs['action_cost_escalate']),
              'captured_total_cost':encode(observed),'captured_mean_cost':encode(observed/len(rows)),
              'constant_ESCALATE_total_cost':encode(always_escalate),
              'constant_ESCALATE_mean_cost':encode(always_escalate/len(rows)),
              'captured_mean_cost_invariant_in_ideal_head_ball':same and totals['256']['all40_invariant'],
              'Bayes_ACT_correctness_threshold_if_probability_calibrated':encode(1-costs['action_cost_escalate']/costs['action_cost_wrong']),
              'constant_ESCALATE_is_arithmetic_control_not_admissible_weight_candidate':True,
              'balanced_ACT40_not_population_risk_estimate':True,
              'no_machine_F32_or_market_claim':True,
              'new_tensor_decode_model_optimizer_candidate_calls':0,
              'CPU_seconds_before_serialization':time.process_time()-C,
              'wall_seconds_before_serialization':time.monotonic()-T}
    for name,identity in f['inputs'].items(): assert pin((R/name).read_bytes())==identity
    out=R/'actual_cost_implication_v1';out.mkdir(mode=0o700,exist_ok=False)
    b=(json.dumps(answer,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (out/'RESULT.json').open('xb') as s:s.write(b);s.flush();os.fsync(s.fileno())
    assert (out/'RESULT.json').read_bytes()==b
    assert time.process_time()-C<2 and time.monotonic()-T<5
    print(json.dumps({'complete':True,'result':pin(b),'all40_invariant_both_supports':all(t['all40_invariant'] for t in totals.values()),'mean_cost':float(observed/len(rows)),'CPU_seconds_through_readback':time.process_time()-C,'wall_seconds_through_readback':time.monotonic()-T}),flush=True)
    signal.alarm(0)


if __name__ == '__main__':
    assert len(sys.argv)==2
    main(sys.argv[1])
