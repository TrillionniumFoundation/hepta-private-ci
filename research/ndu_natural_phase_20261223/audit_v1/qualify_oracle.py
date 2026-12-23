"""Synthetic arithmetic/source-interface checks, never natural data or a model."""
from copy import deepcopy
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import audit_oracle as audit
from audit_batches import verify_batch
from audit_codec import pair
from qualify_batches import build_fixture, decimal, encode, small_box


def endpoints(value):
    return [pair(v) for v in value]


def make_oracle(files):
    """Hand law: half quality 1, half 3/8; only the depth fee differs."""
    tree = json.loads(files['synthetic/tree_00.json'])
    with localcontext() as context:
        context.prec = 120
        common = ((-D(2)).exp()+(-D(11)/D(8)).exp())/2
        exact = [common*(D(charge)/D(64)).exp() for charge in (10,15,19)]
        boxes = [small_box(value) for value in exact]
        child = tuple((4*boxes[2][side]+12*boxes[1][side])/16 for side in (0,1))
        root = tuple((4*child[side]+12*boxes[0][side])/16 for side in (0,1))
        candidate = tuple((192*boxes[0][side]+156*boxes[1][side]+676*boxes[2][side])/1024
                          for side in (0,1))
        lower, upper = root[0],candidate[1]
        bound = small_box(-(decimal(lower)/decimal(upper)).ln())[1]
        exact_root = (768*exact[0]+192*exact[1]+64*exact[2])/1024
        exact_candidate = (192*exact[0]+156*exact[1]+676*exact[2])/1024
        hand = dict(relaxed=F(exact_root),candidate=F(exact_candidate),
                    quantized_regret=F((exact_candidate/exact_root).ln()))
    details = []
    for action in range(4):
        details.append(dict(public_history_sha256=tree['first_branches'][2*action]['public_key'],
            conditional_members=16,action_q_intervals=[endpoints(boxes[2]) for _ in range(4)]
                +[endpoints(boxes[1])],value_interval=endpoints(child)))
    details.append(dict(initial_public_sha256=tree['initial_public_sha256'],context_members=8,
        action_q_intervals=[endpoints(child) for _ in range(4)]+[endpoints(boxes[0])],
        value_interval=endpoints(root)))
    report = dict(schema='fixed-generator-public-feedback-dyadic-relaxation-v1',
        common_exponent_center='-1',eta='1',lower_relaxed_scaled_partition=pair(lower),
        candidate_scaled_partition_upper=pair(upper),quantized_ce_regret_upper=pair(bound),
        unquantized_ce_regret_upper=pair(bound+F(1,1 << 32)),initial_public_groups=1,
        continuation_details=details,shared_neural_policy_optimality_claimed=False,
        outer_generator_global_optimality_claimed=False,population_error_bound=None,
        work=dict(exp_terms=584*40,exp_squares=584,log_terms=192))
    return report,hand


def rejected(call):
    try:
        call()
    except (ValueError,KeyError):
        return
    raise AssertionError('Expected malformed synthetic oracle to be rejected')


def exhaustive(values):
    candidates = []
    for a in range(1,13):
        for b in range(1,14-a):
            for c in range(1,15-a-b):
                for d in range(1,16-a-b-c):
                    e = 16-a-b-c-d
                    if e >= 1:
                        candidates.append(sum((n*v for n,v in zip((a,b,c,d,e),values)),F(0))/16)
    assert len(candidates) == 1365
    return min(candidates)


