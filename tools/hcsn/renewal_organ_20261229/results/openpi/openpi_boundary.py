"""Exact threshold geometry and observational limits of the train-side emission edits."""
import sys,json
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from openpi_edit import collect
from openpi_param import bits,analytic,read,tablehash
def check(x):
    if not x:raise ValueError('edit boundary')
def changes(u,v,k):
    return (u[k]>0)!=(v[k]>0)
def hash_sign(a):
    return tablehash([int(v>0)for v in a])
def path(u,v,exposure):
    active=range(2048,4096)
    moments=Counter()
    entries=Counter()
    directions=Counter()
    for k in active:
        if not changes(u,v,k):continue
        t=F(-u[k],v[k]-u[k]);check(0<t<1)
        moments[str(t)]+=1
        entries[str(t)]+=exposure[k]
        directions['open'if v[k]>0 else 'close']+=1
    return dict(times=moments,candidates=entries,changes=directions,
          visited=sum(k in exposure and changes(u,v,k)for k in active),
          unobserved=sum(k not in exposure and changes(u,v,k)for k in active))
def radius(a,keys):
    z,k=min((F(abs(a[k]),sum(bits(k))),k)for k in keys)
    x=bits(k);sign=1 if a[k]>0 else -1
    check(a[k]-sign*z*sum(x)==0)
    return [str(z),k,a[k],sum(x)]
def main(root):
    records=json.loads((HERE/'openpi_ports.json').read_bytes())
    banks=read({k:records[k]for k in ['emit','place','link','subject','commit']})
    seen,total=collect(root,banks)
    exposure=Counter()
    # actual occurrences, candidate's own labels and first three limit, no alternative slot reassignment
    correct=Counter()
    for t,f in seen:
        for pos,(k,j,y,ok,hit,exact)in enumerate(f):
            exposure[k]+=1
            if hit:correct[k]+=1
    support=[k for k in exposure if correct[k]and correct[k]!=exposure[k]]
    active=range(2048,4096);ports=['emit','one','two']
    v=[records[k]['assignment']['coefficients']for k in ports]
    a=[analytic(w)for w in v]
    for i,t in enumerate(a):
        check(tablehash(t)==records[ports[i]]['short_sha'])
        check(all(t[k]%2 for k in active))
    ratios={str(i)+str(j):path(a[i],a[j],exposure)for i,j in ((0,1),(1,2),(0,2))}
    excursion=[k for k in active if changes(a[0],a[1],k)and changes(a[1],a[2],k)]
    frontier=[]
    for t in a:
        frontier.append(dict(sign=hash_sign(t),positive=sum(t[k]>0 for k in active),
            all_radius=radius(t,active),train_radius=radius(t,exposure)))
    # Literal address-only classifier, BEFORE the top-3 router. Exact oracle works per address.
    ceiling=dict(addresses=len(exposure),seen=sum(exposure.values()),mixed=len(support),joint_positive=sum(correct.values()),
            unavoidable_errors=sum(min(correct[k],exposure[k]-correct[k])for k in exposure))
    # Enumerate every one-axis edit inside the same discrete radius with no train-side sign effect.
    silent=[]
    for j in range(12):
        for d in (-12,-8,-6,-4,-2,2,4,6,8,12):
            u=v[2].copy();u[j]+=d
            if max(map(abs,u))>31:continue
            trial=analytic(u)
            if not any(changes(a[2],trial,k)for k in exposure):
                silent.append([sum(changes(a[2],trial,k)for k in active),j,d])
    # Smallest tabular change never observed in TRAIN. This is not an affine amendment.
    unseen=min(k for k in active if k not in exposure and changes(a[0],a[2],k))
    return dict(versions=frontier,paths=ratios,transient=len(excursion),
          transient_occurrences=sum(exposure[k]for k in excursion),topic_targets=total,
          prelimit=ceiling,silent=sorted(silent,reverse=True),untested_example=[unseen,*[x[unseen]for x in a]])
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=1))
