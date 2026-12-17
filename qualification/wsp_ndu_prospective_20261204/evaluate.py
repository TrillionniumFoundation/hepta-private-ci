"""New-schedule evaluation with frozen scores, two specified laws and clipped costs."""
if not __debug__:
    raise RuntimeError('Assertions are required; optimized Python is not supported.')

from collections import defaultdict
from fractions import Fraction as F
import gzip
import json
from pathlib import Path
import sys
import time

from common import ROOT, encode, module, plan, save, sha

ZERO = (F(0), F(0))
SCALE = 1 << 32


def state_key(state):
    return json.dumps(state, sort_keys=True, separators=(',',':'), allow_nan=False)


def band(value):
    return {'lo':str(value[0]),'hi':str(value[1]),'display':[float(v) for v in value]}


def summary(items):
    values = list(items)
    return {'total':len(values),'nonnegative':sum(x[0] >= 0 for x in values),
        'strict_positive':sum(x[0] > 0 for x in values),'exact_zero':sum(x == ZERO for x in values),
        'strict_negative':sum(x[1] < 0 for x in values),
        'retention_unresolved':sum(x[0] < 0 <= x[1] for x in values),
        'all_nonnegative':all(x[0] >= 0 for x in values),
        'minimum_lower':str(min(x[0] for x in values)),'minimum_upper':str(min(x[1] for x in values))}


