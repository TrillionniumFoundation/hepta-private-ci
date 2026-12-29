"""One fixed synthetic-only finite qualification. No files containing data are read."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
from decimal import Decimal,localcontext
from fractions import Fraction as Q
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import robust_kl as r

CASES=(
 ('C00_zero_radius',('1',),(('1/2','1/2'),),(('1','3'),),(('2','4'),),'0',12),
 ('C01_uncertainty_overlap',('1',),(('1/2','1/2'),),(('1','1'),),(('4','4'),),'1/5',12),
 ('C02_point_loss',('1',),(('1/3','1/3','1/3'),),(('1','2','4'),),(('1','2','4'),),'1/8',12),
 ('C03_interval_kink',('1',),(('1/2','1/4','1/4'),),(('1','3','4'),),(('2','4','6'),),'1/10',12),
 ('C04_shared_context_budget',('1/3','2/3'),
   (('1/2','1/4','1/4'),('1/3','1/3','1/3')),
   (('1','3','5'),('5','1','3')),(('2','4','6'),('6','2','4')),'1/12',12),
 ('C05_nontrivial_LP_face',('1',),(('1/4','1/4','1/4','1/4'),),
   (('1','2','2','5'),),(('2','2','4','6'),),'2/5',12))


def plain(x):
    if type(x) is Q:return str(x)
    if type(x) is Decimal:return str(x)
    if isinstance(x,(tuple,list)):return [plain(v) for v in x]
    if type(x) is dict:return {str(k):plain(v) for k,v in x.items()}
    return x


def save(path,value):
    raw=(json.dumps(plain(value),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
    if path.read_bytes()!=raw:raise OSError('Whole result retention')
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def independent_F(mu,p,p0,lower,upper):
    return sum(w*sum((x-y)*(a+b)/2+abs(x-y)*(b-a)/2
                    for x,y,a,b in zip(row,base,lo,hi))
               for w,row,base,lo,hi in zip(mu,p,p0,lower,upper))


def compositions(total,width):
    if width==1:
        yield (total,);return
    for n in range(total+1):
        for tail in compositions(total-n,width-1):yield (n,*tail)


def grid(mu,p0,lo,hi,delta,den):
    rows=[]
    for base in p0:
        rows.append(tuple({'p':tuple(Q(n,den) for n in c),
                           'KL':r.kl_interval((Q(1),),(tuple(Q(n,den) for n in c),),(base,))}
                          for c in compositions(den,len(base))))
    ledger=[];best=None;best_indices=None
    for indices in itertools.product(*(range(len(x)) for x in rows)):
        p=tuple(rows[j][k]['p'] for j,k in enumerate(indices))
        lower=sum(w*rows[j][k]['KL'][0] for j,(w,k) in enumerate(zip(mu,indices)))
        upper=sum(w*rows[j][k]['KL'][1] for j,(w,k) in enumerate(zip(mu,indices)))
        if upper<=delta:status='feasible'
        elif lower>delta:status='infeasible'
        else:raise AssertionError('Predeclared grid contains an unresolved KL boundary')
        f=independent_F(mu,p,p0,lo,hi)
        ledger.append({'indices':indices,'status':status,'F':f})
        if status=='feasible' and (best is None or f<best):best,best_indices=f,indices
    return {'denominator':den,'row_tables':rows,'all_combinations':ledger,
            'count':len(ledger),'best_feasible_F':best,'best_indices':best_indices}


def all_corners(mu,p,p0,lower,upper,certificate):
    counts=[len(row) for row in p0];n=sum(counts);rows=[]
    for bits in itertools.product((0,1),repeat=n):
        k=0;loss0=loss1=Q(0)
        for w,row,base,lo,hi in zip(mu,p,p0,lower,upper):
            for x,y,l,u in zip(row,base,lo,hi):
                a=(l,u)[bits[k]];k+=1;loss0+=w*y*a;loss1+=w*x*a
        actual_lower=-r.log_interval(loss1/loss0)[1]/4
        if (loss1-loss0>certificate['objective']
                or actual_lower<certificate['entropic_gain_lower']):
            raise AssertionError('Independent corner loss/gain gate')
        rows.append({'corner':bits,'old_loss':loss0,'new_loss':loss1,
            'relative_loss':loss1-loss0,'gain_lower':actual_lower})
    if max(x['relative_loss'] for x in rows)!=certificate['objective']:
        raise AssertionError('The relative-loss support function is attained')
    return rows


def main():
    root=Path(__file__).resolve().parent;out=root/'first_qualification_v1';out.mkdir(exist_ok=False)
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(60,65));resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    def deadline(*_):raise TimeoutError('Fixed75-second synthetic qualifier')
    signal.signal(signal.SIGALRM,deadline);signal.alarm(75)
    began=time.monotonic();returns=[];error=None
    files={p.name:{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
           for p in (root/'robust_kl.py',root/'qualification.py',root/'THEORY_ZH.md',root/'PROTOCOL.json')}
    save(out/'SOURCE_BEFORE.json',files)
    try:
        for name,mu,p0,lo,hi,delta,den in CASES:
            mu=tuple(map(Q,mu));p0=tuple(tuple(map(Q,x)) for x in p0)
            lo=tuple(tuple(map(Q,x)) for x in lo);hi=tuple(tuple(map(Q,x)) for x in hi);delta=Q(delta)
            request={'name':name,'mu':mu,'p0':p0,'lower':lo,'upper':hi,'delta':delta,'eta':Q(4),'grid_denominator':den}
            save(out/(name+'.REQUEST.json'),request)
            result=r.solve(mu,p0,lo,hi,delta);save(out/(name+'.SOLVER_RETURN.json'),result)
            enumeration=grid(mu,p0,lo,hi,delta,den);save(out/(name+'.GRID_RETURN.json'),enumeration)
            corners=all_corners(mu,result['policy'],p0,lo,hi,result);save(out/(name+'.CORNERS_RETURN.json'),corners)
            if (result['objective']>enumeration['best_feasible_F']
                    or not 0<=result['certified_optimality_gap_upper']<=Q(1,1<<18)):
                raise AssertionError('Predeclared independent grid/convex gap threshold')
            if name=='C05_nontrivial_LP_face' and result['policy']!=((Q(3,8),Q(3,8),Q(1,4),Q(0)),):
                raise AssertionError('Independent exact clip-face expected policy')
            returns.append({'case':name,'passed':True,'F':result['objective'],'KL':result['KL_interval'],
                'optimality_gap_upper':result['certified_optimality_gap_upper'],
                'grid_count':enumeration['count'],'corners':len(corners),'gain_lower':result['entropic_gain_lower']})
        name,mu,p0,lo,hi,delta,_=CASES[4]
        mu=tuple(map(Q,mu));p0=tuple(tuple(map(Q,x)) for x in p0)
        lo=tuple(tuple(map(Q,x)) for x in lo);hi=tuple(tuple(map(Q,x)) for x in hi)
        monotone=[]
        with localcontext() as ctx:
            ctx.prec=r.PRECISION
            for lam in (Q(1,4),Q(1),Q(4)):
                rows,theta,kink,kl,resid=r.penalty_candidate(mu,p0,lo,hi,r.dec(lam))
                p=r.rationalize(rows,p0,kink);interval=r.kl_interval(mu,p,p0)
                monotone.append({'lambda':lam,'candidate':p,'KL':interval,'theta':tuple(map(str,theta)),
                                 'Decimal_KL_not_certificate':str(kl),'residuals':tuple(map(str,resid))})
        save(out/'C06_MULTIPLIER_MONOTONIC_RETURN.json',monotone)
        if any(a['KL'][0]<=b['KL'][1] for a,b in zip(monotone,monotone[1:])):
            raise AssertionError('Independent exact enclosures of decreasing KL at fixed multipliers')
        rejected=[]
        bad=(('negative_radius',((Q(1),),((Q(1,2),Q(1,2)),),((Q(1),Q(2)),),((Q(2),Q(3)),),Q(-1))),
             ('zero_reference_support',((Q(1),),((Q(1),Q(0)),),((Q(1),Q(2)),),((Q(2),Q(3)),),Q(1,2))),
             ('inverted_interval',((Q(1),),((Q(1,2),Q(1,2)),),((Q(3),Q(2)),),((Q(2),Q(3)),),Q(1,2))))
        for label,args in bad:
            try:r.solve(*args)
            except ValueError as exc:rejected.append({'case':label,'returned_exception':type(exc).__name__,'message':str(exc)})
            else:raise AssertionError('Expected domain rejection '+label)
        save(out/'C07_DOMAIN_REJECTIONS.json',rejected)
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        signal.alarm(0)
        after={p.name:{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
               for p in (root/'robust_kl.py',root/'qualification.py',root/'THEORY_ZH.md',root/'PROTOCOL.json')}
        save(out/'SOURCE_AFTER.json',after)
        if after!=files and error is None:error={'type':'SourceIdentityError','message':'Original source changed'}
        result={'schema':'ndu.robust-action-kl.synthetic-result.v1','passed':error is None,'error':error,
            'completed_cases':returns,'elapsed_seconds':time.monotonic()-began,
            'candidate_model_target_LP_native_calls':0,'only_new_synthetic_finite_math':True,
            'automatic_retry_or_parameter_tuning':False}
        rec=save(out/'RESULT.json',result)
        print(json.dumps({'passed':result['passed'],'result':rec,'completed_cases':len(returns),'error':error}))
    return 0 if error is None else 1


if __name__=='__main__':raise SystemExit(main())
