"""One predeclared coefficient/law pair; exact complete graph reference."""
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
import oracle as o
import pinned_value_core as core

HERE=Path(__file__).resolve().parent


def load(path):
    b=Path(path).read_bytes()
    return json.loads(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b)


def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def save(path,value):
    b=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    used=sum(p.stat().st_size for p in HERE.rglob('*') if p.is_file())
    if len(b)>4*1024**2 or used+len(b)>64*1024**2:raise ValueError('pre-write result byte admission')
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())


def main(ordinal,expected):
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(90,91))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    def timeout(*args):raise TimeoutError('120s wall limit')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(120)
    sys.set_int_max_str_digits(100000)
    b=(HERE/'PROTOCOL.json').read_bytes();assert hashlib.sha256(b).hexdigest()==expected
    proto=json.loads(b);job=proto['jobs'][ordinal]
    folder=HERE/'results'/job['id'];folder.mkdir(parents=True,exist_ok=False)
    save(folder/'START.json',{'protocol_sha256':expected,'job':job})
    result={'completed':False,'job':job,'protocol_sha256':expected,
            'new_worlds':0,'model_forwards':0,'weight_edits':0,'gradient_steps':0}
    try:
        for name,identity in proto['files'].items():
            assert pin((HERE/name).read_bytes())==identity,name
        prepared=load(HERE/'PREPARATION_RESULT.json');policies=load(HERE/'POLICY_INPUTS.json')
        models=[];parents=[];parent_means=[];reference=[]
        saved_policies={name:[] for name in policies['policies']}
        lawname=job['law'];kappa=F(job['kappa']);cost=F(job['call_cost']);tail=F(proto['tail'])
        for case in prepared['cases']:
            world=load(HERE/case['inputs']['world']['path'])
            original=core.parse_law(world['raw_laws'][lawname],world['states'],world['masks'])
            model=o.augment(original,list(map(F,world['raw_laws'][lawname]['posterior'])))
            models.append(model)
            actions=(HERE/case['inputs']['e6_actions']['path']).read_bytes()
            parents.append(tuple(actions[i] for i,z in model['nodes']))
            parent_means.append(F(load(HERE/case['inputs'][lawname+'_canonical']['path'])['values_exact'][0]))
            reference.append({'name':case['name'],'base_states':original['n'],
                'prefix_nodes':[[i,str(z)] for i,z in model['nodes']],
                'loss_knots':list(map(str,model['knots']))})
            for name in saved_policies:
                a=(HERE/policies['policies'][name]['cases'][case['name']]['path']).read_bytes()
                saved_policies[name].append(tuple(a[i] for i,z in model['nodes']))
        weights=list(map(F,proto['world_weights']));dp_calls=0
        def progress(done,total):
            nonlocal dp_calls
            dp_calls=done*len(models)
            if done==1 or done%32==0 or done==total:
                print(json.dumps({'job':job['id'],'knots_completed':done,'knots_total':total,
                      'CPU_seconds':time.process_time()-cpu}),flush=True)
        optimum=o.optimize(models,weights,kappa,cost,tail,progress)
        measured={}
        for name,actions in dict(e6=parents,**saved_policies).items():
            distributions=[o.distribution(m,p) for m,p in zip(models,actions)]
            if name=='e6':
                assert all(sum(r*p for r,p in d.items())==v for (d,_),v in zip(distributions,parent_means))
            pmf,calls=o.pooled(distributions,weights)
            measured[name]=o.metrics(pmf,calls,kappa,cost,tail)
            assert measured[name]['NDU']<=optimum['value']
        for name,baseline_cost in [('mean_oracle',F(0)),('mean_call_oracle',cost)]:
            choices=[o.fixed_eta(m,F(0),F(0),baseline_cost,tail) for m in models]
            actions=[p for v,p in choices]
            pmf,calls=o.pooled([o.distribution(m,p) for m,p in zip(models,actions)],weights)
            measured[name]=o.metrics(pmf,calls,kappa,cost,tail)
            assert sum(w*v for w,(v,p) in zip(weights,choices))==measured[name]['mean']-baseline_cost*calls
            assert measured[name]['NDU']<=optimum['value']
        result.update(completed=True,models=reference,metrics=o.exact_record(measured),
            optimal_metrics=o.exact_record(optimum['metrics']),shared_eta=o.exact_record(optimum['eta']),
            optimal_policies=optimum['policies'],policy_pin=o.policy_pin(optimum['policies']),
            optimal_PMF=[{'reward':str(r),'mass':str(p)} for r,p in sorted(optimum['pmf'].items())],
            knots_evaluated=optimum['knots_evaluated'],complete_DPs=dp_calls+4,
            objective_gap={name:o.exact_record(optimum['value']-m['NDU']) for name,m in measured.items()})
    except BaseException as exc:
        result.update(error=repr(exc),traceback=traceback.format_exc())
    finally:
        result.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(folder/'RESULT.json',result)
    if not result['completed']:raise RuntimeError(result['error'])


if __name__=='__main__':main(int(sys.argv[1]),sys.argv[2])