def evaluate_world(wi, public, responses, cfg, u, e, output):
    base = responses['joint']['worlds'][wi]
    rows = base['rows']; n = len(rows)
    assert 0 < n <= cfg['limits']['maximum_native_states_per_world']
    assert rows[0]['state'] == {'tick':0,'budget':3,'pending':None,'broken':False,'last_symbol':0,
        'last_reliability':.5,'history':[],'elapsed':0.,'charges':0.,'terminal':False,'submitted':None}
    actions = {}; original_actions = None
    for label, response in responses.items():
        current = response['worlds'][wi]
        assert current['public_sha256'] == base['public_sha256'] and len(current['rows']) == n
        actual, old = [], []
        for index, (row, baseline) in enumerate(zip(current['rows'], rows)):
            assert set(row) == set(baseline)
            assert all(row[k] == baseline[k] for k in row if k not in ('candidate_action','candidate_scores_f64_le_hex'))
            raw = bytes.fromhex(row['state_key_hex'])
            assert row['native_state_index'] == index and sha(raw) == row['state_sha256']
            assert json.loads(raw) == row['state'] and row['legal'] == e.legal(public,row['state'])
            for field, action_field, target in [('candidate_scores_f64_le_hex','candidate_action',actual),
                                                ('baseline_scores_f64_le_hex','baseline_action',old)]:
                scores = u.exact_float_words(row[field]); assert len(scores) == 6
                action = max((a for a, legal in enumerate(row['legal']) if legal),key=lambda a:(scores[a],-a))
                assert action == row[action_field]; target.append(action)
        actions[label] = tuple(actual)
        if original_actions is None: original_actions = tuple(old)
        assert tuple(old) == original_actions
    actions['original'] = original_actions
    indices = {state_key(row['state']):i for i,row in enumerate(rows)}
    assert len(indices) == n
    env = e.Environment(json.loads((ROOT/'sources/ENVIRONMENT_REFERENCE.json').read_bytes()),public)
    native_edges, ref_edges, native_post, ref_post = [], [], [], []
    for i, row in enumerate(rows):
        state = row['state']; history = tuple((v['observation_tick'],v['observation']) for v in state['history'])
        native_post.append(u.mass(row['verifier_endpoint_f64_le_hex']))
        ref_post.append(u.mass(e.band(env.posterior(state['tick'],history))))
        source = {}
        for b in row['branches']:
            k = (b['action'],b['next_native_state_index']);assert k not in source
            fee, = u.exact_float_words(b['fee_f64_le_hex']);probability = u.mass(b['normalized_probability_f64_le_hex'])
            assert 0 <= fee <= 1 and probability[0] > 0
            source[k] = (fee,probability)
        seen = set(); original_group = defaultdict(list); reference_group = defaultdict(list)
        for a in (1,2,3):
            if not row['legal'][a]:continue
            due = e.due(public,state,a)
            for outcome in ([None] if due is None else ['failure',0,1]):
                child = e.successor(public,state,a,outcome);j = indices[state_key(child)]
                assert rows[j]['state'] == child and child['tick'] > state['tick']
                key = (a,j);assert key not in seen;seen.add(key)
                fee,probability = source[key]
                assert fee == F(child['charges']-state['charges'])
                if due is None: reference_p = e.ONE
                else:
                    failure = e.point(public['failure_probability'])
                    reference_p = failure if outcome == 'failure' else e.mul(e.comp(failure),env.predictive(state['tick'],history)[outcome])
                cost = round(fee*SCALE)
                original_group[a].append((j,cost,probability))
                reference_group[a].append((j,cost,u.mass(e.band(reference_p))))
        assert seen == set(source)
        for group in list(original_group.values())+list(reference_group.values()):
            assert sum(p[0] for _,_,p in group) <= 1 <= sum(p[1] for _,_,p in group)
        native_edges.append(original_group);ref_edges.append(reference_group)
    reachable = {0};queue = [0]
    for i in queue:
        for group in native_edges[i].values():
            for j,_,_ in group:
                if j not in reachable:reachable.add(j);queue.append(j)
    assert len(reachable) == n
    policy_root = {}
    for name,choices in actions.items():
        support = {(0,0)};queue = [(0,0)]
        for i,c in queue:
            for j,fee,_ in native_edges[i].get(choices[i],[]):
                if (j,c+fee) not in support:support.add((j,c+fee));queue.append((j,c+fee))
        policy_root[name] = support
    results = []
    for law,edges,posterior in [('stored_native',native_edges,native_post),
                                ('normalized_CTMC_fitted_decoder',ref_edges,ref_post)]:
        domain = {(i,0) for i in range(n)};frontier = list(domain)
        for i,c in frontier:
            for group in edges[i].values():
                for j,fee,_ in group:
                    if (j,c+fee) not in domain:
                        domain.add((j,c+fee));frontier.append((j,c+fee))
                        assert len(domain) <= cfg['limits']['maximum_cost_contexts_per_world']
        order = sorted(domain,key=lambda p:(-rows[p[0]]['state']['tick'],p[0],p[1]))
        values = {};delta = {};names = ('original','belief_only','joint','v2')
        pairs = (('v2','original'),('v2','belief_only'),('v2','joint'),('joint','belief_only'))
        for name in names:
            for i,c in order:
                a = actions[name][i]
                if a in (0,4,5):v = u.affine(posterior[i],*u.coefficients(a,c))
                else:
                    branches = edges[i][a]
                    v = u.mix([p for _,_,p in branches],[values[name,j,c+f] for j,f,_ in branches])
                assert v[0] <= v[1];values[name,i,c] = v
        for new,old in pairs:
            for i,c in order:
                direct = u.minus(values[new,i,c],values[old,i,c]);a,b = actions[new][i],actions[old][i]
                if a in (0,4,5) and b in (0,4,5):
                    x,y = u.coefficients(a,c);z,w = u.coefficients(b,c)
                    coupled = u.affine(posterior[i],x-z,y-w)
                elif a == b:
                    branches = edges[i][a]
                    coupled = u.mix([p for _,_,p in branches],[delta[new,old,j,c+f] for j,f,_ in branches])
                else:coupled = direct
                result = max(direct[0],coupled[0]),min(direct[1],coupled[1])
                assert result[0] <= result[1];delta[new,old,i,c] = result
        comparisons = {}
        for new,old in pairs:
            negative = [{'state':i,'cost_raw':c,'state_sha256':rows[i]['state_sha256'],
                'state_value':rows[i]['state'],'new_action':actions[new][i],'old_action':actions[old][i],
                'delta':band(delta[new,old,i,c])} for i,c in sorted(domain) if delta[new,old,i,c][1] < 0]
            comparisons[new+'-'+old] = {'all_cost_contexts':summary(delta[new,old,i,c] for i,c in domain),
                'state_cost_zero':summary(delta[new,old,i,0] for i in range(n)),
                'root_delta':band(delta[new,old,0,0]),'negative_contexts':negative}
            if negative:
                worst = min(negative,key=lambda item:(F(item['delta']['hi']),item['state'],item['cost_raw']))
                i,c = worst['state'],worst['cost_raw'];trace = [];trace_status = 'STOP_WITHOUT_ACTION_DIVERGENCE'
                while actions[new][i] == actions[old][i] and actions[new][i] in (1,2,3):
                    a = actions[new][i]
                    certified = [edge for edge in edges[i][a] if delta[new,old,edge[0],c+edge[1]][1] < 0]
                    if not certified:
                        trace_status = 'NO_CERTIFIED_NEGATIVE_CHILD';break
                    j,fee,_ = min(certified,key=lambda edge:delta[new,old,edge[0],c+edge[1]][1])
                    trace.append({'state':i,'cost_raw':c,'shared_action':a,'child':j,'fee_raw':fee,
                        'child_delta':band(delta[new,old,j,c+fee])})
                    i,c = j,c+fee
                if actions[new][i] != actions[old][i]:trace_status = 'ACTION_DIVERGENCE'
                start_i,start_c = worst['state'],worst['cost_raw']
                comparisons[new+'-'+old]['minimal_witness'] = dict(worst,
                    actions={name:actions[name][start_i] for name in names},
                    values={name:band(values[name,start_i,start_c]) for name in names},
                    root_context_reachable={name:(start_i,start_c) in policy_root[name] for name in names},
                    root_state_reachable={name:any(s==start_i for s,_ in policy_root[name]) for name in names},
                    joint_minus_belief=band(delta['joint','belief_only',start_i,start_c]),
                    explanatory_trace={'status':trace_status,'state':i,'cost_raw':c,'new_action':actions[new][i],
                        'old_action':actions[old][i],'state_value':rows[i]['state'],'shared_action_trace':trace},
                    v2_scores_f64_le_hex=responses['v2']['worlds'][wi]['rows'][start_i]['candidate_scores_f64_le_hex'],
                    joint_scores_f64_le_hex=rows[start_i]['candidate_scores_f64_le_hex'])
        details = {'world':wi,'law':law,'native_states':n,'actions':actions,
            'rows':[{'state':i,'cost_raw':c,'values':{name:band(values[name,i,c]) for name in names},
                'deltas':{a+'-'+b:band(delta[a,b,i,c]) for a,b in pairs}} for i,c in sorted(domain)]}
        packed = gzip.compress(encode(details),compresslevel=1,mtime=0)
        detail_path = output/f'world_{wi}_{law}.json.gz'
        with detail_path.open('xb') as file:file.write(packed)
        results.append({'world':wi,'law':law,'native_states':n,'cost_contexts':len(domain),
            'comparisons':comparisons,'details_sha256':sha(packed),'details_path':detail_path.name,
            'root_values':{name:band(values[name,0,0]) for name in names},
            'v2_action_changes_from_joint':[{'state':i,'joint_action':a,'v2_action':b}
                for i,(a,b) in enumerate(zip(actions['joint'],actions['v2'])) if a != b]})
    return results


