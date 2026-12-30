"""Offline finite proof only. None of these tables feed the live interface."""
from pathlib import Path
import json,sys
from collections import Counter
from itertools import permutations
from fractions import Fraction as F
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_period_gate import g,need,local_floor,rank_floor

P=list(permutations(range(7)))
ID=P[0]
INDEX={p:i for i,p in enumerate(P)}
L=[j for j,p in enumerate(P) if sum(a!=b for a,b in enumerate(p))<=2]
R=[j for j in range(len(P)) if j not in L]


def exact(x):
    return [x.numerator,x.denominator]


def table(arm):
    out=[]
    for p in P:
        h=g.simulate(ID,arm,p,0)
        need(h<=40,'range')
        row=[h]+[g.simulate(ID,arm,p,t) for t in range(1,h+1)]
        if not arm:need(min(row)==rank_floor(p),'restart floor not tight')
        need(max(row)<=40,'cost')
        out.append(row+[h]*(41-len(row)))
    return out


def local_indices(p):return [INDEX[tuple(p[j] for j in P[b])] for b in L]


def law(restart,transfer,neighbors,n):
    # Worst-parent expectation. Relative permutation is uniform on its class.
    # The move on actual fresh targets permutes a whole subset, independent of current clock.
    cost=[sum(r[:n]) for r in restart]
    sums=[sum(cost[j] for j in loc) for loc in neighbors]
    local_min=min(sums)
    worst=P[sums.index(local_min)]
    local_max=max(sums)
    allsum=sum(cost)
    z=F(11,10) if n==1 else F(21,20)
    result=dict(z=exact(z),min_local_parent=worst)
    flat=sorted(x for row in restart for x in row[:n])
    for name,sub,sign in [('local',L,1),('far',R,-1)]:
        tf=sorted((c for j in sub for c in transfer[j][:n]),reverse=True)
        fsum=(local_min,local_max) if sign==1 else (allsum-local_max,allsum-local_min)
        denom=n*len(sub)
        mean=F(sum(tf),denom)
        floor=F(fsum[0],denom)-mean if sign==1 else mean-F(fsum[1],denom)
        # Reorder opposite tails. Holds for every coupling with these marginal laws.
        lowfresh=flat[:denom] if sign==1 else flat[-denom:]
        hist=Counter(sign*(x-y) for x,y in zip(lowfresh,tf))
        mgf=sum(F(k,denom)*z**(-a) for a,k in hist.items())
        need(floor>0 and mgf<1,'positive conditional drift')
        clean_lo=(min(flat)-max(tf)) if sign==1 else (min(tf)-max(flat))
        clean_hi=(max(flat)-min(tf)) if sign==1 else (max(tf)-min(flat))
        result[name]=dict(selected_child_class_size=len(sub),fresh_mean_bounds=[exact(F(u,denom)) for u in fsum],
            transfer_mean=exact(mean),guaranteed_mean_gain=exact(floor),mgf_max=exact(mgf),
            gain_range=[clean_lo,clean_hi],robust_fraction_below=exact(floor/(floor+max(0,-clean_lo))))
    return result


def pair(parent,idx,a,b):
    step=P[idx]
    child=tuple(parent[j] for j in step)
    return dict(parent=parent,child=child,normalized=step,flips=[a,b],
            restart=g.simulate(parent,0,child,a),transfer=g.simulate(parent,1,child,b))


def witnesses(restart,transfer):
    # A far transition can favour transfer even when the predicted class is right.
    far=min(R,key=lambda i:transfer[i][0])
    w=max(range(len(P)),key=lambda i:restart[i][0])
    step=P[far]
    parent=tuple(P[w][step.index(i)] for i in ID)
    deceptive=pair(parent,far,0,0)
    need(deceptive['transfer']<deceptive['restart'],'far counterexample')
    # Changing only the unselected clock can change which choice was cheaper.
    alias=None
    for i in L:
        for v,x in enumerate(transfer[i][:29]):
            lo,hi=min(restart[i][:29]),max(restart[i][:29])
            if lo<x<hi:
                alias=[pair(ID,i,restart[i].index(t),v) for t in [lo,hi]]
                break
        if alias:break
    need(alias is not None,'noise alias')
    far_harm=pair(ID,INDEX[(6,5,4,3,2,1,0)],0,0)
    # Two lies can be indistinguishable from identity with honest feedback.
    child=(0,1,2,3,4,6,5)
    trial=g.launch(ID,1)
    while (q:=trial.next_query()) is not None:
        i,j=q
        trial.observe((child[i]==j)^(trial.calls+1 in (6,7)))
    need(trial.mapping()==ID and trial.mapping()!=child,'two-error failure')
    return dict(far_can_favour_transfer=deceptive,hidden_clock_alias=alias,
         far_sample=far_harm,two_errors=dict(parent=ID,child=child,observed=trial.history,decoded=trial.mapping()))


def main():
    a,b=table(0),table(1)
    neighbors=[local_indices(p) for p in P]
    need(len(L)==22 and len(R)==5018,'sizes')
    hist=Counter()
    for p,subset in zip(P,neighbors):
        bound=local_floor(p)
        need(bound==min(min(a[i]) for i in subset),'local lower')
        hist[bound]+=1
    need(max(b[i][0] for i in L)==9 and max(max(b[i]) for i in L)==13,'transfer limits')
    need(min(r[0] for r in a)==12,'honest bound')
    return dict(permutations=len(P),all_clock_replays=sum(1+r[0] for t in (a,b) for r in t),
      count_by_parent_floor=hist,eligible_private_parents=sum(x for k,x in hist.items() if k>13),
      extrema=dict(honest_restart_min=min(r[0] for r in a),honest_transfer_local_max=max(b[i][0] for i in L),
          any_flip_restart_min=min(map(min,a)),any_flip_transfer_local_max=max(max(b[i]) for i in L),
          full_single_flip_bounds=[[min(map(min,t)),max(map(max,t))] for t in (a,b)]),
      tables_sha256=sha256(bytes(x for table in (a,b) for row in table for x in row)).hexdigest(),
      truth=law(a,b,neighbors,1),bandit=law(a,b,neighbors,29),witnesses=witnesses(a,b))


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