def checks(rows):
    def passed(name):
        rows.append(dict(case=name,passed=True))
    files,packets,_,_ = build_fixture()
    batch = verify_batch(files.__getitem__,'synthetic',packets)
    report,hand = make_oracle(files)
    files['fixed_generator_oracle.json'] = encode(report)
    result = audit.verify_oracle(files.__getitem__,batch,'synthetic')
    assert result['public_decision_groups'] == 5 and result['action_intervals'] == 25
    assert result['initial_public_groups'] == 1 and result['leaves'] == 584
    assert result['total_count'] == 8192
    for name in ('relaxed','candidate'):
        lo,hi = (F(*map(int,v)) for v in result['independent_'+name+'_scaled_partition'])
        assert lo <= hand[name] <= hi
    assert F(*map(int,result['original_quantized_ce_regret_upper'])) >= hand['quantized_regret'] > 0
    passed('eight_context_public_aliasing_hand_depth_law_and_original_regret')
    menu = [(F(3,10),F(4,10)),(F(1,10),F(3,10)),(F(1,10),F(2,10)),
            (F(1,2),F(3,5)),(F(9,10),F(1))]
    assert audit.t16(menu) == tuple(exhaustive([v[side] for v in menu]) for side in (0,1))
    passed('integer16_operator_matches_all_1365_positive_integer_policies_with_ties')
    with localcontext() as context:
        context.prec = 120
        for ratio in (F(1),F(1,2),F(3,5),F(1,9),F(3,8192),F(1,16384)):
            lo,hi = audit.negative_log_ratio(ratio)
            point = F(-decimal(ratio).ln())
            assert lo <= point <= hi
            assert hi-lo < F(1,1 << 230)
    rejected(lambda:audit.negative_log_ratio(F(1,16385)))
    rejected(lambda:audit.negative_log_ratio(F(0)))
    rejected(lambda:audit.negative_log_ratio(F(1001,1000)))
    passed('exact_binary_log_reduction_endpoints_and_domain_against_decimal120')
    trees,roots,keys = audit._trees(files.__getitem__,'synthetic',batch)
    split_roots = [root if i < 4 else (root[0]+b'synthetic-root',root[1]) for i,root in enumerate(roots)]
    split_keys = [[split_roots[i]+(bytes([j//2]),b'synthetic-sign-'+bytes([j%2]))
                   for j in range(8)] for i in range(8)]
    split = audit.reconstruct(trees,split_roots,split_keys)
    original = audit.reconstruct(trees,roots,keys)
    assert split['initial_public_groups'] == 2 and len(split['details']) == 18
    assert split['relaxed'] == original['relaxed'] and split['candidate'] == original['candidate']
    assert sorted(v.get('conditional_members',v.get('context_members')) for v in split['details']) == [4]*18
    passed('two_root_groups_and_two_observations_per_action_preserve_correct_conditional_weights')

    def verify_mutation(name,change):
        changed = deepcopy(report); change(changed)
        altered = dict(files); altered['fixed_generator_oracle.json'] = encode(changed)
        rejected(lambda:audit.verify_oracle(altered.__getitem__,batch,'synthetic'))
        passed(name)

    verify_mutation('public_history_group_order_is_not_interchangeable',
        lambda r:r['continuation_details'].reverse())
    verify_mutation('hidden_context_members_cannot_replace_conditional_pairs',
        lambda r:r['continuation_details'][0].update(conditional_members=8))
    verify_mutation('missing_action_interval_rejected',
        lambda r:r['continuation_details'][0]['action_q_intervals'].pop())
    verify_mutation('false_action_interval_rejected',
        lambda r:r['continuation_details'][0]['action_q_intervals'].__setitem__(0,[['1','1'],['1','1']]))
    delta = F(1,1 << 120)
    def widen_value(r):
        value = r['continuation_details'][0]['value_interval']
        value[0] = pair(F(*map(int,value[0]))-delta)
    verify_mutation('valid_wider_value_still_requires_exact_original_t16_algebra',widen_value)
    def widen_root_action(r):
        root = r['continuation_details'][-1]
        value = root['action_q_intervals'][0]
        value[0] = pair(F(*map(int,value[0]))-delta)
        value[1] = pair(F(*map(int,value[1]))+delta)
        root['value_interval'] = endpoints(audit.t16([audit.original_box(v) for v in root['action_q_intervals']]))
        r['lower_relaxed_scaled_partition'] = root['value_interval'][0]
    verify_mutation('root_action_must_equal_actual_child_group_weighted_endpoints',widen_root_action)
    verify_mutation('L_must_equal_original_weighted_root_lower_values',
        lambda r:r.update(lower_relaxed_scaled_partition=pair(F(*map(int,r['lower_relaxed_scaled_partition']))-delta)))
    verify_mutation('candidate_upper_cannot_underestimate_true_fixed_policy_moment',
        lambda r:r.update(candidate_scaled_partition_upper=pair(F(*map(int,r['candidate_scaled_partition_upper']))-F(1,1024))))
    verify_mutation('regret_upper_cannot_be_replaced_by_zero',lambda r:r.update(quantized_ce_regret_upper=['0','1']))
    verify_mutation('unquantized_margin_is_exactly_two_Q32_half_errors',
        lambda r:r.update(unquantized_ce_regret_upper=pair(F(*map(int,r['quantized_ce_regret_upper']))+F(1,1 << 33))))
    verify_mutation('relaxation_is_not_a_shared_neural_optimality_claim',
        lambda r:r.update(shared_neural_policy_optimality_claimed=True))
    altered = dict(files); altered['synthetic/tree_07.json'] += b'\n'
    rejected(lambda:audit.verify_oracle(altered.__getitem__,batch,'synthetic'))
    passed('byte_identity_of_prior_validated_tree_required')
    altered = dict(files)
    first_name = trees[0]['payloads'][4]['original_file']['name']
    altered[first_name] = altered[first_name]+b'x'
    rejected(lambda:audit.verify_oracle(altered.__getitem__,batch,'synthetic'))
    passed('actual_observation_bytes_rebound_not_only_saved_public_hash')
    changed_batch = deepcopy(batch); changed_batch['context_indices'][0] = 15
    rejected(lambda:audit.verify_oracle(files.__getitem__,changed_batch,'synthetic'))
    passed('prior_bank_context_order_bound_again')
    assert not any(name in sys.modules for name in ('torch','numpy','scipy','neural_media_tree',
        'neural_media_model','neural_media_codecs','empirical_entropic_interval'))
    passed('no_producer_model_scientific_dependency_or_real_bank_imported')


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    destination = Path(parser.parse_args().output)
    if destination.exists():
        raise FileExistsError('Retain every prior oracle synthetic receipt')
    started, rows, error = time.monotonic(), [], None
    try:
        checks(rows)
    except BaseException as caught:
        error = dict(type=type(caught).__name__,message=str(caught),
            frames=[dict(file=Path(frame.filename).name,line=frame.lineno,function=frame.name)
                    for frame in traceback.extract_tb(caught.__traceback__)])
    root = Path(__file__).resolve().parent
    names = ('audit_oracle.py','qualify_oracle.py','ORACLE_AUDIT_PROTOCOL.json','audit_interval.py',
             'audit_batches.py','audit_tree.py','audit_codec.py','qualify_batches.py','qualify_codec_tree.py')
    report = dict(schema='natural-phase-independent-oracle-synthetic-qualification-v1',passed=error is None,
        checks=len(rows),results=rows,error=error,elapsed_seconds=time.monotonic()-started,
        python=platform.python_version(),sources={name:dict(bytes=len((root/name).read_bytes()),
            sha256=hashlib.sha256((root/name).read_bytes()).hexdigest()) for name in names},
        natural_bank_or_outputs_read=False,producer_imported=False,scientific_dependencies_imported=False,
        reference='Hand-derived two-quality/depth law, exhaustive integer16 menus, Decimal120 exp/ln',
        scope='Reader arithmetic/interface qualification, not a model-quality or training experiment.')
    with destination.open('x') as handle:
        json.dump(report,handle,sort_keys=True,indent=2); handle.write('\n')
    print(json.dumps({key:report[key] for key in ('passed','checks','error','elapsed_seconds')},sort_keys=True))
    return 0 if error is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
