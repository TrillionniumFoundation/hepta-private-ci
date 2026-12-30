"""Independent Decimal arithmetic, exact binary64 input moments, and fee hurdle inversion."""
from decimal import Decimal as D
from fractions import Fraction as F
from functools import lru_cache
from struct import unpack
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture_gate import UNIT,ensure,fees,BASE,ORIGINAL,CATALOG,tariff

RHO,LAM,BETA=map(D.from_float,(.02,.005,.1))
ONE=D(1)


def dec(x):
    if isinstance(x,F):return D(x.numerator)/x.denominator
    return D(x)


def ratio(x):return F(int(x['numerator']),int(x['denominator']))


def word(x):
    number=unpack('>d',bytes.fromhex(x))[0]
    return F.from_float(number)


def law_terminal(law,image,k,copy=False):
    m=ratio(law['image_point_mse']) if image else F(1)
    if copy:m=F(0)
    means=list(map(ratio,law['joint_video_mse_means']))
    cov=[list(map(ratio,row)) for row in law['joint_video_mse_covariance']]
    ensure(all(0<=a<=1 for a in (m,*means)) and len(cov)==4 and all(len(row)==4 for row in cov),'moments')
    var=sum((sum(row[:k],F(0)) for row in cov[:k]),F(0))/64
    return terminal(-m/2-(sum(means[:k],F(0))+4-k)/8,var)


def terminal(mu,var=F(0)):
    ensure(-1<=mu<=0 and 0<=var<=F(1,4),'Y domain')
    return dec(mu)-BETA*((ONE+dec(var)).sqrt()-ONE)


def realization(r):
    im=word(r['loss']['image'])
    vid=tuple(map(word,r['loss']['video']))
    ensure(len(vid)==4 and all(0<=a<=1 for a in (im,*vid)),'observed F64')
    return im,vid,terminal(-im/2-sum(vid)/8)


def h(x):
    q=x.exp()
    return (ONE+RHO)*x+LAM*((q+ONE/q)/2).ln()


@lru_cache(maxsize=4096)
def inv(rhs):
    # Independent Newton iteration for validation only. The guard does not solve roots.
    x=rhs/(ONE+RHO)
    for i in range(10):
        q=(2*x).exp()
        v=h(x)-rhs
        if abs(v)<D('1e-103'):break
        x-=v/(ONE+RHO+LAM*(q-1)/(q+1))
    ensure(abs(h(x)-rhs)<D('1e-98') and -4<=x<=0,'inverse')
    return x


def value(T,costs,audit=None):
    seq=[]
    u=dec(T)
    for ticks in reversed(costs):
        rhs=u-D(ticks)/UNIT
        u=inv(rhs)
        if audit is not None:audit.append((rhs,u))
        seq.append(u)
    return seq[-1]


def hurdle(U,costs):
    # Lift from full value back to the original terminal certainty equivalent.
    x=dec(U)
    for ticks in costs:x=h(x)+D(ticks)/UNIT
    return x


def all_cases():
    for n in CATALOG:
        if n=='ndu' or n==ORIGINAL:yield n,True,4,False
        elif n==CATALOG[1]:yield n,False,0,False
        elif n==CATALOG[2]:yield n,True,0,False
        elif n==CATALOG[3]:yield n,False,4,False
        elif n==BASE:yield n,True,4,True


