"""Read existing 177-world evidence; construct sparse affine policy constraints."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[variable] = '1'
import io
import resource
import signal
import sys
import time
import traceback
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
MATH = HERE.parent
sys.path.insert(0,str(MATH))
sys.path.insert(0,str(MATH/'risk159_v1'))
import io_tools as c
import core
import risk_graph as risk
import prepare_teacher


def reachable(law, keys, index, actions):
    active = [False]*len(keys)
    active[0] = True
    visits = 0
    for n,(physical,fee) in enumerate(keys):
        action = actions[n]
        if active[n] and action in (1,2,3):
            for probability,child,cost in law['edges'][physical][action]:
                visits += 1
                if probability:
                    target = index[(child,fee+cost)]
                    assert target > n
                    active[target] = True
    return active,visits


def scope():
    return dict(counts=Counter(),gaps=Counter(),aliases={},maximum_needed_squared=F(0),
                maximum_needed_witness=None,excluded_examples=[])


def update_scope(value,key,norm2,base,chosen,mask,comparisons,gap,world,n,radius2):
    value['counts']['states'] += 1
    value['counts']['teacher_action_'+str(chosen)] += 1
    value['gaps'][gap] += 1
    group = value['aliases'].setdefault(key,dict(count=0,actions=set(),edges={},baseq=base[1:4]))
    group['count'] += 1
    group['actions'].add(chosen)
    if group['baseq'] != base[1:4]:
        value['counts']['same_feature_different_parent_q_rows'] += 1
    for other,rhs,strict in comparisons:
        left,right = core.block(chosen),core.block(other)
        factor = 0 if left == right else (2 if left and right else 1)
        row_norm2 = factor*norm2
        value['counts']['comparisons'] += 1
        value['counts']['strict_comparisons'] += strict
        value['counts']['fixed_score_comparisons'] += factor == 0
        witness = [world,n,chosen,other]
        if core.excluded(rhs,row_norm2,radius2,strict):
            reason = 'fixed_decoder' if factor == 0 else 'radius'
            value['counts']['excluded_'+reason] += 1
            if len(value['excluded_examples']) < 16:
                value['excluded_examples'].append(dict(witness=witness,reason=reason,
                    rhs=str(rhs),norm_squared=str(row_norm2),strict=strict))
        if rhs > 0 and row_norm2:
            needed = rhs*rhs/row_norm2
            if needed > value['maximum_needed_squared']:
                value['maximum_needed_squared'] = needed
                value['maximum_needed_witness'] = dict(witness=witness,strict=strict)
        if factor or core.excluded(rhs,F(0),radius2,strict):
            core.alias_add(group['edges'],chosen,other,rhs,strict,witness)


def finish_scope(value):
    alias_counts = Counter()
    cycles = []
    for group in value['aliases'].values():
        alias_counts['feature_classes'] += 1
        if group['count'] > 1:
            alias_counts['multiple_row_feature_classes'] += 1
            alias_counts['rows_in_multiple_row_classes'] += group['count']
        if len(group['actions']) > 1:
            alias_counts['classes_with_different_teacher_actions'] += 1
        cycle = core.alias_cycle(group['edges'])
        if cycle:
            alias_counts['infeasible_shared_score_classes'] += 1
            alias_counts['rows_in_infeasible_classes'] += group['count']
            if len(cycles) < 16:
                cycles.append(cycle)
    return dict(counts=dict(value['counts']),teacher_gap_categories=dict(value['gaps']),
        aliases=dict(alias_counts),maximum_single_constraint_required_radius_squared=str(value['maximum_needed_squared']),
        maximum_single_constraint_witness=value['maximum_needed_witness'],
        exclusions=value['excluded_examples'],alias_cycles=cycles)


def stop(signum,frame):
    raise TimeoutError('frozen read-only audit resource limit')


def main():
    start_cpu,start_wall = time.process_time(),time.monotonic()
    p = c.load(HERE/'PROTOCOL.json')
    for filename,pin in p['sources'].items():
        c.read(HERE/filename,pin)
    root = MATH/'risk159_v1'
    previous = c.load(root/'PROTOCOL.json',p['risk_protocol'])
    for filename,pin in previous['source_files'].items():
        c.read(root/filename,pin)
    c.read(MATH/'io_tools.py',previous['shared_files']['io_tools.py'])
    prep = c.load(root/'PREPARATION_RESULT.json',p['preparation'])
    c.read(root/'EVALUATION_RESULT.json',p['evaluation'])
    c.read(root/'INDEPENDENT_VERIFICATION.json',p['verification'])
    output = Path(p['output'])
    output.mkdir(parents=True,exist_ok=False)
    c.save(output,'START.json',dict(protocol=c.pin(c.read(HERE/'PROTOCOL.json')),new_worlds=0,new_Actor=0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(240,260))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,)*2)
    signal.signal(signal.SIGXCPU,stop)
    signal.signal(signal.SIGALRM,stop)
    signal.alarm(300)
    result = dict(schema='hepta-risk159-affine-policy-audit-v1',completed=False,
        protocol=c.pin(c.read(HERE/'PROTOCOL.json')),new_worlds=0,new_Actor_calls=0,
        new_residual_head_forwards=0,new_teacher_or_value_DPs=0,new_gradients=0,new_fitted_parameters=0)
    counts,records = Counter(),[]
    all_states,union = scope(),scope()
    try:
        import numpy as np
        assert np.__version__ == '2.3.5'
        data = Path(previous['dataset_root'])
        dataset = c.load(data/'DATASET.json',previous['dataset'])
        assert len(dataset['cases']) == len(prep['cases']) == 177
        c.read(Path(previous['original_value_core']['file']),previous['original_value_core'])
        value_core = c.module(Path(previous['original_value_core']['file']),'policy_audit_original_core')
        parent = np.frombuffer(c.read(data/dataset['global_arrays']['out']['file'],dataset['global_arrays']['out']),dtype='<f8').reshape(76984,4)
        eta,radius2,small = F(previous['risk']['eta']),F(previous['fit']['radius'])**2,F(p['small_gap_threshold'])
        private = Path(previous['preparation_output'])
        norm_cache = {}
        for world_number,(original,entry) in enumerate(zip(dataset['cases'],prep['cases'])):
            assert original['name'] == entry['name']
            name = entry['name']
            if time.process_time()-start_cpu > 225:
                raise TimeoutError('pre-world reserve')
            c.save(output,'intents/'+name+'.json',dict(world=name,counts=dict(counts),
                feature_reconstruction_rows_bound=[0,entry['audit']['augmented_states']],
                fixed_decoder_score_rows_bound=[0,entry['audit']['augmented_states']]))
            result['unfinished_work_bounds'] = dict(world=name,
                feature_reconstruction_rows=[0,entry['audit']['augmented_states']],
                fixed_decoder_score_rows=[0,entry['audit']['augmented_states']],
                sparse_comparisons=[0,5*entry['audit']['augmented_states']])
            world = c.load(data/original['world']['file'],original['world'])
            saved = c.load(private/entry['case']['file'],entry['case'])
            keys = [(i,F(fee)) for i,fee in saved['keys']]
            index = {key:i for i,key in enumerate(keys)}
            teacher = bytes.fromhex(saved['teacher_actions_hex'])
            assert c.pin(teacher) == saved['teacher_actions']
            learned = value_core.parse_law(world['raw_laws']['learned'],world['states'],world['masks'])
            independent = value_core.parse_law(world['raw_laws']['independent'],world['states'],world['masks'])
            active_l,visits_l = reachable(learned,keys,index,teacher)
            active_i,visits_i = reachable(independent,keys,index,teacher)
            counts['positive_support_traversals'] += 2
            counts['support_edge_visits'] += visits_l+visits_i
            counts['teacher_reachable_learned'] += sum(active_l)
            counts['teacher_reachable_independent'] += sum(active_i)
            counts['teacher_reachable_union'] += sum(a or b for a,b in zip(active_l,active_i))
            hidden = np.load(io.BytesIO(c.read(data/original['features']['file'],original['features'])),allow_pickle=False)
            physical,phi = prepare_teacher.feature_rows(np,hidden,world,keys,eta)
            phi[phi == 0.0] = 0.0
            with np.load(io.BytesIO(c.read(private/entry['targets']['file'],entry['targets'])),allow_pickle=False) as z:
                lower,upper = z['lower'],z['upper']
            q0 = parent[original['start']+physical,:3]
            base = np.zeros((len(keys),6),dtype='<f8')
            base[:,1:4] = q0
            masks = np.asarray([world['masks'][i] for i,_ in keys],dtype=bool)
            posterior = [F(x) for x in world['raw_laws']['learned']['posterior']]
            rows,winners,others,strictness = [],[],[],[]
            for n,(i,fee) in enumerate(keys):
                chosen = teacher[n]
                assert masks[n,chosen]
                d = float(2*posterior[i]-1)
                shift = float(phi[n,51])
                base[n,4],base[n,5] = -d-shift,d-shift
                exact_base = tuple(F(float(x)) for x in base[n])
                key = phi[n].tobytes()
                if key not in norm_cache:
                    norm_cache[key] = sum((F(float(x))**2 for x in phi[n]),F(0))
                norm2 = norm_cache[key]
                comparisons = [(b,exact_base[b]-exact_base[chosen],b<chosen)
                               for b in range(6) if masks[n,b] and b != chosen]
                for b,rhs,strict in comparisons:
                    rows.append(n);winners.append(chosen);others.append(b);strictness.append(strict)
                _,exact_shift,_ = risk.terms(fee,eta)
                terminal = {0:F(0),4:-(2*posterior[i]-1)-exact_shift,5:2*posterior[i]-1-exact_shift}
                intervals = {a:(terminal[a],terminal[a]) if a in terminal else
                             (F(float(lower[n,a-1])),F(float(upper[n,a-1])))
                             for a in range(6) if masks[n,a]}
                if comparisons:
                    lo = intervals[chosen][0]-max(intervals[b][1] for b,_,_ in comparisons)
                    hi = intervals[chosen][1]-max(intervals[b][0] for b,_,_ in comparisons)
                    assert hi >= 0
                    gap = core.gap_category(lo,hi,small)
                else:
                    gap = 'only_one_legal_action'
                update_scope(all_states,key,norm2,exact_base,chosen,masks[n],comparisons,gap,name,n,radius2)
                if active_l[n] or active_i[n]:
                    update_scope(union,key,norm2,exact_base,chosen,masks[n],comparisons,gap,name,n,radius2)
            buffer = io.BytesIO()
            np.savez_compressed(buffer,phi=phi,base_scores=base,masks=masks,
                teacher=np.frombuffer(teacher,dtype='u1'),physical=physical.astype('<u4'),
                teacher_reachable_learned=np.asarray(active_l,dtype=bool),
                teacher_reachable_independent=np.asarray(active_i,dtype=bool),
                row=np.asarray(rows,dtype='<u4'),winner=np.asarray(winners,dtype='u1'),
                competitor=np.asarray(others,dtype='u1'),strict=np.asarray(strictness,dtype=bool))
            pin = c.save(output,'constraints/'+name+'.npz',buffer.getvalue(),binary=True)
            records.append(dict(name=name,world=original['world'],teacher_case=entry['case'],targets=entry['targets'],
                constraints=pin,rows=len(keys),comparisons=len(rows)))
            counts['reconstructed_feature53_rows'] += len(phi)
            counts['fixed_decoder_score_rows'] += len(phi)
            counts['sparse_comparisons'] += len(rows)
            counts['completed_worlds'] += 1
            c.save(output,'completed/'+name+'.json',dict(record=records[-1],counts=dict(counts)))
            result.pop('unfinished_work_bounds')
        result.update(completed=True,all_legal_states=finish_scope(all_states),
            teacher_reachable_union=finish_scope(union),evidence=records)
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),evidence=records)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-start_cpu,
            wall_seconds=time.monotonic()-start_wall,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(output,'RESULT.private.json',result)
        public = {k:v for k,v in result.items() if k != 'evidence'}
        public['private_result'] = c.pin(c.read(output/'RESULT.private.json'))
        public['constraint_manifest'] = c.pin(c.encoded(records))
        c.save(HERE,'RESULT.json',public)
    print(c.encoded(dict(completed=result['completed'],counts=dict(counts),CPU_seconds=result['CPU_seconds'])).decode())
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.exit(main())
