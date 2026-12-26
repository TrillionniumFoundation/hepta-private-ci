"""One frozen learned-only teacher and Gram construction on the original 177."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import hashlib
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
sys.path.insert(0, str(HERE.parent))
import io_tools as c
import risk_graph as r
import risk_summary as summary
import policy


def feature_rows(np, hidden49, world, keys, eta):
    physical = np.asarray([i for i,_ in keys], dtype=np.int64)
    extra = []
    for i,fee in keys:
        scale, shift, _ = r.terms(fee,eta)
        extra.append([float(fee),float(F(6-world['states'][i]['tick'],6)),float(shift),float(scale)])
    phi = np.column_stack((hidden49[physical],np.asarray(extra,dtype='<f8')))
    assert phi.shape == (len(keys),53) and np.isfinite(phi).all() and np.max(np.abs(phi)) <= 6
    return physical, phi


def pmf_json(value):
    return dict({k:str(value[k]) for k in ('mean','calls','fees','completion')},
        payoff=[[str(x),str(p)] for x,p in sorted(value['payoff'].items())])


def interrupt(signum, frame):
    raise TimeoutError('frozen preparation resource boundary')


def main():
    start_cpu, start_wall = time.process_time(),time.monotonic()
    protocol_raw = c.read(HERE/'PROTOCOL.json')
    p = c.load(HERE/'PROTOCOL.json')
    for name,pin in p['source_files'].items():
        c.read(HERE/name,pin)
    for name,pin in p['shared_files'].items():
        c.read(HERE.parent/name,pin)
    work = Path(p['preparation_output'])
    work.mkdir(parents=True,exist_ok=False)
    c.save(work,'START.json',dict(protocol=c.pin(protocol_raw),new_worlds=0,new_Actor_calls=0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(240,260))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,)*2)
    signal.signal(signal.SIGXCPU,interrupt)
    signal.signal(signal.SIGALRM,interrupt)
    signal.alarm(300)
    result = dict(schema='hepta-risk159-preparation-v1',completed=False,protocol=c.pin(protocol_raw),
        new_worlds=0,new_Actor_calls=0,real_weight_updates=0,consumed_law='learned_only')
    counts, cases = defaultdict(int), []
    try:
        import numpy as np
        assert np.__version__ == '2.3.5'
        data = Path(p['dataset_root'])
        dataset = c.load(data/'DATASET.json',p['dataset'])
        anchor = c.load(HERE/'ANCHOR.json',p['anchor'])
        eta = F(anchor['eta'])
        core_path = Path(p['original_value_core']['file'])
        c.read(core_path,p['original_value_core'])
        core = c.module(core_path,'risk159_original_value_core')
        arrays = {}
        for key,shape,dtype in (('out',(76984,4),'<f8'),('scores',(76984,6),'<f8'),('actions',(76984,),'u1')):
            item = dataset['global_arrays'][key]
            arrays[key] = np.frombuffer(c.read(data/item['file'],item),dtype=dtype).reshape(shape)
        gram,rhs = np.zeros((3,53,53)),np.zeros((3,53))
        constant = 0.0
        teacher_pool,parent_pool = defaultdict(F),defaultdict(F)
        teacher_calls = parent_calls = F(0)
        for number,case in enumerate(dataset['cases']):
            if time.process_time()-start_cpu > 225:
                raise TimeoutError('pre-case CPU reserve')
            name = case['name']
            result['active_case'] = name
            c.save(work,'intents/'+name+'.json',dict(name=name,teacher_DP_call_bound=[0,1],
                augmented_state_bound=[0,32768],cached_hidden_rows_bound=[0,case['states']]))
            world = c.load(data/case['world']['file'],case['world'])
            hidden = np.load(io.BytesIO(c.read(data/case['features']['file'],case['features'])),allow_pickle=False)
            assert hidden.shape == (case['states'],49) and np.all(hidden[:,-1] == 1)
            assert hidden.dtype == np.dtype('<f8') and np.max(np.abs(hidden[:,:48])) <= 1
            part = slice(case['start'],case['start']+case['states'])
            q0 = arrays['out'][part,:3]
            assert q0.tobytes() == arrays['scores'][part,1:4].tobytes()
            law = core.parse_law(world['raw_laws']['learned'],world['states'],world['masks'])
            posterior = [F(x) for x in world['raw_laws']['learned']['posterior']]
            augmented = r.augment(law,world['states'],counts)
            actions,targets,root_value = r.teacher(law,posterior,augmented,eta,counts)
            physical,phi = feature_rows(np,hidden,world,augmented['keys'],eta)
            parent_actions = arrays['actions'][part][physical].tobytes()
            parent_pmf = r.policy_pmf(law,posterior,augmented,parent_actions,counts)
            teacher_pmf = r.policy_pmf(law,posterior,augmented,actions,counts)
            assert r.support_value(teacher_pmf,eta) == root_value >= r.support_value(parent_pmf,eta)
            previous_entry = anchor['prior_evaluation_files'][number]
            previous = c.load(Path(p['previous_evaluation_root'])/previous_entry['file'],previous_entry)['laws']['learned']['e6']
            previous_pmf = {F(x['payoff']):F(x['mass']) for x in previous['pmf'] if F(x['mass'])}
            assert parent_pmf['payoff'] == previous_pmf
            assert parent_pmf['mean'] == F(previous['value']) and parent_pmf['calls'] == F(previous['calls'])
            for pool,pmf in ((teacher_pool,teacher_pmf),(parent_pool,parent_pmf)):
                for reward,mass in pmf['payoff'].items():
                    pool[reward] += mass/177
            teacher_calls += teacher_pmf['calls']/177
            parent_calls += parent_pmf['calls']/177
            legal = np.asarray([world['masks'][i][1:4] for i in physical],dtype=bool)
            rows = int(legal.sum())
            assert rows > 0
            weight = 1.0/(177*rows)
            target = np.zeros((len(physical),3))
            residual = np.zeros_like(target)
            low,high = np.zeros_like(target),np.zeros_like(target)
            exact_hash = hashlib.sha256()
            zero = np.zeros((3,53))
            for n,values in enumerate(targets):
                original = q0[physical[n]]
                assert policy.residual_q(np,original,phi[n],zero).tobytes() == original.tobytes()
                for a,value in enumerate(values):
                    if value is not None:
                        target[n,a] = float(value)
                        residual[n,a] = float(value-F(float(original[a])))
                        low[n,a],high[n,a] = summary.interval(value)
                        exact_hash.update(c.encoded([n,a,str(value)]))
            for a in range(3):
                x = phi[legal[:,a]]
                y = residual[legal[:,a],a]
                gram[a] += weight*(x.T@x)
                rhs[a] += weight*(x.T@y)
                constant += weight*float(y@y)
            buffer = io.BytesIO()
            np.savez_compressed(buffer,target=target,residual=residual,lower=low,upper=high)
            target_pin = c.save(work,'targets/'+name+'.npz',buffer.getvalue(),binary=True)
            saved = dict(name=name,world=case['world'],features=case['features'],
                augmented=augmented['audit'],keys=[[i,str(fee)] for i,fee in augmented['keys']],
                teacher_actions_hex=actions.hex(),teacher_actions=c.pin(actions),targets=target_pin,
                exact_target_stream_sha256=exact_hash.hexdigest(),teacher_root_value=str(root_value),
                teacher_PMF=pmf_json(teacher_pmf),parent_PMF=pmf_json(parent_pmf),
                legal_continuation_rows=rows,world_weight='1/177',row_weight_exact=str(F(1,177*rows)))
            saved_pin = c.save(work,'cases/'+name+'.json.gz',saved)
            cases.append(dict(name=name,case=saved_pin,targets=target_pin,audit=augmented['audit']))
            counts['cached_H49_rows_reused'] += len(hidden)
            counts['new_feature53_rows'] += len(phi)
            counts['zero_residual_parent_bit_checks'] += len(phi)
            counts['weighted_loss_rows'] += rows
            counts['completed_worlds'] += 1
            if number == 0:
                snapshot = dict(name=name,world=case['world'],parent=p['parent'],anchor=p['anchor'],
                    original_value_core=p['original_value_core'],risk_source=p['source_files']['risk_graph.py'],
                    continuation_semantics='E[V_next], V includes its own and future c; q=(EV-U0_base)/A',
                    rows=[dict(state=i,fee=str(fee),posterior=str(posterior[i]),tick=world['states'][i]['tick'],
                        mask=world['masks'][i],target=[None if x is None else str(x) for x in targets[n]],
                        teacher_action=actions[n]) for n,(i,fee) in enumerate(augmented['keys'])])
                result['native_first_world_snapshot'] = c.save(work,'NATIVE_FIRST_WORLD.private.json.gz',snapshot)
            c.save(work,'completed/'+name+'.json',dict(case=saved_pin,counts=dict(counts),
                CPU_seconds=time.process_time()-start_cpu))
        ridge = F(p['fit']['ridge'])
        gram = (gram+gram.transpose(0,2,1))/2
        for a in range(3):
            gram[a] += float(ridge)*np.eye(53)
        assert np.isfinite(gram).all() and np.isfinite(rhs).all() and np.isfinite(constant)
        buffer = io.BytesIO()
        np.savez(buffer,gram=gram.astype('<f8'),rhs=rhs.astype('<f8'),constant=np.asarray(constant,dtype='<f8'))
        result['gram'] = c.save(work,'GRAM.private.npz',buffer.getvalue(),binary=True)
        parent_metrics = summary.metrics(parent_pool,parent_calls,eta)
        teacher_metrics = summary.metrics(teacher_pool,teacher_calls,eta)
        assert parent_metrics['eta_gap'] == 0
        assert teacher_metrics['F_eta'] >= parent_metrics['J']
        result.update(completed=True,cases=cases,eta=str(eta),parent=summary.display(parent_metrics),
            teacher=summary.display(teacher_metrics),teacher_gain=summary.display({
                k:teacher_metrics[k]-parent_metrics[k] for k in parent_metrics}),
            teacher_fixed_eta_guarantee=True,
            teacher_three_hard_budgets=dict(mean=teacher_metrics['mean']>=parent_metrics['mean'],
                risk=teacher_metrics['pooled_CVaR95']<=parent_metrics['pooled_CVaR95'],
                calls=teacher_metrics['calls']<=parent_metrics['calls']))
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),cases=cases)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-start_cpu,
            wall_seconds=time.monotonic()-start_wall,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            numpy_version=sys.modules.get('numpy').__version__ if 'numpy' in sys.modules else None)
        c.save(work,'RESULT.json',result)
        c.save(HERE,'PREPARATION_RESULT.json',result)
    print(c.encoded({k:result[k] for k in ('completed','CPU_seconds','counts')}).decode(),flush=True)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.exit(main())
