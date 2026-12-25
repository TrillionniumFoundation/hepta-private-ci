"""Post-selection development diagnostics; never fits or changes the family."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import collections,gzip,json,math,resource,signal,sys,time,zipfile
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import io_tools as c
HERE=Path(__file__).resolve().parent
DATA=HERE/'development_inputs_v1'
MATERIALS=HERE.parent/'root/transfer/qp_originals/materials'

def quantiles(values):
    rows=sorted(values)
    return {str(p):str(rows[math.ceil((len(rows)-1)*p/100)]) for p in (0,50,90,95,100)} if rows else {}

def collect():
    rows={}
    for path in (HERE.parent/'root/runs/adam_shard0_v3/SHARD_RESULT.zip',HERE.parent/'root/runs/adam_shard1_v4/SHARD_RESULT.zip'):
        with zipfile.ZipFile(path) as z:
            summary=json.loads(z.read('SUMMARY.json'));assert summary['completed']
            for arm in summary['attempts']:
                raw=z.read(arm['result']['file']);assert c.pin(raw)=={k:arm['result'][k] for k in ('bytes','sha256')}
                item=json.loads(raw);action=z.read(item['actions']['file'])
                assert c.pin(action)=={k:item['actions'][k] for k in ('bytes','sha256')}
                rows[arm['id']]=dict(result=item,actions=np.frombuffer(action,dtype='u1'))
    assert len(rows)==44
    return rows

def main():
    start=time.process_time();out=HERE/'adam_failure_diagnosis_v1';out.mkdir(exist_ok=False)
    family=c.load(HERE/'CANDIDATE_FAMILY_FREEZE.json');assert family['selected_matched_Adam']=='e6'
    protocol=dict(schema='hepta-adam44-failure-diagnostic-v1',source=c.pin(c.read(Path(__file__))),
        family=c.pin(c.read(HERE/'CANDIDATE_FAMILY_FREEZE.json')),budget_CPU_seconds=180,
        operation='existing saved actions, exact parent-state advantages and existing optimizer traces only',
        family_mutation=False,new_worlds=0,new_model_forward_calls=0,new_gradient_steps=0,
        interpretation='development conditional all-state errors; no root performance or infeasibility claim')
    c.save(out,'START.json',protocol)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_CPU,(170,180))
    def expired(*unused):raise TimeoutError('fixed diagnostic budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(240)
    rows=collect();dataset=c.load(DATA/'DATASET.json')
    parent=np.frombuffer(c.read(DATA/dataset['global_arrays']['actions']['file'],dataset['global_arrays']['actions']),dtype='u1')
    bad={law:np.frombuffer(gzip.decompress(c.read(DATA/('inputs/BAD_'+law+'.u8.gz'))),dtype='u1').reshape(76984,6) for law in ('learned','independent')}
    needed={law:collections.defaultdict(set) for law in bad};bad_indices={}
    for name,item in rows.items():
        bad_indices[name]={}
        for law,mask in bad.items():
            indices=np.flatnonzero(mask[np.arange(76984),item['actions']]);bad_indices[name][law]=indices
            assert len(indices)==item['result']['gate']['bad_counts'][law]
            for i in indices:needed[law][int(i)].add(int(item['actions'][i]))
    sys.path.insert(0,str(MATERIALS/'evaluator'));import value_core as core,exact_graph as graph
    deficits={law:{} for law in bad};locations={};counts=collections.Counter()
    for case in dataset['cases']:
        low,high=case['start'],case['start']+case['states']
        relevant={law:[i for i in needed[law] if low<=i<high] for law in bad}
        if not any(relevant.values()):continue
        world=c.load(DATA/case['world']['file'],case['world'])
        for law,indices in relevant.items():
            if not indices:continue
            raw=world['raw_laws'][law]
            parsed=graph.posterior_canonical(core.parse_law(raw,world['states'],world['masks']),[F(x) for x in raw['posterior']])
            values,_,_,_=core.evaluate_policy(parsed,parent[low:high],set());counts['parent_DPs']+=1
            for global_index in indices:
                i=global_index-low;locations[global_index]=dict(world=case['name'],state_index=i,state_sha256=c.pin(c.encoded(world['states'][i]))['sha256'])
                for action in needed[law][global_index]:
                    q=parsed['rewards'][i][action] if action in (0,4,5) else sum((probability*(values[child]-fee) for probability,child,fee in parsed['edges'][i][action]),F(0))
                    deficit=values[i]-q;assert deficit>0
                    deficits[law][global_index,action]=deficit;counts['counterfactual_state_Qs']+=1
    report=summarize(rows,bad_indices,deficits,locations)
    signal.alarm(0);report.update(completed=True,counts=dict(counts),CPU_seconds=time.process_time()-start,
        family_unchanged=c.pin(c.read(HERE/'CANDIDATE_FAMILY_FREEZE.json'))==protocol['family'],scope=protocol['interpretation'])
    receipt=c.save(out,'RESULT.json',report);print(c.encoded(receipt).decode(),end='')

def summarize(rows,indices,deficits,locations):
    arms={};ending_growth=[];roots=0
    for name,item in rows.items():
        trace=item['result']['trace'];growth=[b['active_rows']-a['active_rows'] for a,b in zip(trace,trace[1:])]
        assert all(x>=0 for x in growth)
        stable=0
        for value in reversed(growth):
            if value:break
            stable+=1
        roots+=item['result']['gate']['actual_root_action']==item['result']['gate']['desired_root_action']
        ending_growth.append(sum(growth[-8:]));laws={}
        for law,ii in indices[name].items():
            entries=[(int(i),int(item['actions'][i])) for i in ii]
            magnitudes=[deficits[law][entry] for entry in entries]
            per_world=collections.Counter(locations[int(i)]['world'] for i in ii)
            worst=max(entries,key=lambda pair:deficits[law][pair]) if entries else None
            laws[law]=dict(unsafe_states=len(ii),affected_worlds=len(per_world),
                exact_parent_advantage_deficit_quantiles=quantiles(magnitudes),
                per_affected_world_count_quantiles=quantiles(list(per_world.values())),
                most_unsafe_world=per_world.most_common(1),
                worst_state=None if worst is None else dict(locations[worst[0]],action=worst[1],
                    exact_parent_advantage_deficit=str(deficits[law][worst]),root_reachability_not_inferred=True))
        arms[name]=dict(laws=laws,termination=item['result']['termination_reason'],
            last_trace=trace[-1],last_recorded_loss_is_before_last_update=True,
            interround_new_cut_counts=growth,last_8_interround_new_cuts=sum(growth[-8:]),
            trailing_interround_transitions_without_new_cuts=stable,
            maximum_active_rows=max(x['active_rows'] for x in trace),fixed_active_cap=item['result']['configuration']['max_active_rows'])
    return dict(schema='hepta-adam44-failure-diagnostic-result-v1',arms=arms,
        root_action_achieved=roots,all44_reached_round_budget=all(item['result']['termination_reason']=='fixed_round_budget_exhausted' for item in rows.values()),
        last_8_new_cut_count_quantiles=quantiles(ending_growth),
        final_safety_max_violation_quantiles=quantiles([item['result']['trace'][-1]['safety_max_violation'] for item in rows.values()]),
        final_root_max_violation_quantiles=quantiles([item['result']['trace'][-1]['root_max_violation'] for item in rows.values()]),
        unsafe_state_count_quantiles={law:quantiles([len(indices[name][law]) for name in rows]) for law in deficits},
        actual_Actor_forward_calls=0,new_cached_head_forward_calls=0,new_gradient_steps=0,new_worlds=0,
        limitations=['known11-target QP feasibility excludes a claim of original-domain impossibility',
            'positive extra training buffers make the surrogate stronger than the hard gate; surrogate feasibility is not proved',
            'trace growth documents discovery activity, not an optimality gap or proof that more steps will succeed',
            'all-state unsafe actions can be unreachable from roots; no end-to-end quality loss inferred from this diagnostic'])

if __name__=='__main__':main()
