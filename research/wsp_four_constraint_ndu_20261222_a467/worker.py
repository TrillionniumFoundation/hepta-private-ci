"""One frozen development-only law/coefficient case, with bounded exact proofs."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,json,os,resource,signal,sys,time,traceback
import constrained as c
import risk_cap as risk
import oracle as o
import pinned_value_core as core
HERE=Path(__file__).resolve().parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(path):
    b=Path(path).read_bytes();return json.loads(gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b)
def encode(v):
    if isinstance(v,F):return {'exact':str(v),'display':float(v)}
    if isinstance(v,dict):return {str(k):encode(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [encode(x) for x in v]
    return v
def save(path,value):
    b=(json.dumps(encode(value),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if len(b)>8*1024**2:raise ValueError('result artifact limit')
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def main(ordinal,expected):
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(450,451));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    def expire(*args):raise TimeoutError('600s wall deadline')
    signal.signal(signal.SIGALRM,expire);signal.alarm(600);sys.set_int_max_str_digits(100000)
    import numpy,scipy
    assert numpy.__version__=='2.3.5' and scipy.__version__=='1.16.3'
    b=(HERE/'PROTOCOL.json').read_bytes();assert hashlib.sha256(b).hexdigest()==expected
    proto=json.loads(b);job=proto['jobs'][ordinal]
    out=HERE/'results'/job['id'];out.mkdir(parents=True,exist_ok=False)
    save(out/'START.json',{'protocol_sha256':expected,'job':job})
    result={'completed':False,'job':job,'protocol_sha256':expected}
    try:
        for name,identity in proto['files'].items():assert pin((HERE/name).read_bytes())==identity,name
        prep=load(HERE/'PREPARATION_RESULT.json');models=[];parents=[];states=[]
        for case in prep['cases']:
            world=load(HERE/case['inputs']['world']['path']);name=job['law']
            law=core.parse_law(world['raw_laws'][name],world['states'],world['masks'])
            model=o.augment(law,list(map(F,world['raw_laws'][name]['posterior'])))
            actions=(HERE/case['inputs']['e6_actions']['path']).read_bytes()
            models.append(model);parents.append(tuple(actions[i] for i,z in model['nodes']))
            states.append({'world':case['name'],'base_states':law['n'],'augmented_states':len(model['nodes'])})
        kappa,cost,beta=F(job['kappa']),F(job['call_cost']),F(proto['tail'])
        def progress(done,total,columns,lower,upper):
            if done==1 or done%32==0 or done==total:
                print(json.dumps({'id':job['id'],'knots':done,'total':total,'columns':columns,
                    'lower_display':float(lower),'eta_upper_display':float(upper),'CPU_seconds':time.process_time()-cpu}),flush=True)
        measured=risk.optimize(models,list(map(F,proto['world_weights'])),parents,kappa,cost,beta,
            tolerance=F(proto['tolerance']),objective_iterations=proto['maximum_pricing_iterations_per_knot'],phase_iterations=proto['maximum_phase_iterations_per_knot'],
            column_cap=proto['column_cap'],progress=progress)
        result.update(completed=True,states=states,result=measured,
            new_worlds=0,model_forwards=0,gradient_steps=0,weight_edits=0)
        result['best_metrics']={key:measured['best'][key] for key in ('mean','calls','completion')}
        result['best_metrics'].update(pooled_loss_CVaR=c.cvar(measured['best']['pmf'],beta),NDU=measured['lower'],parent_risk_cap=measured['risk_cap'])
    except BaseException as exc:result.update(error=repr(exc),traceback=traceback.format_exc())
    finally:
        result.update(CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
                      maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(out/'RESULT.json',result)
    if not result['completed']:raise RuntimeError(result['error'])
if __name__=='__main__':main(int(sys.argv[1]),sys.argv[2])
