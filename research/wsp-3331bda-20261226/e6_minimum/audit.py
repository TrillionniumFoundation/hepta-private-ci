"""Independent rational audit of every omission, root and one-neuron shortcut.

This does not replace the interval box search. It removes the need to assume
accuracy for the NumPy pruning and dynamic programming preceding that search.
"""
from core import *
from certify_lower import (STATES,TARGET,RIVAL,verify_states,rays,omitted,only_one_neuron,tasks)
from first import first
from extra import newray
from runpy import run_path
from math import isqrt,comb

TABLE=run_path(str(HERE/'replay.py'))
UNIT=2**40
radius=F(5,8)
TOL=F(1,10**12)
PAIRS=((1,5),(2,6),(8,9))


def floor(v):
    return v.numerator//v.denominator


def ceil(v):
    return -floor(-v)


def norm_cap(squares,k):
    q=sum(sorted(squares)[-k:])*UNIT**2
    return F(1+isqrt(floor(q)),UNIT)


def exact_inputs(p,t,c):
    verify_states(p,t,c)
    states=list(check(p,t)[0].values())
    for i in set(STATES):
        assert all(CTX.legal(p,states[i])[j] for j in (0,4,5))
    X=[[F(v)for v in row] for row in c.features[STATES]]
    Z=[[F(v)for v in row] for row in c.pre[STATES]]
    hs=[[F(v)for v in row] for row in c.hidden[STATES]]
    for i,row in enumerate(H):
        coeff=list(map(F,row))
        for x,z,h in zip(X,Z,hs,strict=True):
            assert abs(sum(a*b for a,b in zip(coeff,x,strict=True))-z[i])<F(1,10**12)
            a=abs(z[i])
            assert a<=3
            k=round(1024*a)
            d=a-F(k,1024)
            lo,hi=TABLE['bracket'](k)
            u=F(lo+hi,2*TABLE['B'])
            v=u+(1-u*u)*d*(1+d*(-u+d*(u*u-F(1,3))))
            assert abs(v-h[i]*(1 if z[i]>=0 else -1))+F(80,24)*d**4+F(4,2**53)<TOL
            assert h[-1]==1
    assert all(sum(F(w)**2 for w in series)<(4-radius)**2 for series in O)
    assert max(abs(F(w)) for w in O.flat)<F(1,2)
    return X,Z,hs


def witness_check(y,rhs):
    # Verify signs, slopes and RHS directly on the stored dyadic words.
    assert sum(sum(map(abs,row))for row in y)<=10
    budget=F()
    for i,(a,b,row) in enumerate(zip(TARGET,RIVAL,y,strict=True)):
        if i in (0,4):
            w=row[2 if i==0 else 1]
            assert w>=0 and all(row[l]==0 for l in range(3) if l!=(2 if i==0 else 1))
            threshold=F(1,2) if i==0 else F(3,5)
            v=threshold/2
            bound=v-v**3/3
            assert 0<=(-row[3] if i==0 else row[3])*threshold<=bound*w
            if row[3]==0:
                budget+=w*bound
            continue
        assert a in (4,5)
        m=row[3]*2*(1 if a==5 else -1)
        assert m>=0 and all(row[l]==(-m if b==l+1 else 0) for l in range(3))
    assert 0<=rhs<=budget


def weighted(hs,weights,w,i):
    value=F(w)+sum(row[i]*m for row,m in zip(hs,weights,strict=True))
    error=sum(map(abs,weights))*TOL
    return (abs(value)+error)**2


def single_exact(i,X,Z,hs):
    width=norm_cap([(a-b)**2 for a,b in zip(X[1],X[5],strict=True)],5)
    diff=Z[1][i]-Z[5][i]
    values=[]
    for b in (F(14,5),F(3),F(16,5)):
        a=b*F(1003,1000)
        mult=[F()]*len(X)
        mult[1],mult[5]=a,-b
        base=radius**2+sum(weighted(hs,mult,w,j)-F(w)**2
                         for j,w in enumerate(O[3]) if j!=i)
        limit=F()
        d=width*b
        assert d<1
        for sign in (-1,1):
            u=sign*F(O[3,i])+a-b
            q=u+b*sign*diff
            vertex=max(0,min(radius,q*d/(1-d*d)))
            limit=max(limit,max(0,u)**2,max(0,q+d*vertex)**2-vertex**2)
        values.append(base+limit-F(O[3,i])**2)
    return min(values)


