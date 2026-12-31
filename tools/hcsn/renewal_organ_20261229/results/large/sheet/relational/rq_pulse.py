"""Exhaustive isolated-pulse controls at all allowed positions. No task input."""
from rq_clock import *
from itertools import product
def context(lib,a,b):
    return lib.merge(lib.semantic(*diff(lib,step(lib,a,0))),lib.semantic(*diff(lib,step(lib,b,0))))
def impulse(lib,n=512):
    check(1<=n<=512,'bound')
    pos=[((bits(.5),)*4,)*2];neg=pos.copy()
    for i in range(n):
        pos.append(step(lib,pos[-1],1))
        neg.append(step(lib,neg[-1],-1))
        check(real(context(lib,pos[-1],neg[-1]))==0,'silence')
    ports=np.zeros((2,n,3),dtype='i4')
    limits=np.full((2,n,2),math.inf)
    num=0;gap=[math.inf,math.inf]
    for a in range(n):
        more=step(lib,neg[a],1);less=step(lib,pos[a],-1)
        for b in range(n-a):
            left=context(lib,pos[a+b+1],more)
            right=context(lib,less,neg[a+b+1])
            value=real(left)
            check(value==-real(right),'sign symmetry')
            for role,cut in enumerate([1/8,7/8]):
                choice=lib.choose(left,role)
                check(choice==choose(value,role),'comparison')
                check(lib.choose(right,role)==[0,2,1][choice],'mirrored choice')
                ports[role,b,choice]+=1
                limits[role,b]=np.minimum(limits[role,b],[value,-value])
                gap[role]=min(gap[role],abs(value-cut),abs(value+cut))
            if b<n-a-1:
                more=step(lib,more,-1);less=step(lib,less,1)
            num+=1
    def group(r):
        p=ports[r]
        positive=np.flatnonzero(p[:,1]>0)
        certain=np.flatnonzero(p[:,0]==0)
        check(np.array_equal(positive,np.arange(len(positive)))and np.array_equal(certain,np.arange(len(certain))),'contiguous')
        return dict(possible=len(positive),certain=len(certain),wrong_direction=int(p[:,2].sum()),
            ambiguous_prefix_count=int(((p[:,0]>0)&(p[:,1]>0)).sum()),minimum_gap=gap[r],
            first_deltas=[[i,float(l),float(-h),p[i].tolist()]for i,(l,h)in enumerate(limits[r,:12])])
    return dict(n=n,pairs=num,neutral=n,order=group(0),count=group(1),all_signs_opposite=True)
def cross(lib):
    bank=Bank(rows(),lib)
    mismatch=[0,0];overrides=[0,0];s=0;first=[None,None]
    for n in range(1,8):
        for x in product((-1,0,1),repeat=n):
            s+=1
            for r in (0,1):
                c,e=[bank.decide(x,r,z)for z in ('clock','ewma')]
                if c!=e and first[r]is None:first[r]=dict(x=x,hcsn=c,ewma=e)
                mismatch[r]+=int(c!=e)
                last=next((v for v in x[::-1]if v),0)
                overrides[r]+=int(last and c!=0 and c!=(1 if last>0 else 2))
    return dict(strings=s,ewma_disagree=mismatch,first_disagree=first,opposite_last=overrides,bank=bank.details())
def verify(lib,out):
    raw=dict(isolated=impulse(lib),multi=cross(lib))
    print(write(out/'rq_pulse.json',raw))
    print(raw)
