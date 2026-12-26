"""Seven-label evaluation; parameters and complete actions precede independent law."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import io
import resource
import signal
import sys
import time
import traceback
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c
import policy
import risk_graph as r
import risk_summary as summary
from prepare_teacher import feature_rows


def local_bound(scores,mask,posterior,fee,eta,lower,upper):
    scale,shift,_ = r.terms(fee,eta)
    targets = [F(0),None,None,None,-(2*posterior-1)-shift,(2*posterior-1)-shift]
    error = F(0)
    for action,ok in enumerate(mask):
        if not ok:
            continue
        value = F(float(scores[action]))
        if action in (1,2,3):
            deviation = max(abs(value-F(float(lower[action-1]))),abs(value-F(float(upper[action-1]))))
        else:
            deviation = abs(value-targets[action])
        error = max(error,deviation)
    return summary.interval(2*scale*error)[1]


def occupancy_bound(law,augmented,actions,bounds,counts):
    occupancy = [F(0)]*len(actions)
    occupancy[0] = F(1)
    total = calls = F(0)
    edges = r.rebind(law,augmented['keys'],augmented['index'])
    for n,action in enumerate(actions):
        mass = occupancy[n]
        if not mass:
            continue
        calls += mass
        total += mass*F(float(bounds[n]))
        if action in (1,2,3):
            for probability,child,_ in edges[n][action]:
                occupancy[child] += mass*probability
                counts['regret_bound_forward_edges'] += 1
        counts['regret_bound_positive_states'] += 1
    counts['regret_bound_forward_passes'] += 1
    return total,calls


def from_saved(value):
    return dict(payoff={F(x):F(p) for x,p in value['payoff']},
                **{k:F(value[k]) for k in ('mean','calls','fees','completion')})


def interrupt(signum,frame):
    raise TimeoutError('frozen evaluation resource bound')


def main():
    start_cpu,start_wall = time.process_time(),time.monotonic()
    ep = c.load(HERE/'EVALUATION_PROTOCOL.json')
    for name,pin in ep['evaluation_sources'].items():
        c.read(HERE/name,pin)
    p = c.load(HERE/'PROTOCOL.json',ep['scientific_protocol'])
    for name,pin in p['source_files'].items():
        c.read(HERE/name,pin)
    for name,pin in p['shared_files'].items():
        c.read(HERE.parent/name,pin)
    work = Path(ep['output'])
    work.mkdir(exist_ok=False,parents=True)
    c.save(work,'START.json',ep)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(240,260))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,)*2)
    signal.signal(signal.SIGXCPU,interrupt)
    signal.signal(signal.SIGALRM,interrupt)
    signal.alarm(300)
    result = dict(schema='hepta-risk159-seven-label-evaluation-v1',completed=False,
        evaluation_protocol=c.pin(c.read(HERE/'EVALUATION_PROTOCOL.json')),
        new_worlds=0,new_full_Actor_calls=0,new_parameter_updates=0,
        production_adoption=False,confirmation_data_used=False)
    counts,action_records,evaluation_records = defaultdict(int),[],[]
    try:
        import numpy as np
        assert np.__version__ == '2.3.5'
        preparation = c.load(HERE/'PREPARATION_RESULT.json',ep['preparation'])
        assert preparation['completed'] and len(preparation['cases']) == 177
        fit_root = Path(ep['fit_root'])
        frozen = c.load(fit_root/'FITTED_PARAMETERS_FROZEN.json',ep['parameters_frozen'])
        assert frozen['all_parameter_candidates_complete'] and frozen['independent_law_consumed'] is False
        deltas = {}
        radius = F(p['fit']['radius'])
        for label,key in (('direct159','direct'),('adam159','adam')):
            entry = frozen[key]
            delta = np.frombuffer(c.read(fit_root/entry['file'],entry),dtype='<f8').reshape(3,53)
            assert np.isfinite(delta).all()
            assert sum((F(float(x))**2 for x in delta.ravel()),F(0)) <= radius*radius
            deltas[label] = delta
        c.save(work,'ALL_PARAMETERS_BEFORE_LAWS.json',dict(parameters=ep['parameters_frozen'],
            scientific_protocol=ep['scientific_protocol'],independent_law_numeric_reads=0))
        data = Path(p['dataset_root'])
        dataset = c.load(data/'DATASET.json',p['dataset'])
        prep_root = Path(p['preparation_output'])
        eta = F(p['risk']['eta'])
        arrays = {}
        for key,shape,dtype in (('out',(76984,4),'<f8'),('scores',(76984,6),'<f8'),('actions',(76984,),'u1')):
            entry = dataset['global_arrays'][key]
            arrays[key] = np.frombuffer(c.read(data/entry['file'],entry),dtype=dtype).reshape(shape)
        losses = dict(direct159=0.0,adam159=0.0)
        for case,prepared in zip(dataset['cases'],preparation['cases']):
            if time.process_time()-start_cpu > 225:
                raise TimeoutError('evaluation pre-case CPU reserve')
            name = case['name']
            c.save(work,'intents/actions_'+name+'.json',dict(name=name,phase='heads_and_bound',
                nonzero_head_rows_bound=[0,2*prepared['audit']['augmented_states']]))
            saved = c.load(prep_root/prepared['case']['file'],prepared['case'])
            world = c.load(data/case['world']['file'],case['world'])
            keys = [(i,F(fee)) for i,fee in saved['keys']]
            posterior = [F(x) for x in world['raw_laws']['learned']['posterior']]
            hidden = np.load(io.BytesIO(c.read(data/case['features']['file'],case['features'])),allow_pickle=False)
            physical,phi = feature_rows(np,hidden,world,keys,eta)
            part = slice(case['start'],case['start']+case['states'])
            with np.load(io.BytesIO(c.read(prep_root/saved['targets']['file'],saved['targets'])),allow_pickle=False) as target:
                lower,upper,residual = target['lower'],target['upper'],target['residual']
            actions = {label:bytearray(len(keys)) for label in p['labels']}
            actions['e6'] = bytearray(arrays['actions'][part][physical].tobytes())
            actions['exact_consistent_teacher'] = bytearray.fromhex(saved['teacher_actions_hex'])
            bound = np.zeros((len(keys),7))
            q0,old_scores = arrays['out'][part,:3],arrays['scores'][part]
            for n,(i,fee) in enumerate(keys):
                mask = world['masks'][i]
                assert actions['e6'][n] == int(np.argmax(np.where(mask,old_scores[i],-np.inf)))
                bound[n,0] = local_bound(old_scores[i],mask,posterior[i],fee,eta,lower[n],upper[n])
                for column,label in enumerate(p['labels']):
                    if label in ('e6','exact_consistent_teacher'):
                        continue
                    action,scores = policy.action(np,q0[i],old_scores[i,5],phi[n],posterior[i],mask,label,deltas.get(label))
                    actions[label][n] = action
                    bound[n,column] = local_bound(scores,mask,posterior[i],fee,eta,lower[n],upper[n])
                    counts['analytic_decoder_rows'] += 1
                    if label in deltas:
                        for a in range(3):
                            if mask[a+1]:
                                error = (scores[a+1]-q0[i,a])-residual[n,a]
                                losses[label] += error*error/(177*saved['legal_continuation_rows'])
                        counts['actual_residual_head_rows'] += 1
            buffer = io.BytesIO()
            np.save(buffer,bound,allow_pickle=False)
            bound_pin = c.save(work,'bounds/'+name+'.npy',buffer.getvalue(),binary=True)
            action_pin = c.save(work,'actions/'+name+'.json.gz',dict(name=name,
                actions={label:dict(hex=bytes(value).hex(),**c.pin(bytes(value))) for label,value in actions.items()},
                bound=bound_pin,prepared=prepared['case']))
            action_records.append(dict(name=name,actions=action_pin,bound=bound_pin))
            counts['completed_action_worlds'] += 1
        c.save(work,'ALL_ACTIONS_BEFORE_INDEPENDENT.json',dict(worlds=177,records=action_records,
            independent_law_numeric_reads=0,parameters=ep['parameters_frozen']))
        core_path = Path(p['original_value_core']['file'])
        c.read(core_path,p['original_value_core'])
        core = c.module(core_path,'risk159_evaluation_original_value_core')
        pools = {law:{label:defaultdict(F) for label in p['labels']} for law in ('learned','independent')}
        totals = {law:{label:dict(calls=F(0),fees=F(0),completion=F(0)) for label in p['labels']}
                  for law in ('learned','independent')}
        root_deltas = {law:{label:[] for label in p['labels']} for law in ('learned','independent')}
        learned_bounds = {label:F(0) for label in p['labels']}
        state_agreement = {label:0 for label in p['labels']}
        for case,prepared,record in zip(dataset['cases'],preparation['cases'],action_records):
            if time.process_time()-start_cpu > 225:
                raise TimeoutError('PMF pre-case CPU reserve')
            name = case['name']
            c.save(work,'intents/evaluation_'+name+'.json',dict(name=name,phase='both_law_PMF',
                PMF_call_bound=[0,12],independent_law_gate='all177actions_and_both_parameters_sealed'))
            saved = c.load(prep_root/prepared['case']['file'],prepared['case'])
            world = c.load(data/case['world']['file'],case['world'])
            action_data = c.load(work/record['actions']['file'],record['actions'])
            keys = [(i,F(fee)) for i,fee in saved['keys']]
            augmented = dict(keys=keys,index={key:n for n,key in enumerate(keys)})
            actions = {label:bytes.fromhex(action_data['actions'][label]['hex']) for label in p['labels']}
            for label,action in actions.items():
                assert c.pin(action) == {k:action_data['actions'][label][k] for k in ('bytes','sha256')}
                assert len(action) == len(keys)
                state_agreement[label] += sum(a == b for a,b in zip(action,actions['exact_consistent_teacher']))
            bound = np.load(io.BytesIO(c.read(work/record['bound']['file'],record['bound'])),allow_pickle=False)
            assert bound.shape == (len(keys),7) and np.isfinite(bound).all() and (bound >= 0).all()
            own = core.parse_law(world['raw_laws']['learned'],world['states'],world['masks'])
            entry = dict(name=name,actions=record['actions'],laws={},full_PMFs={})
            for law_name in ('learned','independent'):
                law = own if law_name == 'learned' else core.parse_law(
                    world['raw_laws']['independent'],world['states'],world['masks'])
                counts['law_parses'] += 1
                if law_name == 'independent':
                    counts['independent_law_numeric_reads'] += 1
                    for i in range(len(world['states'])):
                        for action in (1,2,3):
                            if world['masks'][i][action]:
                                assert sorted((j,f) for _,j,f in own['edges'][i][action]) == sorted(
                                    (j,f) for _,j,f in law['edges'][i][action])
                posterior = [F(x) for x in world['raw_laws'][law_name]['posterior']]
                local = {}
                pmf_cache = {}
                entry['full_PMFs'][law_name] = {}
                for column,label in enumerate(p['labels']):
                    if law_name == 'learned' and label in ('e6','exact_consistent_teacher'):
                        pmf = from_saved(saved['parent_PMF'] if label == 'e6' else saved['teacher_PMF'])
                        counts['prepared_PMF_reuses'] += 1
                    elif actions[label] in pmf_cache:
                        pmf = pmf_cache[actions[label]]
                        counts['identical_action_PMF_reuses'] += 1
                    else:
                        pmf = r.policy_pmf(law,posterior,augmented,actions[label],counts)
                    pmf_cache[actions[label]] = pmf
                    entry['full_PMFs'][law_name][label] = dict(
                        payoff=[[str(reward),str(mass)] for reward,mass in sorted(pmf['payoff'].items())],
                        **{k:str(pmf[k]) for k in ('mean','calls','fees','completion')})
                    local[label] = summary.metrics(pmf['payoff'],pmf['calls'],eta)
                    local[label].update(fees=pmf['fees'],completion=pmf['completion'])
                    if law_name == 'learned':
                        upper,forward_calls = occupancy_bound(law,augmented,actions[label],bound[:,column],counts)
                        assert forward_calls == pmf['calls']
                        local[label]['greedy_regret_bound'] = upper
                        learned_bounds[label] += upper/177
                    for reward,mass in pmf['payoff'].items():
                        pools[law_name][label][reward] += mass/177
                    for key in ('calls','fees','completion'):
                        totals[law_name][label][key] += pmf[key]/177
                for label in p['labels']:
                    gap = local['exact_consistent_teacher']['F_eta']-local[label]['F_eta']
                    local[label]['teacher_gap'] = gap
                    if law_name == 'learned':
                        assert 0 <= gap <= local[label]['greedy_regret_bound']
                    root_deltas[law_name][label].append(local[label]['mean']-local['e6']['mean'])
                entry['laws'][law_name] = {label:summary.display(value) for label,value in local.items()}
            evaluation_records.append(c.save(work,'evaluation/'+name+'.json.gz',entry))
            counts['completed_evaluation_worlds'] += 1
        metrics = {}
        for law_name in ('learned','independent'):
            metrics[law_name] = {}
            for label in p['labels']:
                value = summary.metrics(pools[law_name][label],totals[law_name][label]['calls'],eta)
                value.update(totals[law_name][label])
                metrics[law_name][label] = value
            teacher = metrics[law_name]['exact_consistent_teacher']
            for label in p['labels']:
                metrics[law_name][label]['teacher_gap'] = teacher['F_eta']-metrics[law_name][label]['F_eta']
                if law_name == 'learned':
                    metrics[law_name][label]['greedy_regret_bound'] = learned_bounds[label]
        changes,budgets,root_summary = {},{},{}
        for law_name in metrics:
            baseline = metrics[law_name]['e6']
            changes[law_name],budgets[law_name],root_summary[law_name] = {},{},{}
            for label,value in metrics[law_name].items():
                changes[law_name][label] = summary.display({k:value[k]-baseline[k] for k in value})
                budgets[law_name][label] = dict(mean=value['mean']>=baseline['mean'],
                    risk=value['pooled_CVaR95']<=baseline['pooled_CVaR95'],calls=value['calls']<=baseline['calls'])
                values = root_deltas[law_name][label]
                root_summary[law_name][label] = dict(positive=sum(x>0 for x in values),
                    negative=sum(x<0 for x in values),equal=sum(x==0 for x in values),
                    minimum=summary.scalar(min(values)),maximum=summary.scalar(max(values)))
        for label,delta in deltas.items():
            losses[label] += float(F(p['fit']['ridge']))*float(np.sum(delta*delta))
        result.update(completed=True,labels=p['labels'],metrics={law:{label:summary.display(value)
            for label,value in arms.items()} for law,arms in metrics.items()},
            differences_from_e6=changes,three_hard_budgets=budgets,root_mean_changes=root_summary,
            state_action_agreement_with_teacher=state_agreement,
            actual_single_state_forward_regularized_loss=losses,
            graph_count=177,augmented_states=preparation['counts']['augmented_states'],
            action_records=action_records,evaluation_records=evaluation_records,
            finite_development_only=True,all_independent_parameters_frozen_first=True)
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),
                      action_records=action_records,evaluation_records=evaluation_records)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-start_cpu,
            wall_seconds=time.monotonic()-start_wall,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(work,'RESULT.json',result)
        c.save(HERE,'EVALUATION_RESULT.json',result)
    print(c.encoded({k:result[k] for k in ('completed','CPU_seconds','counts')}).decode(),flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.exit(main())
