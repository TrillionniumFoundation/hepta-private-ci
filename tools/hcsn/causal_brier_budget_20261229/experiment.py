"""Archive-only experiment. State and loss budgets reset once per workflow."""
from safe_head import *
import sys,json,tempfile,random
import numpy as np
sys.path.insert(0,str(HERE.with_name('causal_risk_blend_20261229')))
import compare_heads as c


def checks(native):
    grid=[0,1,2,Q//2-1,Q//2,Q//2+1,5*Q//6-1,5*Q//6,5*Q//6+1,Q-1,Q]
    for p in grid:
        for target in grid:
            for w in [0,1,Q-1,Q,Q+1,INITIAL,D-1,D]:
                out=native(p,target,w)
                if not w:require(out==(p,0,0),'zero budget')
    rng=random.Random(87042)
    for _ in range(10000):
        native(rng.randrange(Q+1),rng.randrange(Q+1),rng.randrange(D+1))
    pack=lambda *v:struct.pack('<'+'Q'*len(v),*v)
    for data,n in [(b'',24),(pack(Q,Q),24),(pack(0,1,0,0),24),(pack(0,0,0),16),
                   (pack(Q,0,0),32),(pack(Q+1,0,0),24),(pack(0,Q+1,0),24),
                   (pack(0,0,D+1),24),(pack(2**64-1,Q,D),24)]:
        native.invoke(data,n,True)
    e=Editor(native)
    for f in (lambda:e.reveal(0),lambda:e.predict(True,1),lambda:e.predict(0,Q+1)):
        try:f()
        except ValueError:pass
        else:raise AssertionError('must reject')
    e.predict(Q//2,3*Q//4)
    for f in (lambda:e.reveal(False),lambda:e.predict(Q//2,Q),lambda:e.reveal(2)):
        try:f()
        except ValueError:pass
        else:raise AssertionError('must reject')
    e.reveal(1)
    return dict(edge=len(grid)**2*8,random=10000,order=6)


def trial(op,p,e,y,spans,adaptive):
    q=[]
    nominal=[]
    bound=0
    T=0
    changes=0
    peak=0
    runs=0
    negative=0
    max_extra=0
    max_unprojected=0.
    signed_cost=0
    for _,n in spans:
        runs+=1
        st=Editor(op,adaptive)
        loss=0
        exact=0.
        rawdelta=0
        move=0
        for _ in range(n):
            x,z=int(p[T]),int(e[T])
            chosen,r=st.predict(x,z)
            require(cell(chosen)==cell(x) and cell(r)==cell(x),'joint boundaries')
            C=clip(st.B,0,st.A)
            u=x+(C/st.A)*(clip(z,*cell(x))-x)
            label=int(y[T])
            st.reveal(label)
            require(st.balance>=0,'funds')
            v=Q*label
            loss+=(chosen-v)**2-(x-v)**2
            exact+=((u-v)/Q)**2-((x-v)/Q)**2
            rawdelta+=(r-v)**2-(x-v)**2
            signed_cost+=(chosen-v)**2-(r-v)**2
            bound=max(bound,loss)
            move+=abs(chosen-r)*(2*Q-abs(chosen-r))
            peak=max(peak,abs(st.B).bit_length(),st.A.bit_length())
            max_extra=max(max_extra,rawdelta)
            require(loss+st.balance<=INITIAL,'prefix budget')
            if adaptive:
                require(abs(u-r)<=.50000001,'nearest')
                max_unprojected=max(max_unprojected,exact)
                require(exact<=math.log(st.A/D)+1e-12,'real regret')
                require(loss<=rawdelta+move,'guard cost')
            q.append(chosen)
            nominal.append(r)
            changes+=int(r!=chosen)
            T+=1
        negative+=int(loss>0)
    require(T==len(p),'coverage')
    return (np.array(q,dtype='i8'),np.array(nominal,dtype='i8'),
        dict(steps=T,runs=runs,projected=changes,workflows_worse=negative,
             max_prefix_excess=bound/D,unprotected_max_prefix_excess=max_extra/D,
             continuous_ftl_max_excess=max_unprojected if adaptive else None,
             signed_protection_cost=signed_cost/D,accumulator_bits=peak))


def summary(p,q,y,spans,cost):
    a=c.audit(p/Q,q/Q,y,spans,cost)
    return {k:a[k] for k in ('brier','changed','alarm_flips','by_repo','fp','fn','repo_wins','repo_losses')}


def run(native):
    tests=checks(native)
    records,rows,_=c.sources()
    panels={}
    for tag in ('short','long'):
        cost,spans,y,_=records[tag,'0.1B']
        table={}
        experts=c.experts(rows[tag],tag)
        for size in ('0.1B','0.5B','1B'):
            parent=records[tag,size][3] if (tag,size) in records else c.supplement(size)
            p=c.encode(parent,'q24')
            current={'parent':summary(p,p,y,spans,cost)}
            for expert in ('four','jeffreys'):
                e=c.encode(experts[expert],'q24')
                prior=c.project(p,c.blend(p,e,'q24',False),'q24',cost)
                previous=summary(p,prior,y,spans,cost)
                for adaptive in (False,True):
                    q,r,meta=trial(native,p,e,y,spans,adaptive)
                    current[expert+('_adaptive' if adaptive else '_half')]=dict(
                        guarded=summary(p,q,y,spans,cost),nominal=summary(p,r,y,spans,cost),
                        previous_single_boundary=previous,**meta)
            table[size]=current
        panels[tag]=table
    return dict(panels=panels,native=native.info,budget=INITIAL/D,tests=tests)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as directory:
        data=run(Native(directory))
    print(json.dumps(data,sort_keys=True,allow_nan=False,indent=2))