def main():
    preseed = sys.argv[1:] == ['--preseed-fixture']
    assert preseed or not sys.argv[1:]
    cfg,digest = plan('PRESEED_PLAN.json' if preseed else 'PLAN.json')
    directory = ROOT/('preseed' if preseed else 'native')
    inputs = json.loads((directory/'INPUTS.json').read_bytes())
    assert len(inputs['worlds']) == 2
    if not preseed:
        generation = json.loads((ROOT/'generated/GENERATION.json').read_bytes())
        assert generation['status'] == 'DRAW_COMPLETE' and generation['plan_sha256'] == digest
        assert len(generation['worlds']) == 2 and [w['split'] for w in generation['worlds']] == ['iid','ood']
        seed_raw = (ROOT/'generated/SEED.json').read_bytes();seed = json.loads(seed_raw)
        assert sha(seed_raw) == generation['seed_receipt_sha256']
        assert seed['plan_sha256'] == digest and seed['candidate_sha256'] == cfg['models']['v2']
        nonce = bytes.fromhex(seed['nonce_hex']);assert len(nonce) == 32
        seed_base = int(sha(b'hepta-v2-prospective-v1\0'+nonce+bytes.fromhex(digest)),16)
        assert str(seed_base) == seed['seed_base'] and seed['explicit_world_seed_entropy_draws'] == 1
        frozen = json.loads((ROOT/'FREEZE.json').read_bytes())
        assert frozen['plan_sha256'] == digest and frozen['monotonic_ns'] < seed['draw_monotonic_ns']
        original_protocol = json.loads((ROOT/'sources/hcsn/digital_joint_20261102/joint_protocol.json').read_bytes())
        assert json.loads((ROOT/'generated/CHALLENGE_PROTOCOL.json').read_bytes()) == dict(original_protocol,confirmation_seed_base=seed_base)
        assert inputs['worlds'] == [{'path':w['public_path'],'sha256':w['public_sha256']} for w in generation['worlds']]
        execution = json.loads((directory/'EXECUTION.json').read_bytes())
        assert execution['status'] == 'COMPLETE' and execution['plan_sha256'] == digest
        assert execution['binary_sha256'] == cfg['native_binary_sha256']
    responses = {}
    for name in ('belief_only','joint','v2'):
        identity = inputs['responses'][name];raw = (directory/identity['file']).read_bytes()
        assert sha(raw) == identity['sha256']
        response = json.loads(gzip.decompress(raw))
        assert response['candidate_sha256'] == cfg['models'][name]
        assert response['original_sha256'] == cfg['models']['original']
        assert response['source_identity'] == json.loads((ROOT/'sources/NATIVE_SOURCE_IDENTITY.json').read_bytes())
        assert response['external_hidden_scores_or_graphs_accepted'] is False and len(response['worlds']) == 2
        if not preseed:
            run = next(r for r in execution['runs'] if r['candidate'] == name)
            assert run['exit_code'] == 0 and run['response_gzip_sha256'] == sha(raw)
            assert run['response_sha256'] == sha(gzip.decompress(raw))
            assert run['request_sha256'] == response['request_sha256']
        responses[name] = response
    output = ROOT/('preseed-evaluation' if preseed else 'evaluation');output.mkdir(exist_ok=False)
    u = module('prospective_utility','sources/utility_math.py')
    e = module('prospective_environment','sources/environment_math.py')
    start,cpu = time.perf_counter(),time.process_time();worlds = []
    for wi,pin in enumerate(inputs['worlds']):
        raw = (ROOT/pin['path']).read_bytes();assert sha(raw) == pin['sha256']
        assert responses['joint']['worlds'][wi]['public_sha256'] == pin['sha256']
        worlds += evaluate_world(wi,json.loads(raw),responses,cfg,u,e,output)
    assert len(worlds) == 4
    primary = [w['comparisons']['v2-'+b]['all_cost_contexts'] for w in worlds for b in ('original','belief_only','joint')]
    negative = sum(s['strict_negative'] for s in primary);unknown = sum(s['retention_unresolved'] for s in primary)
    status = 'FAIL' if negative else ('INCOMPLETE' if unknown else 'PASS')
    result = {'schema':'hepta.v2-prospective-two-law-result.v1','status':status,'preseed_exposed_fixture':preseed,
        'plan_sha256':digest,'worlds':worlds,'primary_negative_context_count_with_comparator_multiplicity':negative,
        'primary_unresolved_context_count_with_comparator_multiplicity':unknown,'hidden_history_complete':False,
        'new_training_steps':0,'new_solver_calls':0,'new_native_calls_by_evaluator':0,
        'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-start}
    if preseed:
        assert status == 'PASS' and [(w['native_states'],w['cost_contexts']) for w in worlds] == [(442,3010),(442,3010),(350,2209),(350,2209)]
        assert all(w['comparisons']['v2-joint']['root_delta']['lo'] == w['comparisons']['v2-joint']['root_delta']['hi'] == '0' for w in worlds)
    save(output/'RESULT.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='worlds'}))


if __name__ == '__main__':
    main()
