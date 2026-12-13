"""Exact finite support optimization for the archived paired-t lower-bound statistic."""
from replay import *
from scipy.stats import t
from math import sqrt


def optimal(caps,n,comparisons):
    """Maximise the affected paired lower bound given per-series beneficial capacities."""
    m=len(caps)
    q=float(t.ppf(1-.05/comparisons,m-1))
    # Allocate the K-th useful flip to an available series with smallest count.
    total=square=0
    levels=[0.]
    for j in range(1,int(max(caps))+1):
        for _ in range(sum(x>=j for x in caps)):
            total+=1
            square+=2*j-1
            score=(total-q*sqrt((m*square-total**2)/(m-1)))/(m*n)
            levels.append(score)
    assert total==sum(caps)
    return max(levels),int(np.argmax(levels)),next((i for i,x in enumerate(levels) if x>.001),None)


def stats(l,a):
    assert l.shape==(1332,40) and all(l[:,2]==54)
    records=[]
    for candidate,base,adjust in [(1,0,144),(2,0,24),(3,0,24),(4,0,24),(2,1,24),(3,1,24),(4,1,24)]:
        for g in (0,1,2,3,4,5,6):
            b=a[a[:,1]==g] if g else a
            idx=b[:,0]
            n=54 if g else 324
            changed=b[:,19+candidate]!=b[:,19+base]
            won=changed&(b[:,19+candidate]==b[:,4])
            counts=np.bincount(idx[changed],minlength=222)
            wins=np.bincount(idx[won],minlength=222)
            gain=2*wins-counts
            m=222
            minimum=m*n//1000+1
            flip=(sum(counts)+minimum+1)//2
            observed=gain.mean()/n
            critical=t.ppf(1-.05/adjust,m-1)
            lower=observed-critical*gain.std(ddof=1)/(n*np.sqrt(m))
            score,at,first=optimal(wins,n,adjust)
            ceiling,reached,need=optimal(counts,n,adjust)
            dilute,_,sharp=optimal(np.full(m,8),n,adjust)
            record=dict(variant=MODES[candidate],ref=MODES[base],window=g,n=m*n,
               changes=sum(counts),helpful=sum(wins),harmful=sum(counts-wins),net=sum(gain),
               series_changed=int(np.sum(counts>0)),series_helped=int(np.sum(wins>0)),
               threshold=minimum,required_correct_without_abstention=flip,
               gain=observed,lower=lower,pointwise_oracle=sum(wins)/(m*n),
               oracle_lower_max=score,oracle_selected=at,oracle_needed=first,
               all_flips_favorable_lower_max=ceiling,expanded_needed=need,
               unrestricted_needed=sharp)
            records.append(record)
    return records


def table(name,records):
    with open(name,"w",newline="")as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def verify():
    # Exhaustive all subsets, including harmful changes, for all 5-series allocations.
    from itertools import product
    count=0
    q=t.ppf(1-.05/24,4)
    for caps in product(range(4),repeat=5):
        # Enumerate all nonnegative choices. A negative gain cannot improve the optimum.
        g=np.array(list(product(*(range(int(x)+1) for x in caps))))
        value=((g.mean(1)-q*g.std(1,ddof=1)/np.sqrt(5))/54).max()
        assert abs(optimal(caps,54,24)[0]-value)<1e-13
        count+=len(g)
    return count


if __name__=="__main__":
    l,a,names=load("hour193")
    rows=stats(l,a)
    table("support.csv",rows)
    print("allocations",verify())
    for r in rows:
        if r["variant"] in ("meta","pooled") and r["window"] in (0,4,5,6):
            print(r["variant"],r["ref"],r["window"],r["changes"],r["helpful"],
                  r["threshold"],r["required_correct_without_abstention"],
                  round(100*r["oracle_lower_max"],6),r["oracle_needed"],
                  round(100*r["all_flips_favorable_lower_max"],6),r["expanded_needed"],r["unrestricted_needed"])
