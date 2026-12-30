"""Action-paired risk surfaces and finite-roster bounds on previously seen panels."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from math import ceil,log
from pathlib import Path
import json
import sys
import tempfile
sys.dont_write_bytecode=True
import numpy as np
from panel import (ALLOWED, ARMS, GATES, PANELS, HERE, ROOT, TASKS, WORK, check, digest,
                   load_all)
from equivalent import dyadic_check,same_response

GRID=list(product(range(9),repeat=2))
COSTS=(1,5,10,100)
TOLS=(0,1,5,10)
BASE=(0,0)
BOTH=(8,8)


def rates(p,pred):
    answer=pred>=0
    return dict(supported_correct=int(np.sum((pred==p.y)&p.support)),
                supported_wrong=int(np.sum((pred!=p.y)&p.support&answer)),
                supported_refused=int(np.sum(p.support&~answer)),
                accepted_rest=int(np.sum(~p.support&~p.oos&answer)),
                accepted_oos=int(np.sum(p.oos&answer)),
                per_prediction={TASKS[k]:[int(np.sum((pred==k)&(p.y==k))),int(np.sum(pred==k))]
                                for k in ALLOWED})


def counts(p,arm,gate):
    a=p.actions[arm,gate]
    old=a[0]
    table={}
    for pair in GRID:
        u,v=pair
        new=np.where(p.axis==1,a[u],a[v])
        change=old!=new
        gain=int(np.sum(change&(p.y==new)))
        error=int(np.sum(change&(p.y!=new)))
        regression=int(np.sum(change&(old==p.y)))
        check(regression<=error and np.all(~change|((new>=0)&(old==-1))))
        table[pair]=(gain,error,regression)
        if u and v:
            check(table[pair]==tuple(x+y for x,y in zip(table[u,0],table[0,v])))
    return table


def leaders(table,cost=None,level=None):
    # The unchanged parent is always feasible; conditional risk at zero
    # activations is undefined. Include this option as an explicit fallback.
    def rank(p):
        g,b,_=table[p]
        return (-(g-cost*b if cost is not None else g),b,sum(t*t for t in p),p)
    keep=[p for p,(g,b,_) in table.items() if level is None or 100*b <= level*(g+b)]
    return min(keep,key=rank)


def summary(p,all_tables):
    result=dict(n=p.n,supported=int(p.support.sum()),oos=int(p.oos.sum()),
                rest=int(np.sum(~p.support&~p.oos)),
                native_crosscheck=p.native,published_digests=p.matched)
    for arm in ARMS:
        k=ARMS.index(arm)
        active=(p.axis!=0)&(p.s[k,:,WORK]!=0)
        result[arm]=dict(nonzero_edit_axis=[int(np.sum(active&(p.axis==j))) for j in (1,2)])
        for gate in GATES:
            x=p.actions[arm,gate]
            t=counts(p,arm,gate)
            all_tables[arm,gate,p.name]=t
            result[arm][gate]=dict(parent=rates(p,x[0]),full=rates(p,x[-1]),
                                 reserve_levels=[t[i,0] for i in range(9)],
                                 screen_levels=[t[0,i] for i in range(9)],both=t[BOTH])
    for gate in GATES:
        a,b=(p.actions[k,gate] for k in ARMS)
        result["theta_comparison_"+gate]=dict(
            different_parents=int(np.sum(a[0]!=b[0])),different_children=int(np.sum(a[-1]!=b[-1])),
            both_change=int(np.sum((a[0]!=a[-1])&(b[0]!=b[-1]))),
            only_theta_changes=int(np.sum((a[0]!=a[-1])&(b[0]==b[-1]))),
            only_no_theta_changes=int(np.sum((a[0]==a[-1])&(b[0]!=b[-1]))))
    return result


def transfer(all_tables):
    out={}
    for arm in ARMS:
        out[arm]={}
        for gate in GATES:
            entries={}
            for source in PANELS[:2]:
                table=all_tables[arm,gate,source]
                def replay(pair):
                    return dict(eighths=pair,counts_in_panel_order=[all_tables[arm,gate,n][pair] for n in PANELS])
                entries[source]=dict(costs={c:replay(leaders(table,c)) for c in COSTS},
                                     empirical_percent={t:replay(leaders(table,level=t)) for t in TOLS})
            out[arm][gate]=entries
    return out


def robustness(panels,tables):
    out={}
    ref,target=panels[1:]
    for gate in GATES:
        source=tables[ARMS[0],gate,ref.name]
        dest=tables[ARMS[0],gate,target.name]
        ans={}
        for key,pair in (("full",BOTH),("least_norm_max_zero_empirical_error",leaders(source,level=0))):
            cands={}
            for cost in COSTS:
                def utility(t,n):
                    g,b,_=t[pair]
                    return F(g-cost*b,n)
                a=utility(source,ref.n)
                b=utility(dest,target.n)
                r=max(F(0),a/(1+cost))
                cross=a/(a-b) if a>0 and b<=0 else None
                cands[cost]=dict(net_source=str(a),net_target=str(b),
                                  sufficient_tv_radius_for_nonnegative=str(r) if a>=0 else None,
                                  clinc_share_at_zero=str(cross) if cross is not None else None)
            ans[key]=dict(eighths=pair,by_cost=cands)
        out[gate]=ans
    return out


def collisions(panels):
    target=panels[2]
    original=defaultdict(Counter)
    new=defaultdict(Counter)
    shapes={}
    updates=set()
    for p in panels:
        for i,key in enumerate(p.keys):
            raw=p.actions[ARMS[0],GATES[0]]
            gate=p.actions[ARMS[0],GATES[1]]
            signature=(p.s[0,i].tobytes(),p.s[1,i].tobytes(),
                       tuple(v[:,i].tobytes() for v in p.actions.values()))
            check(shapes.setdefault(key,signature)==signature)
            (new if p is target else original)[key][int(p.y[i])]+=1
            if raw[0,i]!=raw[-1,i] or gate[0,i]!=gate[-1,i]:
                updates.add(key)
    shared=set(original)&set(new)
    # Marginal and joint empirical total variation for the two main rosters.
    da=defaultdict(Counter)
    ref=panels[1]
    for i,key in enumerate(ref.keys):
        da[key][int(ref.y[i])]+=1
    overlap_z=overlap_zy=F(0)
    for key in set(da)&set(new):
        left,right=da[key],new[key]
        overlap_z+=min(F(sum(left.values()),ref.n),F(sum(right.values()),target.n))
        overlap_zy+=sum(min(F(left[y],ref.n),F(right[y],target.n)) for y in set(left)&set(right))
    check(0<=overlap_zy<=overlap_z<=1)
    def unavoidable(counter):
        return sum(counter.values())-max(counter.values())
    return dict(exact_feature_groups=len(shapes),common_groups=len(shared),
                big_vs_clinc_empirical_tv_observation=str(1-overlap_z),
                big_vs_clinc_empirical_tv_joint=str(1-overlap_zy),
                snips_rows=sum(sum(original[k].values()) for k in shared),
                clinc_rows=sum(sum(new[k].values()) for k in shared),
                groups_with_any_label_conflict=sum(len(original[k]+new[k])>1 for k in shared),
                groups_touched_by_edit=len(updates&shared),
                all_deterministic_min_errors_shared=sum(unavoidable(original[k]+new[k]) for k in shared),
                shared_errors_if_source_visible=sum(unavoidable(original[k])+unavoidable(new[k]) for k in shared),
                all_deterministic_min_errors_all=sum(unavoidable(original[k]+new[k]) for k in shapes))


def finite():
    # This section is a sample-size plan, never fitted to the recorded labels.
    out={}
    for K in (1,2*2*(len(GRID)-1)):
        alpha=F(1,20*K)
        counts={}
        for pct in TOLS[1:]:
            q=1-F(pct,100)
            n=ceil(log(float(alpha))/log(float(q)))
            check(q**n <= alpha < q**(n-1))
            counts[pct]=n
        out[K]=dict(one_sided_budget=str(alpha),zero_error_n_for_percent=counts,
                    illustrative_upper_if_zero_in_n={n:1-float(alpha)**(1/n) for n in (2,4,30,100)})
    return out


def audit_requirements(tables):
    # No independent draws needed. Among M changed rows, b wrong labels
    # already observed out of m, exact possible totals are b..b+(M-m).
    result={}
    for name in PANELS:
        result[name]={}
        for gate in GATES:
            t=tables[ARMS[0],gate,name]
            rows={}
            for level in range(1,9):
                g,b,_=t[level,0]
                M=g+b
                check(t[level,8]==t[level,0])
                if M:
                    rows[level]=dict(changes=M,minimum_reviews_with_zero_observed_errors={
                        p:M-p*M//100 for p in TOLS},
                        possible_after_all_labels={p:100*b<=p*M for p in TOLS})
            result[name][gate]=rows
    return result


def run(paths):
    names=["field_risk/"+k for k in ("PLAN_ZH.md","panel.py","equivalent.py","study.py")]
    names+=["intent/"+k for k in ("route.py","weights.py","evaluate.py","WEIGHTS.json","SOURCES.json")]
    names+=["intent_field/"+k for k in ("field.py","evaluate.py","WEIGHTS.json","RESULTS.json","DEVELOPMENT.json","SOURCES.json")]
    names+=["cross_intent/"+k for k in ("scope.py","SOURCES.json","RESULTS.json")]
    pins={k:digest((ROOT/k).read_bytes()) for k in names+["stem.py","hia_theta.py"]}
    check(pins["field_risk/PLAN_ZH.md"]=="82350ad2c72500d51e5e16493c362b4fd213cafd4e34a6036a4b8ae4d65c738e")
    panels=load_all(*paths)
    tables={}
    results={p.name:summary(p,tables) for p in panels}
    return dict(pins=pins,order=PANELS,tuple_fields=["correct_new","wrong_new","old_correct_lost"],
                panels=results,feature_collisions=collisions(panels),
                prediction_equivalence=same_response(panels),dyadic_pair=dyadic_check(panels),
                choices=transfer(tables),empirical_mixture=robustness(panels,tables),
                finite_roster=audit_requirements(tables),
                hypothetical_future_iid_sample_sizes=finite(),executed=False,authority="DENY_ALL")


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        tempfile.tempdir=tmp
        report=run(list(map(Path,sys.argv[1:])))
    print(json.dumps(report,indent=1,sort_keys=True,allow_nan=False))
