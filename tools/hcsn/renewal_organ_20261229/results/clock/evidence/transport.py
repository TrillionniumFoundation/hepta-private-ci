"""Transport-aware binary evidence, orthogonal to the old evaluation protocol."""
import importlib.util
import itertools
import math
import os
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('past',ROOT/'past.py')
past=importlib.util.module_from_spec(spec)
spec.loader.exec_module(past)
check=past.require
Q=np.array([0.,.125,0.,.125])
C=np.array([0.,0.,.8,.8])
P=.8
PLAN='a1b986cd06c3648fad6740199bf28f94f1bac81811c3419cceb91172dea16629'
WORLDS=[(.8,0.,0.),(.8,.125,0.),(.8,0.,.8),(.8,.125,.8),
        (.7,0.,.55),(.7,.0625,.55),(.9,.25,.95),(.65,.125,0.),
        ((.8,0.,0.),(.8,.125,.8))]


def sign(v):
    return np.where(v>0,1,-1)


def posterior_label(v):
    # Round numerical deviations from exact ties conservatively toward the negative tie break.
    return np.where(v>.5+1.e-13,1,-1)


def sample(world,n,t,seed):
    rng=np.random.Generator(np.random.PCG64(seed))
    noise=rng.random((n,t))
    flips=rng.random((n,t))
    copies=rng.random((n,t))
    initial=sign(rng.random(n)-.5)
    table=np.broadcast_to(world,(t,3)) if len(world)==3 else np.repeat(world,t//2,axis=0)
    p,q,c=table.T
    inc=sign(flips-q)
    inc[:,0]=initial
    y=np.cumprod(inc,axis=1,dtype='<i2')
    x=np.where(noise<p,y,-y).astype('<i2')
    for j in range(1,t):
        copy=copies[:,j]<c[j]
        x[copy,j]=x[copy,j-1]
    return x,y,p,q,c


def one_model(x,p,q,c):
    n,t=x.shape
    a=np.full(n,.5)
    for j in range(t):
        a=a*(1-2*q[j])+q[j]
        lp=np.where(x[:,j]>0,p[j],1-p[j])
        d=c[j] if j else 0.
        rep=d*(x[:,j]==x[:,j-1]) if j else 0.
        up=a*(rep+(1-d)*lp)
        dn=(1-a)*(rep+(1-d)*(1-lp))
        a=up/(up+dn)
    return a


def blind(x):
    n,t=x.shape
    pos=np.full((n,4),.125)
    neg=pos.copy()
    gate=np.zeros((n,t))
    adj=x.astype(float)
    stop={k:np.zeros((n,2),dtype='i2') for k in ('local','transport','uniform')}
    for j in range(t):
        cp=C if j else np.zeros_like(C)
        prior=(pos+neg)@cp
        repeat=(x[:,j]==x[:,j-1]) if j else np.zeros(n,bool)
        gate[:,j]=prior
        adj[repeat,j]*=(1.-prior[repeat])/(1.+prior[repeat])
        # Each of the four models holds two joint model/state masses.
        pred_p=(1-Q)*pos+Q*neg
        pred_n=(1-Q)*neg+Q*pos
        obs=np.where(x[:,j,None]>0,P,1.-P)
        pos=pred_p*(repeat[:,None]*cp+(1-cp)*obs)
        neg=pred_n*(repeat[:,None]*cp+(1-cp)*(1.-obs))
        mass=(pos+neg).sum(axis=1,keepdims=True)
        pos/=mass
        neg/=mass
        # Conditional forecast to the specified terminal time without future evidence.
        future=.5*((pos+neg)+(pos-neg)*(1-2*Q)**(t-j-1))
        local=pos.sum(1)
        terminal=future.sum(1)
        modelwise=future/(pos+neg)
        for key,action in [('local',np.where(local>=.9,1,np.where(local<=.1,-1,0))),
                           ('transport',np.where(terminal>=.9,1,np.where(terminal<=.1,-1,0))),
                           ('uniform',np.where(np.min(modelwise,axis=1)>=.9,1,
                                             np.where(np.max(modelwise,axis=1)<=.1,-1,0)))]:
            first=(stop[key][:,0]==0)&(action!=0)
            stop[key][first,0]=j+1
            stop[key][first,1]=action[first]
    regular=pos[:,:2].sum(1)/(pos[:,:2]+neg[:,:2]).sum(1)
    slow=(pos+neg)[:,::2].sum(1)>.5
    return local,regular,slow,adj,stop


def batch_cell(cell,x):
    # Vectorized active coordinates of the frozen NumPy path. Zero input nuisance columns.
    n,t=x.shape
    c=cell.config
    w=cell.core
    ba=np.full((n,4),c.initial_boundary)
    aa=np.full((n,4),c.initial_ready)
    for j in range(t+1):
        v=x[:,j,None] if j<t else np.zeros((n,1))
        z=w['input_projection.bias']+v*w['input_projection.weight'][:,0]
        u=z/np.sqrt(np.mean(z*z,axis=1,keepdims=True)+c.rms_eps)
        def site(name):
            return u@w['blocks.0.'+name+'.weight'].T+w['blocks.0.'+name+'.bias']
        q=past.model.affine_coefficients(site('drive'),site('time'),c.dt_min,c.dt_max)
        ba=q['db']*ba+q['g']*aa+q['rb']
        aa=q['da']*aa+q['ra']
    mix=6*(ba-.375)/(1+np.exp(-np.clip(site('gate'),-700,700)))
    z+=c.effective_residual_scale*(mix@w['blocks.0.out.weight'].T+w['blocks.0.out.bias'])
    check(np.count_nonzero(cell.readout[:,4:])==0)
    read=z@cell.readout[:,:4].T
    return read[:,9]-read[:,8]


def single_cell(cell,x):
    v=np.zeros(32)
    st=cell.initial()
    for value in [*x,0.]:
        v[0]=value
        out,st,_=cell.step(v,st,elapsed=1.)
    return past.q.margin(out)


def emwa(x,d):
    z=np.zeros(len(x))
    for j in range(x.shape[1]):
        z=d*z+(1.-d)*x[:,j]
    return d*z


def predict(cells,x,check_original=False):
    mix,plain,pick,adj,stop=blind(x)
    out=dict(last=x[:,-1],majority=sign(x.sum(1)),mixture=posterior_label(mix),no_copy=posterior_label(plain))
    errors={}
    for label,series in [('raw',x.astype(float)),('discount',adj)]:
        for k,cell in cells.items():
            decay=past.model.duration_report(cell,k)['boundary_decay'][0]
            out['ewma_'+label+'_'+k]=sign(emwa(series,decay))
            margin=batch_cell(cell,series)
            out['hcsn_'+label+'_'+k]=sign(margin)
            if check_original:
                exact=np.array([single_cell(cell,row) for row in series])
                difference=np.abs(exact-margin)
                errors[label+'_'+k]=dict(cases=len(series),bit_differences=int(np.sum(exact.view('<u8')!=margin.view('<u8'))),
                                          maximum=float(np.max(difference)),different_signs=int(np.sum(sign(exact)!=sign(margin))))
                check(np.array_equal(sign(exact),sign(margin)))
        for model in ('hcsn','ewma'):
            prefix=model+'_'+label
            out[prefix+'_route']=np.where(pick,out[prefix+'_slow'],out[prefix+'_fast'])
    return out,stop,errors,mix,plain


def exact_mass(x):
    # Integer oracle. Common denominator 10 * 200^(t-1) per model.
    n,t=x.shape
    check(t<=8)
    p=np.where(x[:,0,None]>0,4,1).astype('<i8')*np.ones((1,4),dtype='<i8')
    m=5-p
    a=np.array([0,1,0,1])
    b=np.array([0,0,4,4])
    for j in range(1,t):
        lp=np.where(x[:,j,None]>0,4,1)
        rep=5*b*(x[:,j,None]==x[:,j-1,None])
        p,m=(((8-a)*p+a*m)*(rep+(5-b)*lp), ((8-a)*m+a*p)*(rep+(5-b)*(5-lp)))
    den=10*200**(t-1)
    check(np.all((p+m).sum(0)==den))
    return p,m,den


def short(cells):
    x=np.array(list(itertools.product((-1,1),repeat=8)),dtype='i2')
    pos,neg,den=exact_mass(x)
    guesses,stop,err,mix,plain=predict(cells,x,True)
    aa,bb=pos.sum(1),neg.sum(1)
    c,d=pos[:,:2].sum(1),neg[:,:2].sum(1)
    check(np.array_equal(guesses['mixture'],sign(aa-bb)) and np.array_equal(guesses['no_copy'],sign(c-d)))
    check(np.max(abs(mix-aa/(aa+bb)))<1.e-13 and np.max(abs(plain-c/(c+d)))<1.e-13)
    scores={k:int(np.where(y>0,aa,bb).sum()) for k,y in guesses.items()}
    scores['known_model']=int(np.maximum(pos,neg).sum())
    upper=int(np.maximum(aa,bb).sum())
    check(scores['mixture']==upper)
    return dict(denominator=den*4,correct_mass=scores,blind_optimal_mass=upper,
                fraction={name:s/(den*4)for name,s in scores.items()},reference=err,
                frozen_calls=4*len(x)*9,strings=len(x),unique_ties=int(np.count_nonzero(aa==bb)))


def timing(stop,truth):
    n,t=truth.shape
    row={}
    for name,info in stop.items():
        at,a=info.T
        accepted=a!=0
        s=int(accepted.sum())
        right=int((a==truth[:,-1]).sum())
        local=int((a==truth[np.arange(n),at-1]).sum())
        row[name]=dict(n=n,issued=s,abstain=n-s,terminal_correct=right,
                       local_correct=local,terminal_errors=s-right,
                       all_correct_fraction=right/n,coverage=s/n,
                       selective_error=(s-right)/s if s else None,
                       mean_stopping_tick=float(at[accepted].mean())if s else None)
    return row


def compare(a,b,y):
    return dict(repair=int(np.sum((a==y)&(b!=y))),loss=int(np.sum((a!=y)&(b==y))),
                same_right=int(np.sum((a==y)&(b==y))),same_wrong=int(np.sum((a!=y)&(b!=y))))


def evaluate(truth,guesses,stop):
    y=truth[:,-1]
    return dict(n=len(truth),correct={name:int((s==y).sum()) for name,s in guesses.items()},
        paired={a+'_vs_'+b:compare(guesses[a],guesses[b],y) for a,b in [
            ('mixture','no_copy'),('mixture','hcsn_raw_fast'),('mixture','hcsn_raw_slow'),
            ('mixture','known_model'),('hcsn_discount_route','hcsn_raw_route'),
            ('ewma_discount_route','ewma_raw_route'),('hcsn_discount_route','ewma_discount_route'),
            ('hcsn_discount_route','mixture')]},stopping=timing(stop,truth))


def long(cells):
    worlds=[]
    labels=[]
    proposals=[]
    gates=[]
    for i,world in enumerate(WORLDS):
        x,y,p,q,c=sample(world,4096,64,20261230+i)
        methods,stop,_,_,_=predict(cells,x)
        methods['known_model']=posterior_label(one_model(x,p,q,c))
        labels.append(y)
        proposals.append(methods)
        gates.append(stop)
        worlds.append(dict(conditions=world,**evaluate(y,methods,stop)))
    def combined(a,b):
        return evaluate(np.vstack(labels[a:b]),{k:np.concatenate([r[k]for r in proposals[a:b]])for k in proposals[0]},
                        {k:np.vstack([g[k]for g in gates[a:b]]) for k in gates[0]})
    return dict(worlds=worlds,in_prior=combined(0,4),beyond=combined(4,9),total=combined(0,9))


def confound():
    def changes(p,q):
        return (1-(2*p-1)**2*(1-2*q))/2
    table=[]
    for a,b in [(.65,.8),(.8,.8),(.65,.65),(.8,.65)]:
        x,_,_,_,_=sample((a,0.,0.),4096,64,7300001)
        z,_,_,_,_=sample((b,.125,0.),4096,64,7300001)
        h=np.count_nonzero(np.diff(x),axis=1)
        g=np.count_nonzero(np.diff(z),axis=1)
        table.append(dict(static_p=a,markov_p=b,static_mean=changes(a,0.),markov_mean=changes(b,.125),
                     static_chosen_correct=int(np.sum(h>=26)),markov_chosen_correct=int(np.sum(g<26)),
                     balanced=float((np.sum(h>=26)+np.sum(g<26))/8192)))
    return table


def alias_test():
    x=np.array(list(itertools.product((-1,1),repeat=8)),dtype='i2')
    # Integer path masses again. World A: q=1/10, p=1, c=0.
    # World B: q=1/2, p=4/5, c=4/5. Denominator 10*50^7.
    same=x[:,1:]==x[:,:-1]
    a=5*np.prod(np.where(same,45,5),axis=1,dtype='<i8')
    pos=np.where(x[:,0]>0,4,1)
    neg=5-pos
    for j in range(1,8):
        fresh=np.where(x[:,j]>0,4,1)
        durable=20*same[:,j-1]
        prev=pos+neg
        pos,neg=(durable+fresh)*prev,(durable+5-fresh)*prev
    den=10*50**7
    check(int(a.sum())==den and np.array_equal(a,pos+neg))
    success=int(np.where(x[:,-1]>0,pos,neg).sum())
    check(success*25==14*den)
    stay=same[:,-1]
    correct=np.where(x[:,-1]>0,pos,neg)
    check(np.all(correct[stay]*15==8*a[stay])and np.all(correct[~stay]*5==4*a[~stay]))
    # Second pair. After eight fresh static readings, deterministic stale tail.
    # The worlds differ only by a hidden flip before the tail. Their oracle
    # policies are opposite unless the posterior hits a tie.
    k=np.sum(x>0,axis=1)
    left=4**k
    right=4**(8-k)
    exact=int(np.maximum(left,right).sum())
    den2=int((left+right).sum())
    return dict(equivalent_observed_strings=len(x),denominator=den,accuracy_a=1.,accuracy_b=success/den,
                repeat_confidence_b='8/15',change_confidence_b='4/5',stale_tail=dict(oracle_mass=exact,
                denominator=den2,oracle_rate=exact/den2,blind_equal_prior_rate=.5))


def main():
    os.umask(0o077)
    require_plan=past.digest((ROOT/'PLAN_ZH.md').read_bytes())
    check(require_plan==PLAN)
    cells,_,_,_=past.open_release(sys.argv[1])
    out=dict(plan=PLAN,noise_confound=confound(),unidentifiability=alias_test(),
             short=short(cells),long=long(cells))
    past.record('transport_result.json',out)


if __name__=='__main__':
    main()
