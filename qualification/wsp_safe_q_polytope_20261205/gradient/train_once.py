"""Two fixed first-order comparators; no LP solution or native quality input."""
import os
for _name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'
from fractions import Fraction as F
import copy
from datetime import datetime,timezone
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.sparse import csr_matrix

HERE=Path(__file__).resolve().parent
SAFE=Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
DELTA=F(1,2**20)
EPSILON=F(1,2**35)
DIM=147
M=31040
METHODS=('fista','adam')
PINS={}


def sha(b):return hashlib.sha256(b).hexdigest()


def pin(path):
    b=path.read_bytes();return {'path':str(path),'bytes':len(b),'sha256':sha(b)}


def save(path,value):
    b=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(path)


def read(path):
    e=PINS[str(path)];b=path.read_bytes()
    assert len(b)==e['bytes'] and sha(b)==e['sha256'],str(path)
    return b


def project(z):
    a=np.abs(z);clipped=np.minimum(a,16.)
    if float(clipped.sum())<=128.:return np.copysign(clipped,z)
    lo=0.;hi=float(a.max())
    for _ in range(80):
        mid=(lo+hi)/2.
        if float(np.minimum(16.,np.maximum(a-mid,0.)).sum())>128.:lo=mid
        else:hi=mid
    return np.copysign(np.minimum(16.,np.maximum(a-hi,0.)),z)


def train(A,b,method,directory):
    directory.mkdir()
    At=A.transpose().tocsr()
    norm1=float(np.asarray(abs(A).sum(axis=0)).max())
    norminf=float(np.asarray(abs(A).sum(axis=1)).max())
    lipschitz=np.nextafter(norm1*norminf*(1.+1e-8),np.inf)
    assert math.isfinite(lipschitz) and lipschitz>0
    x=np.zeros(DIM,dtype=np.float64);y=x.copy();t=1.
    first=np.zeros(DIM);second=np.zeros(DIM)
    begin,cpu=time.perf_counter(),time.process_time()
    history=[];snapshots=[];matvecs=0;steps=0;stop='MAX_STEPS'
    def diagnostic(iteration):
        nonlocal matvecs
        residual=A@x-b;matvecs+=1
        positive=np.maximum(residual,0.)
        row={'iteration':iteration,'objective':float(positive@positive/(2*M)),
             'max_internal_violation':float(residual.max()),'l1':float(np.abs(x).sum()),
             'linf':float(np.abs(x).max()),'training_wall_seconds':time.perf_counter()-begin,
             'training_cpu_seconds':time.process_time()-cpu}
        history.append(row)
        if iteration in (0,250,1000,5000,10000,25000,50000):
            snapshots.append(save(directory/f'ITERATE_{iteration:05d}.json',{'iteration':iteration,'displacement':x.tolist()}))
        return row
    diagnostic(0)
    for k in range(1,50001):
        if time.process_time()-cpu>=180. or time.perf_counter()-begin>=240.:
            stop='TRAINING_BUDGET';break
        point=y if method=='fista' else x
        residual=np.maximum(A@point-b,0.);gradient=At@residual;matvecs+=2
        assert np.isfinite(gradient).all()
        if method=='fista':
            new=project(y-gradient/lipschitz)
            nt=(1.+math.sqrt(1.+4.*t*t))/2.
            y=new+((t-1.)/nt)*(new-x);x=new;t=nt
        else:
            assert method=='adam'
            gradient/=M
            first=.9*first+.1*gradient;second=.999*second+.001*gradient*gradient
            mh=first/(1.-.9**k);vh=second/(1.-.999**k)
            x=project(x-.01*mh/(np.sqrt(vh)+1e-8))
        steps=k
        assert np.isfinite(x).all()
        if k%250==0:
            row=diagnostic(k)
            if k%5000==0:print(json.dumps({'method':method,**row}),flush=True)
            if row['max_internal_violation']<=float(DELTA)/4.:
                stop='PREDECLARED_NUMERIC_TRAINING_THRESHOLD';break
    if history[-1]['iteration']!=steps:diagnostic(steps)
    final=save(directory/'FINAL_ITERATE.json',{'iteration':steps,'displacement':x.tolist()})
    report={'method':method,'steps':steps,'stop':stop,'initial_displacement_zero':True,
            'lp_solution_or_candidate_read':False,'sparse_matvecs':matvecs,
            'gradient_constraint_rows':M*steps,'norm1':norm1,'norminf':norminf,
            'fista_unnormalized_lipschitz':float(lipschitz),'diagnostics':history,
            'snapshots':snapshots,'final_iterate':final,
            'training_wall_seconds':time.perf_counter()-begin,'training_cpu_seconds':time.process_time()-cpu}
    return x,report