def replay(case,archive,stats):
    orig=case['routes']['ndu']
    laws=case['law']
    scores={}
    for name,image,k,copy in all_cases():
        r=case['routes'][name]
        work=r['native']
        costs=fees(image,k,name=='ndu',copy,work)
        ensure(tuple(r['fees'])==costs,'stage fees')
        im,vid,t=realization(r)
        ensure((not copy or im==0) and (image or im==1),'image absence/copy')
        if name=='ndu':primary=(im,vid)
        elif k==4:ensure(vid==primary[1],'shared observations')
        if image and not copy:ensure(primary[0]==im,'image invariance')
        if k==0:ensure(vid==(F(1),)*4,'missing video')
        estimate=law_terminal(laws,image,k,copy)
        trace=[]
        ua=value(estimate,costs,trace)
        ub=value(t,costs,trace)
        expected=archive[case['request'],name]
        ensure(len(trace)==len(expected)==18,'root count')
        for pair,prev in zip(trace,expected):
            for key,v,q in zip(('argument','value'),pair,prev[:2]):
                stats[key]=max(stats[key],abs(v-D(q)))
            stats['saved_residual']=max(stats['saved_residual'],abs(h(D(prev[1]))-D(prev[0])))
            stats['roots']+=1
        vals=[trace[7][1],ua,trace[16][1],ub]
        stats['max_score_delta']=max(stats['max_score_delta'],*(abs(a-D(b)) for a,b in zip(vals,r['scores'])))
        scores[name]=(ua,ub,estimate,t)
    catalog={}
    for image in (False,True):
        for k in range(5):
            name=f'image{int(image)}_video{k}'
            q=case['plans'][name]
            costs=fees(image,k,True,False,orig['native'])
            ensure(costs[1:]==tuple(q['fees']),'catalogue charge')
            values=[F(t,UNIT) for t in q['atoms']]
            ensure(len(values)==laws['atom_count'],'atom count')
            mean=sum(values)/len(values)
            var=sum((v-mean)**2 for v in values)/len(values)
            floor=value(terminal(mean,var),costs[1:])
            raw=value(law_terminal(laws,image,k),costs[1:])
            stats['catalogue_max_delta']=max(stats['catalogue_max_delta'],abs(floor-D(q['quantized'])),
                                             abs(raw-D(q['unquantized'])))
            lo,hi=map(word,q['enclosure'])
            ensure(dec(lo)<=floor<=dec(hi) and -D('1e-96')<=raw-floor<=D('1e-10'),'enclosure and floor')
            stats['plans']+=1
            catalog[name]=raw
    ensure(max(catalog,key=catalog.get)=='image1_video4','selection')
    ex=case['comparison']
    ensure(max(CATALOG[1:],key=lambda a:scores[a][0])==ex['best_reference']==BASE,'estimated comparator')
    ensure(max(CATALOG[1:],key=lambda a:scores[a][1])==BASE,'post comparator coincidence')
    for side,key in enumerate(('estimated_setup_advantage_decimal','ex_post_advantage_decimal')):
        stats['max_score_delta']=max(stats['max_score_delta'],
                         abs(scores['ndu'][side]-scores[BASE][side]-D(ex[key])))
    return scores


def savings(case,scores,side):
    c=tuple(case['routes']['ndu']['fees'])
    b=tuple(case['routes'][BASE]['fees'])
    w=case['routes']['ndu']['native']
    m=dec(ratio(case['law']['image_point_mse']) if not side else word(case['routes']['ndu']['loss']['image']))
    ref=scores[BASE][side]
    u=scores['ndu'][side]
    T=scores['ndu'][2+side]
    R=scores[BASE][2+side]
    ensure(abs(T-R+m/2)<D('1e-100'),'video cancellation')
    trial={'observed':c,'no_native':(c[0]-w,*c[1:]),'equal_setup':(b[0],*c[1:]),
           'free_setup':(0,*c[1:]),'equal_all_fees':b,'free_all':(0,)*9}
    diffs={k:value(T,f)-ref for k,f in trial.items()}
    ensure(max(diffs.values())<0,'even total unilateral waiver')
    fee_excess=hurdle(ref,c)-R
    lo,hi=tariff(c,b)
    ensure(dec(lo)<=fee_excess<=dec(hi),'fee threshold')
    T_need=hurdle(ref,c)-T
    needed_setup=value(T,c[1:])-h(ref)
    ensure(needed_setup<0,'fee break-even')
    perfect=value(D(0),c)
    perfect_motion=value(-m/2,c)
    free_perfect_motion=value(-m/2,(0,)*9)-ref
    cutoff=-2*hurdle(ref,(0,)*9)
    ensure(free_perfect_motion<0 and m>cutoff,'free and perfect video')
    return dict(image_mse=m,net=u,base=ref,gap_by_fee=diffs,
          free_perfect_motion_unchanged_image=free_perfect_motion,
          maximum_image_error_for_free_perfect_video_gain=cutoff,
          terminal=T,base_terminal=R,fee_hurdle=fee_excess,terminal_improvement_to_tie=T_need,
          break_even_setup_ticks=needed_setup*UNIT,
          perfect_image_same_motion=value(R,c)-ref,perfect_motion_same_image=perfect_motion-ref,
          all_perfect=perfect-ref,perfect_credit_sufficient=perfect>ref,
          advantage_vs={a:u-scores[a][side] for a in CATALOG[1:]},
          denominator_ticks=sum(c),baseline_ticks=sum(b))
