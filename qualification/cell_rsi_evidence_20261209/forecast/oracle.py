from fractions import Fraction as F
from itertools import product,combinations
from pathlib import Path
import hashlib,json,math,sys,time
from functools import lru_cache
from decimal import Decimal,localcontext

ROOT=Path(__file__).resolve().parent
PLAN=json.loads((ROOT/'PLAN.json').read_bytes())
ENV=tuple((F(x['q']),F(x['eta'])) for x in PLAN['environment'])
HALF=F(1,2)
words=lambda n: list(product((0,1),repeat=n))
def trans(v,q):
    return (v[0]*(1-q)+v[1]*q,v[0]*q+v[1]*(1-q))

@lru_cache(None)
def component(k,word):
    if not word:return (HALF,HALF)
    q,eta=ENV[k]
    prior=trans(component(k,word[:-1]),q)
    obs=word[-1]
    return tuple(p*((1-eta) if y==obs else eta) for y,p in enumerate(prior))

def law(word,k=None):
    if k is not None:return sum(component(k,word))
    return (law(word,0)+law(word,1))*HALF

def augmented(word):
    # Independently propagate an explicit four-state hidden distribution, joint in context and state.
    weights=[F(1,4)]*4
    for observed in word:
        nxt=[]
        for dst in range(4):
            env,z=divmod(dst,2)
            q,eta=ENV[env]
            prob=sum(weights[src]*((1-q) if src%2==z else q) for src in range(4) if src//2==env)
            nxt.append(prob*((1-eta) if z==observed else eta))
        weights=nxt
    joint=sum(weights[state]*((1-ENV[state//2][0]) if state%2 else ENV[state//2][0]) for state in range(4))
    return sum(weights),joint

def latent_paths(word):
    # Brute latent path summation, used for all length-five observation strings.
    prob=F(0);one=F(0)
    for k,(q,eta) in enumerate(ENV):
        for states in words(len(word)):
            weight=F(1,4)
            for i,(z,obs) in enumerate(zip(states,word)):
                weight*=1-eta if z==obs else eta
                if i:weight*=q if states[i-1]!=z else 1-q
            prob+=weight
            one+=weight*((1-q) if states[-1] else q)
    return prob,one

def rank(matrix):
    a=[list(r) for r in matrix];i=0
    for j in range(len(a[0])):
        pivot=next((row for row in range(i,len(a)) if a[row][j]),None)
        if pivot is None:continue
        a[i],a[pivot]=a[pivot],a[i]
        x=a[i][j];a[i]=[v/x for v in a[i]]
        for l in range(len(a)):
            if l!=i and a[l][j]:
                q=a[l][j];a[l]=[u-q*v for u,v in zip(a[l],a[i])]
        i+=1
        if i==len(a):break
    return i

def determinant(a):
    if len(a)==1:return a[0][0]
    return sum(((-1)**j)*a[0][j]*determinant([r[:j]+r[j+1:] for r in a[1:]]) for j in range(len(a)))

def hankel(k):
    support=words(3)
    m=[[law(i+j,k) for j in support] for i in support]
    r=rank(m)
    for ids in combinations(range(8),r):
        if rank([m[i] for i in ids])!=r:continue
        for js in combinations(range(8),r):
            d=determinant([[m[i][j] for j in js] for i in ids])
            if d:return dict(rank=r,rows=[''.join(map(str,support[i])) for i in ids],cols=[''.join(map(str,support[j])) for j in js],determinant=str(d))
    raise ValueError('no rank witness')

def dec(x):return Decimal(x.numerator)/Decimal(x.denominator)
def scores():
    names=['joint','four_state','fixed_equal_weight','fixed_A','fixed_B','last_observation','prior','environment_disclosed']
    scores={n:{'brier':F(0),'error':F(0),'logloss':Decimal(0)} for n in names}
    rows=[];mass=F(0);redraw=0
    for w in words(PLAN['T']):
        L=[law(w,k) for k in range(2)]
        p=[trans(component(k,w),ENV[k][0])[1]/L[k] for k in range(2)]
        mix=sum(L)/2
        post=sum(p[k]*L[k] for k in range(2))/sum(L)
        alt,one=augmented(w)
        assert alt==mix and one==post*mix
        last=(1 if w[-1] else -1)
        # Marginal probability with only the most recent visible observation in the true mixture.
        one_lag=HALF+last*sum((1-2*q)*(1-2*eta) for q,eta in ENV)/4
        vals=[post,one/alt,(p[0]+p[1])/2,p[0],p[1],one_lag,HALF,None]
        for i,name in enumerate(names):
            targets=[(L[k]/2,p[k],p[k]) for k in range(2)] if name=='environment_disclosed' else [(mix,post,vals[i])]
            for weight,target,pred in targets:
                scores[name]['brier']+=weight*(target*(1-pred)**2+(1-target)*pred**2)
                scores[name]['error']+=weight*((1-target) if pred>=HALF else target)
                scores[name]['logloss']-=dec(weight)*(dec(target)*dec(pred).ln()+(1-dec(target))*(1-dec(pred)).ln())
        mass+=mix
        if (post>=HALF)!=((p[0]+p[1])/2>=HALF):redraw+=1
        rows.append(dict(history=''.join(map(str,w)),probability=str(mix),posterior_A=str(L[0]/sum(L)),future_target_one=str(post),
                         experts=list(map(str,p)),fixed_equal=str((p[0]+p[1])/2),last=str(one_lag)))
    assert mass==1 and scores['joint']==scores['four_state']
    assert scores['joint']['brier']<scores['fixed_equal_weight']['brier']
    return rows,{n:{k:str(v) for k,v in r.items()} for n,r in scores.items()},redraw

def run():
    start,cpu=time.perf_counter_ns(),time.process_time_ns()
    assert law((),0)==law((),1)==1
    lag=[[(1-2*eta)**2*(1-2*q)**l for l in (1,2)] for q,eta in ENV]
    assert lag[0][0]==lag[1][0] and lag[0][1]!=lag[1][1]
    assert all(law(w,0)==law(w,1) for w in words(2))
    for w in words(5):assert augmented(w)==latent_paths(w)
    with localcontext() as c:c.prec=55;rows,metrics,n_diff=scores()
    h={str(k):hankel(k) for k in [0,1,None]}
    out=dict(autocorrelations=[list(map(str,r)) for r in lag],three_symbol_hankel=h,metrics=metrics,
       exact_classification_decision_differences=n_diff,histories=len(rows),brute_force_length5_crosschecks=32,
       model_training_calls=0,random_draws=0,correctness_claim='Linear predictive state of the observation process; no bound on neural scalar encodings. Independent four-state recurrence equals factorized expert/weight recursion on every eight-observation history.',
       plan_sha256=hashlib.sha256((ROOT/'PLAN.json').read_bytes()).hexdigest(),code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
       wall_ns=time.perf_counter_ns()-start,cpu_ns=time.process_time_ns()-cpu)
    for name,data in [('HISTORIES.json',rows),('RESULT.json',out)]:
        with (ROOT/name).open('x') as f:json.dump(data,f,indent=2);f.write('\n')
    print(json.dumps({'histories':len(rows),'rank':h['None']['rank'],'cpu_ns':out['cpu_ns']}))
if __name__=='__main__':run()
