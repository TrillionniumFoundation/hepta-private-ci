"""Exact fixed-stopping terminal risk allocation; synthetic inputs only here."""
from fractions import Fraction as F
from itertools import product, combinations_with_replacement
from pathlib import Path
import argparse, hashlib, json, os, resource, signal, sys, time, traceback

def positive(x): return max(x, F(0))
def norm_pmf(pmf):
    out={}
    for loss,weight in pmf:
        assert weight>=0
        if weight: out[loss]=out.get(loss,F(0))+weight
    assert sum(out.values(),F(0))==1
    return sorted(out.items())
def validate(rows, alpha):
    assert F(0)<=alpha<F(1) and rows
    assert sum((r[0] for r in rows),F(0))==1
    assert all(mu>0 and c>=0 and F(1,2)<=p<=1 for mu,c,p in rows)
def loss_pmf(rows, decisions):
    assert len(rows)==len(decisions) and all(0<=t<=1 for t in decisions)
    raw=[]
    for (mu,c,p),t in zip(rows,decisions):
        raw.extend(((c,mu*(1-t)),(c-1,mu*t*p),(c+1,mu*t*(1-p))))
    return norm_pmf(raw)
def mean(pmf): return -sum((loss*mass for loss,mass in pmf),F(0))
def hinge(pmf, eta): return sum((mass*positive(loss-eta) for loss,mass in pmf),F(0))
def cvar_tail(pmf, alpha):
    remaining=1-alpha;tail=F(0)
    for loss,mass in sorted(pmf,reverse=True):
        take=min(remaining,mass);tail+=take*loss;remaining-=take
        if remaining==0:break
    assert remaining==0
    return tail/(1-alpha)
def solve(rows, alpha, cap):
    """Finite eta enumeration plus signed-risk fractional knapsack."""
    validate(rows,alpha);tau=1-alpha
    atoms=sorted({c+d for _,c,_ in rows for d in (-1,0,1)})
    best=None;feasible_eta=0;rows_out=[]
    for eta in atoms:
        a=[];d=[];h0=F(0)
        for mu,c,p in rows:
            base=positive(c-eta)
            commit=p*positive(c-1-eta)+(1-p)*positive(c+1-eta)
            h0+=mu*base;a.append(mu*(2*p-1));d.append(mu*(commit-base))
        budget=tau*(cap-eta)-h0
        decisions=[F(0)]*len(rows)
        for i in range(len(rows)):
            if d[i]<0 or (d[i]==0 and a[i]>0):
                decisions[i]=F(1);budget-=d[i]
        if budget<0:
            rows_out.append({'eta':str(eta),'feasible':False});continue
        eligible=[i for i in range(len(rows)) if d[i]>0 and a[i]>0]
        eligible.sort(key=lambda i:(-a[i]/d[i],i))
        for i in eligible:
            take=min(F(1),budget/d[i]);decisions[i]=take;budget-=d[i]*take
            if budget==0:break
        assert budget>=0 and sum(0<t<1 for t in decisions)<=1
        pmf=loss_pmf(rows,decisions);reward=mean(pmf);risk=cvar_tail(pmf,alpha)
        eta_objective=eta+hinge(pmf,eta)/tau
        assert risk<=eta_objective<=cap
        item={'eta':eta,'decisions':decisions,'mean':reward,'cvar':risk,
              'eta_risk_upper':eta_objective,'fractional_terminals':sum(0<t<1 for t in decisions)}
        feasible_eta+=1;rows_out.append({'eta':str(eta),'feasible':True,'mean':str(reward)})
        if best is None or reward>best['mean']:best=item
    return {'feasible':best is not None,'best':best,'eta_count':len(atoms),
            'feasible_eta_count':feasible_eta,'eta_summary':rows_out}

