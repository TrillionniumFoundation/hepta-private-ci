"""Seal all confirmation decisions, then evaluate exact full path distributions."""
from fractions import Fraction as F
import gzip
import json
import time
import numpy as np
import fresh512_core as core
from exact_budget import ExactBudget
from experiment_base import (ARMS, actor, save, physical_states, full_predictions,
    add_guards, q_bounds, canonical, structural_support, identity)


def seal(I,model,bodies,worlds,out,cost):
    policies = {n:actor(I,model,body) for n,body in bodies.items()}
    records = []
    for world in worlds:
        public = world['public']
        states,indices,masks = physical_states(I,public)
        predictions = full_predictions(policies,public,states,masks,cost)
        add_guards(predictions,masks,cost)
        assert set(predictions)==set(ARMS)
        parent_actions = predictions['parent']['actions']
        for name in ('joint','joint_gradient','analytic_joint','unknown_joint'):
            actual = predictions[name]['actions']
            assert np.array_equal(actual[parent_actions<4],parent_actions[parent_actions<4])
            assert np.all(actual[parent_actions>=4]>=4)
        support = structural_support(I,public,states,indices,parent_actions)
        folder = out/'confirmation'/str(world['world_index'])
        state_pin = save(folder/'physical.json.gz',gzip.compress(canonical({'states':states,'masks':masks,
            'parent_structural_support':support}).encode(),mtime=0))
        payload = {f'{name}_belief':predictions[name]['belief'] for name in ARMS}
        payload.update({f'{name}_actions':predictions[name]['actions'] for name in ARMS})
        payload.update({f'{name}_q':predictions[name]['q'] for name in bodies})
        payload['parent_bank'] = predictions['parent']['bank']
        payload['bounds'] = np.asarray([q_bounds(bank) for bank in predictions['parent']['bank']])
        path = folder/'full_forwards.npz'
        assert not path.exists()
        np.savez_compressed(path,**payload)
        pin = identity(path.read_bytes())
        records.append({'world_id':world['world_id'],'states':len(states),'forward_payload':pin,'physical_states':state_pin})
        if len(records)%16==0:
            print('confirmation actions sealed',len(records),'worlds',flush=True)
    save(out/'ALL_ACTIONS_SEALED_BEFORE_EVALUATION.json',{'worlds':records,
        'law_graphs_computed':0,'eval_law_access_for_candidate_creation':False})
    return policies['parent']


def json_value(x):
    if isinstance(x,np.ndarray): return x.tolist()
    if isinstance(x,(tuple,list)): return [json_value(y) for y in x]
    if isinstance(x,dict): return {k:json_value(v) for k,v in x.items()}
    return x


def evaluate(I,parent,worlds,out,cost):
    results = []
    sealed = json.loads((out/'ALL_ACTIONS_SEALED_BEFORE_EVALUATION.json').read_bytes())
    pins = {r['world_id']:r for r in sealed['worlds']}
    own = I.planning['OwnTableLaw'](parent,I.ctx)
    for world in worlds:
        folder = out/'confirmation'/str(world['world_index'])
        physical_raw = (folder/'physical.json.gz').read_bytes()
        assert identity(physical_raw)==pins[world['world_id']]['physical_states']
        assert identity((folder/'full_forwards.npz').read_bytes())==pins[world['world_id']]['forward_payload']
        physical = json.loads(gzip.decompress(physical_raw))
        states,masks = physical['states'],physical['masks']
        indices = {canonical(s):i for i,s in enumerate(states)}
        with np.load(folder/'full_forwards.npz',allow_pickle=False) as data:
            forwards = {k:data[k].copy() for k in data.files}
        world_result = {k:v for k,v in world.items() if k!='public'}
        world_result.update(states=len(states),laws={})
        for law_name,law_source in [('learned',own),('independent',I.ctx.law)]:
            cpu,wall = time.process_time(),time.perf_counter()
            oracle = I.ctx.Oracle(world['public'],law_source,parent.confusion)
            raw = json_value(I.law_graph(I.ctx,world['public'],states,indices,oracle))
            cost.setdefault('law_graphs',[]).append({'world_id':world['world_id'],'law':law_name,
                'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall})
            raw_posterior = np.asarray(raw['posterior'])
            covered = (raw_posterior>=forwards['bounds'][:,0])&(raw_posterior<=forwards['bounds'][:,1])
            support = physical['parent_structural_support']
            coverage = {'all_states':len(states),'covered_all_states':int(covered.sum()),
                'parent_structural_states':len(support),'covered_parent_structural_states':int(covered[support].sum()),
                'maximum_abs_bank_posterior_difference':float(np.max(abs(raw_posterior-forwards['parent_bank'][:,7]))),
                'numerical_margin_is_statistical_confidence':False}
            save(folder/law_name/'law_graph.json.gz',gzip.compress(canonical(raw).encode(),mtime=0))
            work = ExactBudget(operations=20000000,cpu_seconds=60,wall_seconds=120)
            counts = core.initial_counts()
            parsed = core.parse_law(raw,states,masks,work,counts)
            parent_actions = forwards['parent_actions'].tobytes()
            arm_results = {}
            for name in ARMS:
                record = core.complete_root(parsed,forwards[name+'_actions'].tobytes(),parent_actions,work,counts)
                record['brier'] = str(core.expected_root_brier(F(float(forwards[name+'_belief'][0])),parsed['posterior'][0],work))
                record['worst_payoff'] = min(record['payoff'],key=lambda r:F(r['payoff']))['payoff']
                record['valid'] = True
                if name=='parent':
                    coverage['parent_expected_uncovered_state_visits'] = str(sum(F(m) for i,m in record['occupancy'] if not covered[i]))
                save(folder/law_name/f'{name}.json.gz',gzip.compress(canonical(record).encode(),mtime=0))
                arm_results[name] = {k:v for k,v in record.items() if k not in ('occupancy','first_hit_nodes')}
            for name in ('joint','joint_gradient','analytic_joint','unknown_joint'):
                for field in ('calls','fees','completion','continuation'):
                    assert arm_results[name][field]==arm_results['parent'][field], (name,field)
            assert arm_results['unknown_joint']==arm_results['parent']
            world_result['laws'][law_name] = {'coverage':coverage,'arms':arm_results,'exact_cost':work.result(),'counts':counts}
        results.append(world_result)
        save(folder/'world_result.json.gz',gzip.compress(canonical(world_result).encode(),mtime=0))
        if len(results)%16==0:
            print('confirmation exact distributions',len(results),'worlds',flush=True)
    return results
