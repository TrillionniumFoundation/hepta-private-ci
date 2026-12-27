"""A different objective: can a discarded test ever help a future optimal head?"""
from reduced import (F,FAIL,NONE,HERE,tag,digest,singleton,Counter,
                     exposures,plan,json,sys)
from task import channel
import runpy
_main=runpy.run_path(str(HERE/"confirm.py"))
panels,hashes=_main["panels"],_main["hashes"]
from collections import defaultdict
from itertools import pairwise

ONE=F(1)
ZERO=F()
TAIL=F(1,20)


def model(p,t,k):
    """Two external sign paths. Latent sign equals truth at k and 6, else zero."""
    atoms=[]
    f=F(p['failure_probability'])
    for r,events,_ in exposures(p,t):
        masses=[]
        for truth in (0,1):
            m=ONE
            for j,z in events.items():
                if z==FAIL:
                    m*=f
                else:
                    sign=truth if j in (k,6) else 0
                    m*=(1-f)*channel(p['reliability'][j-1])[sign][z]
            masses.append(m)
        x,y=masses
        assert x>0 and y>0
        atoms.append((x,y,x/(x+y),r.fee,r.n))
    assert sum(x[0] for x in atoms)==sum(x[1] for x in atoms)==1
    return atoms


def pieces(atoms,u):
    """Affine masses indexed by loss. Posterior decisions are frozen within a piece."""
    dist=defaultdict(lambda:[ZERO,ZERO])
    for x,y,cut,fee,n in atoms:
        correct=fee-1
        wrong=fee+1
        p0,p1=(correct,wrong) if u<=cut else (wrong,correct)
        dist[p0][0]+=x
        dist[p0][1]-=x
        dist[p1][1]+=y
    return [(loss,*dist[loss]) for loss in sorted(dist,reverse=True)]


def cuts(dist,lo,hi):
    intercept=slope=ZERO
    for loss,a,b in dist:
        intercept+=a
        slope+=b
        if slope:
            t=(TAIL-intercept)/slope
            if lo<t<hi:
                yield t


def score(atoms,u):
    pmf=defaultdict(F)
    calls=accuracy=ZERO
    for x,y,cut,fee,n in atoms:
        a=x*(1-u)
        b=y*u
        pmf[fee-1]+=max(a,b)
        pmf[fee+1]+=min(a,b)
        calls+=(a+b)*n
        accuracy+=max(a,b)
    assert sum(pmf.values())==ONE
    remain=TAIL
    loss=cvar=ZERO
    for L,w in sorted(pmf.items(),reverse=True):
        loss+=L*w
        tail=min(remain,w)
        cvar+=L*tail/TAIL
        remain-=tail
    assert remain==0
    return accuracy,-loss-cvar/4-calls/100


def prior_set(old,new):
    ks={v[2] for v in old+new}|{ZERO,ONE}
    points=set(ks)
    for lo,hi in pairwise(sorted(ks)):
        mid=(lo+hi)/2
        points.add(mid)
        for law in (old,new):
            points.update(cuts(pieces(law,mid),lo,hi))
    return sorted(points)


def witness(p,t,y):
    dates={j for r,e,n in exposures(p,t) for j in e}|{6}
    best=None
    trial=None
    number=0
    for k in sorted(dates):
        old,new=model(p,t,k),model(p,y,k)
        for u in prior_set(old,new):
            ao,jo=score(old,u)
            an,jn=score(new,u)
            assert ao>=an
            top=(ao-an,k,u,jn-jo)
            worst=(jn-jo,k,u,ao-an)
            best=max(best,top) if best else top
            trial=min(trial,worst) if trial else worst
            number+=1
    return best,trial,number


def report_one(panel,indices):
    tally=Counter()
    losses=[]
    deltas=[]
    rows=[]
    low=None
    for j in indices:
        policies,_=plan(panel[j])
        (w,t),=policies['one']
        (v,y),=policies['reduced']
        assert w==v==1
        b,c,n=witness(panel[j],t,y)
        assert b[0]>0
        losses.append(b[0])
        deltas.append(c[0])
        rows.append([j,[str(z) for z in b],[str(z) for z in c],n])
        tally['strict_accuracy']+=1
        tally['prior_points']+=n
        tally['strict_J_drop']+=int(c[0]<0)
        if low is None or low[0]>c[0]:
            low=(*c,j)
    def stats(values):
        return dict(max=float(max(values)),mean=float(sum(values)/len(values)),
                    min=float(min(values)))
    return dict(n=len(indices),worst_delta_J=stats(deltas),max_lost_accuracy=stats(losses),
                counts=dict(tally),seal=tag(rows),
                worst=dict(index=low[-1],delta_J=float(low[0]),k=low[1],
                           prior=str(low[2]),accuracy_lost=float(low[3])))


def main():
    source=json.loads((HERE/'results.json').read_bytes())
    assert source['pins']==hashes()
    reports={}
    for name,panel in panels().items():
        reports[name]=report_one(panel,source['panels'][name]['improvements'])
        print(name,reports[name]['counts'],file=sys.stderr,flush=True)
    pins={x:digest(HERE/x) for x in ('results.json','FUTURE.md','future.py')}
    return dict(panels=reports,pins=pins)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