def obstruction(c,data,label,config,K,special):
    X,Z,hs=data
    yf,b,cap=config
    Y=[[F(z)for z in row] for row in yf]
    witness_check(Y,F(b))
    S=[sum(weighted(hs,col,O[a,i],i) for a,col in enumerate(zip(*Y))) for i in range(49)]
    bound=sum(S)-sum(F(v)**2 for v in O.flat)-2*F(b)+radius**2
    vmax=[F()]*(K+1)
    for row in cap:
        vmax=[max([vmax[k]]+[vmax[k-i]+F(row[i-1]) for i in range(1,k+1)])
              for k in range(K+1)]
    assert bound+vmax[K]<-F(1,10000)
    varying=[j for j,col in enumerate(zip(*X)) if max(col)>min(col)]
    # Bounds on Y_sj X_sk in signed integer units of 1/UNIT.
    coeff={}
    for j in varying:
        for a,col in enumerate(zip(*Y)):
            orig=[w*x[j] for w,x in zip(col,X,strict=True)]
            lo=[floor(q*UNIT) for q in orig]
            hi=[ceil(q*UNIT) for q in orig]
            if any(lo) or any(hi):
                coeff[j,a]=lo,hi

    def derivative_bound(j,diam):
        ss=0
        for a in range(4):
            if (j,a) not in coeff: continue
            left,right=coeff[j,a]
            low=sum(min(left[t],0) for t in (0,3,4,7))
            high=sum(max(right[t],0) for t in (0,3,4,7))
            for (s,t),width in zip(PAIRS,diam,strict=True):
                delta=min(max(-left[s],right[s]),max(-left[t],right[t]))
                d=(width*delta+UNIT-1)//UNIT
                low+=max(min(0,left[s])+min(0,left[t]),min(0,left[s]+left[t])-d)
                high+=min(max(0,right[s])+max(0,right[t]),max(0,right[s]+right[t])+d)
            ss+=max(-low,high)**2
        return F(ss,UNIT**2)

    vf=yf.T@c.hidden[STATES]
    sf=((vf+O)**2).sum(0)[:48]
    checked=0
    count=0
    best=1
    for k in range(1,K+1):
        norms=[norm_cap([(u-v)**2 for u,v in zip(X[s],X[t],strict=True)],k)for s,t in PAIRS]
        low=np.zeros(48) if k==1 else cap[:,k-2]
        lim=cap[:,k-1]
        skips=omitted(c.features[STATES],c.pre[STATES],yf,k)*(sf+lim+R**2)[:,None]<(lim-low-1.e-5)[:,None]
        for i in range(48):
            if k==5 and i in special: continue
            diam=[min(UNIT,ceil(UNIT*F(77,100)*(abs(Z[s][i]-Z[t][i])+r*radius)))
                  for (s,t),r in zip(PAIRS,norms,strict=True)]
            n=0
            for j in varying:
                if not skips[i,j]:
                    n+=1
                    continue
                A=derivative_bound(j,diam)
                slack=F(lim[i])-F(low[i])-A*(S[i]+F(lim[i])+radius**2)
                assert slack>0
                best=min(best,slack)
                checked+=1
            count+=sum(comb(n,l) for l in range(k+1))
    return dict(ceiling=float(bound+vmax[K]),omissions=checked,min_slack=float(best),supports=count)


def audit():
    parent=json.loads((HERE/'lower.json').read_bytes())
    alt=json.loads((HERE/'extra.json').read_bytes())
    for doc in (parent,alt):
        assert all(digest(HERE/f)==h for f,h in doc['source'].items())
    c1=get()
    c2=first()[1:]
    info={}
    for key,case in [('627',c1),('10',c2)]:
        c=case[2]
        data=exact_inputs(*case)
        special=[]
        if key=='627':
            special=np.flatnonzero(only_one_neuron(c)<-1.e-4).tolist()
            ceiling=max(single_exact(i,*data) for i in special)
            assert len(special)==32 and ceiling<-F(1,10000)
            info['single']=dict(count=len(special),ceiling=float(ceiling))
        doc=parent if key=='627' else alt
        for name,row in doc['branches'].items():
            if key=='627':
                ray=rays(name=='large')
                count=sum(d['supports']for d in row['cost'].values())
            else:
                ray=newray(name)
                count=row['supported']
            record=obstruction(c,data,name,ray,5 if key=='627' else 4,special)
            assert record['supports']==count
            info[key+'/'+name]=record
    return dict(result=info,source={f:digest(HERE/f)for f in ('audit.py','extra.json','lower.json')})


if __name__=='__main__':
    print(json.dumps(audit(),sort_keys=True,indent=2))