def flatten(m):
    n=m['network'];return [x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']


def exact_rhs(model,hidden,descriptions,A):
    scores=[];locations=[]
    for ordinal in range(0,64,2):
        response=json.loads(gzip.decompress(read(FEATURE/f'extraction/{ordinal:02d}.response.json.gz')))
        for pos,world in enumerate(response['worlds']):
            for row in world['rows']:
                b=bytes.fromhex(row['baseline_scores_f64_le_hex'])
                scores.append(tuple(F(x) for x in struct.unpack('<6d',b)))
                locations.append([ordinal+pos,row['native_state_index']])
    assert locations==descriptions['state_locations'] and len(scores)==29215
    theta=[[F(x) for x in model['network']['w2'][a]+[model['network']['b2'][a]]] for a in range(3)]
    cache={}
    def score(sid,action):
        if action not in (1,2,3):return scores[sid][action]
        key=(sid,action)
        if key not in cache:
            h=[F(float(x)) for x in hidden[sid]]+[F(1)]
            cache[key]=sum(w*x for w,x in zip(theta[action-1],h))
        return cache[key]
    rhs=[]
    for i,d in enumerate(descriptions['rows']):
        sid,winner,opponent=d['state'],d['winner'],d['opponent']
        start,end=A.indptr[i:i+2];coeff={}
        h=list(map(float,hidden[sid]))+[1.]
        if opponent in (1,2,3):coeff.update({49*(opponent-1)+j:v for j,v in enumerate(h) if v})
        if winner in (1,2,3):coeff.update({49*(winner-1)+j:-v for j,v in enumerate(h) if v})
        assert {int(j):float(v) for j,v in zip(A.indices[start:end],A.data[start:end])}==coeff
        count=int(winner in (1,2,3))+int(opponent in (1,2,3))
        rhs.append(score(sid,winner)-score(sid,opponent)-DELTA-count*EPSILON)
    fixed=descriptions['fixed_comparisons']
    for d in fixed:
        s,w,o=d['state'],d['winner'],d['opponent']
        assert w in (0,4,5) and o in (0,4,5)
        assert (scores[s][w],-w)>(scores[s][o],-o)
    return rhs


def candidate_and_check(model,displacement,A,rhs,directory):
    candidate=copy.deepcopy(model)
    for a in range(3):
        for j in range(48):candidate['network']['w2'][a][j]=float(model['network']['w2'][a][j]+float(displacement[49*a+j]))
        candidate['network']['b2'][a]=float(model['network']['b2'][a]+float(displacement[49*a+48]))
    identity=save(directory/'CANDIDATE.json',candidate)
    candidate=json.loads((directory/'CANDIDATE.json').read_bytes())
    old=flatten(model);new=flatten(candidate)
    assert len(old)==len(new)==4324 and all(math.isfinite(x) and abs(x)<=1e6 for x in new)
    changed=[i for i,(a,b) in enumerate(zip(old,new)) if struct.pack('<d',a)!=struct.pack('<d',b)]
    allowed=set(range(4128,4272))|{4320,4321,4322}
    assert set(changed)<=allowed
    frozen=copy.deepcopy(candidate);frozen['network']=model['network'];assert frozen==model
    # Interleave each head's bias exactly as the retained LP coordinates do.
    exact=[x for a in range(3) for x in ([F(candidate['network']['w2'][a][j])-F(model['network']['w2'][a][j]) for j in range(48)]+[F(candidate['network']['b2'][a])-F(model['network']['b2'][a])])]
    l1=sum(abs(x) for x in exact);linf=max(abs(x) for x in exact)
    budget=l1<=128 and linf<=16 and max(abs(F(x)) for a in range(3) for x in candidate['network']['w2'][a]+[candidate['network']['b2'][a]])<17
    violations=[];worst=None
    for i,bound in enumerate(rhs):
        start,end=A.indptr[i:i+2]
        value=sum(F(float(v))*exact[int(j)] for j,v in zip(A.indices[start:end],A.data[start:end]))
        slack=bound-value
        if worst is None or slack<worst:worst=slack
        if slack<0:violations.append({'row':i,'slack':str(slack)})
    failures=save(directory/'EXACT_VIOLATIONS.json',{'violations':violations,'minimum_slack':str(worst)})
    return {'candidate':identity,'changed_words':len(changed),'changed_indices':changed,
        'l1_exact':str(l1),'linf_exact':str(linf),'l1_display':float(l1),'linf_display':float(linf),
        'budget_exact':budget,'protected_words':4177,'all_non_network_fields_fixed':True,
        'final_margin':str(DELTA),'score_error_bound':str(EPSILON),'exact_constraints':len(rhs),
        'exact_violations':len(violations),'minimum_exact_slack':str(worst),
        'final_exact_gate':budget and not violations,'violation_file':failures,
        'eligible_for_readonly_native_comparison':budget,'native_qualified':False}


def main():
    os.umask(0o077)
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
    resource.setrlimit(resource.RLIMIT_CPU,(450,452));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    start,cpu=time.perf_counter(),time.process_time()
    def timeout(signum,frame):raise TimeoutError('overall frozen training job budget')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout)
    signal.setitimer(signal.ITIMER_REAL,600)
    plan_raw=(HERE/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    assert plan['status']=='SEALED_BEFORE_FIRST_TRAINING_STEP'
    PINS.update({e['path']:e for e in plan['inputs']+plan['sources']})
    assert len(PINS)==len(plan['inputs'])+len(plan['sources'])
    out=HERE/'output';out.mkdir(exist_ok=False)
    result={'schema':'hepta.safe-q.matched-gradient-comparison.v1','status':'RUNNING',
        'plan_sha256':sha(plan_raw),'started_utc':datetime.now(timezone.utc).isoformat(),
        'new_model_calls':0,'new_draws':0,'lp_calls':0,'fresh64_accessed':False,'methods':{}}
    try:
        for p in PINS:read(Path(p))
        assert np.__version__=='2.3.5' and scipy.__version__=='1.16.3'
        model_raw=read(FEATURE/'artifacts/TRAINED_MODEL.json')
        assert sha(model_raw)=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
        model=json.loads(model_raw)
        packet=SAFE/'output/NUMERICAL_LP.npz'
        with np.load(io.BytesIO(read(packet)),allow_pickle=False) as data:
            full=csr_matrix((data['data'],data['indices'],data['indptr']),shape=tuple(data['shape']))
            assert full.shape==(31335,294)
            A=full[:M,:DIM].tocsr();b=data['b'][:M].copy()
        assert np.isfinite(A.data).all() and np.isfinite(b).all()
        displacements={}
        for method in METHODS:
            d,r=train(A,b,method,out/method);displacements[method]=d;result['methods'][method]=r
            print(json.dumps({'phase':'training_completed','method':method,'steps':r['steps'],'stop':r['stop'],'wall_seconds':r['training_wall_seconds']}),flush=True)
        hidden=np.frombuffer(read(SAFE/'output/HIDDEN.f64le'),dtype='<f8').reshape(29215,48)
        descriptions=json.loads(gzip.decompress(read(SAFE/'output/CONSTRAINT_DESCRIPTIONS.json.gz')))
        assert len(descriptions['rows'])==M and len(descriptions['fixed_comparisons'])==37912
        then=time.perf_counter();rhs=exact_rhs(model,hidden,descriptions,A)
        for method in METHODS:
            checked=candidate_and_check(model,displacements[method],A,rhs,out/method)
            result['methods'][method]['serialized_exact_check']=checked
        result['exact_verification_wall_seconds']=time.perf_counter()-then
        result['status']='COMPLETED_REQUIRES_NATIVE_COMPARISON'
    except BaseException as error:
        result.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            for p in PINS:read(Path(p))
            result['inputs_unchanged']=True
        except BaseException as error:
            result.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_error=repr(error))
        result.update(wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
            maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            finished_utc=datetime.now(timezone.utc).isoformat(),numpy=np.__version__,scipy=scipy.__version__)
        receipt=save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'result':receipt,'methods':{k:{'steps':v['steps'],'stop':v['stop'],'exact_gate':v.get('serialized_exact_check',{}).get('final_exact_gate')} for k,v in result['methods'].items()},'wall_seconds':result['wall_seconds'],'error':result.get('error')}),flush=True)
    if result['status'].startswith('FAILED'):raise SystemExit(2)


if __name__=='__main__':main()