def enumerated_reference(rows, alpha, cap):
    """Independent: all deterministic PMFs, all root-mixture pairs, exact intervals."""
    validate(rows,alpha);tau=1-alpha
    policies=list(product((F(0),F(1)),repeat=len(rows)))
    pmfs=[loss_pmf(rows,pol) for pol in policies]
    rewards=[mean(pmf) for pmf in pmfs]
    atoms=sorted({loss for pmf in pmfs for loss,mass in pmf if mass})
    best=None;intervals=0;pair_count=0
    for i,j in combinations_with_replacement(range(len(pmfs)),2):
        pair_count+=1
        for eta in atoms:
            h0=hinge(pmfs[i],eta);dh=hinge(pmfs[j],eta)-h0
            allowance=tau*(cap-eta)-h0;lo=F(0);hi=F(1)
            if dh>0:hi=min(hi,allowance/dh)
            elif dh<0:lo=max(lo,allowance/dh)
            elif allowance<0:continue
            if lo>hi:continue
            intervals+=1
            t=hi if rewards[j]>rewards[i] else lo
            assert 0<=t<=1
            pmf=norm_pmf([(v,w*(1-t)) for v,w in pmfs[i]]+[(v,w*t) for v,w in pmfs[j]])
            reward=mean(pmf);risk=cvar_tail(pmf,alpha)
            assert risk<=cap
            if best is None or reward>best['mean']:
                best={'mean':reward,'cvar':risk,'policy_pair':[i,j],'mixture':t,'eta':eta}
    return {'feasible':best is not None,'best':best,'deterministic_policies':len(pmfs),
            'pairs_enumerated':pair_count,'feasible_intervals':intervals}

def read_cases(raw):
    obj=json.loads(raw);out=[]
    for case in obj['cases']:
        rows=[tuple(F(x) for x in row) for row in case['terminal_rows']]
        out.append((case['name'],rows,F(case['alpha']),F(case['cvar_cap'])))
    assert len({v[0] for v in out})==len(out)
    return out
def encode(x):
    if isinstance(x,F):return str(x)
    if isinstance(x,dict):return {k:encode(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [encode(v) for v in x]
    return x
def sha(raw):return hashlib.sha256(raw).hexdigest()
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True)
    parser.add_argument('--protocol-sha',required=True);args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(15,16));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2));resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.nice(15)
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM,lambda _s,_f:(_ for _ in ()).throw(TimeoutError('WALL_20_SECONDS')))
    signal.alarm(20);start=time.monotonic();cpu=time.process_time();out=None
    try:
        protocol_path=Path(args.protocol);raw=protocol_path.read_bytes();assert sha(raw)==args.protocol_sha
        protocol=json.loads(raw);assert protocol['status']=='FROZEN_SYNTHETIC_ONLY'
        assert sha(Path(__file__).read_bytes())==protocol['source_sha256']
        case_path=protocol_path.parent/protocol['case_file'];cases_raw=case_path.read_bytes()
        assert sha(cases_raw)==protocol['cases_sha256'] and len(cases_raw)==protocol['cases_bytes']
        out=Path(protocol['output_root']);out.mkdir(mode=0o700,exist_ok=False)
        results=[]
        for name,rows,alpha,cap in read_cases(cases_raw):
            result=solve(rows,alpha,cap);reference=enumerated_reference(rows,alpha,cap)
            assert result['feasible']==reference['feasible']
            if result['feasible']:assert result['best']['mean']==reference['best']['mean']
            results.append({'name':name,'terminal_rows':rows,'alpha':alpha,'cap':cap,
                            'solver':result,'reference':reference,'exact_optimum_agrees':True})
        assert len(results)==protocol['case_count']
        result={'status':'SYNTHETIC_EXACT_REFERENCE_PASSED','cases':results,
                'actual_checkpoint_calls':0,'actual_world_graphs_read':0,'new_fits':0,
                'production_actions':0,'cloud_requests':0,'case_count':len(results)}
    except BaseException as exc:
        result={'status':'FAILED','error':{'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}}
    finally:signal.alarm(0)
    result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
                  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  source_sha256=sha(Path(__file__).read_bytes()),protocol_sha256=args.protocol_sha,
                  runtime={'python':sys.version,'executable':sys.executable,'nice':os.nice(0),
                           'affinity':sorted(os.sched_getaffinity(0)),
                           'numpy_imported':'numpy' in sys.modules,'torch_imported':'torch' in sys.modules})
    output=(json.dumps(encode(result),sort_keys=True,indent=2,allow_nan=False)+'\n').encode();assert len(output)<=1024**2
    if out is not None:
        with (out/'RESULT.json').open('xb') as stream:stream.write(output);stream.flush();os.fsync(stream.fileno())
    print(json.dumps({'status':result['status'],'case_count':result.get('case_count'),
                      'cpu_seconds':result['cpu_seconds'],'wall_seconds':result['wall_seconds'],
                      'result_bytes':len(output),'result_sha256':sha(output)}),flush=True)
    return 0 if result['status']=='SYNTHETIC_EXACT_REFERENCE_PASSED' else 1
if __name__=='__main__':raise SystemExit(main())
