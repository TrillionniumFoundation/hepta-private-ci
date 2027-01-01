"""Small synthetic reference: all deterministic tables and all two-table mixes.

It does not import terminal_box, use its coefficients/greedy/dual, or read any
real-world file. Caller supplies at most ten controllable synthetic cells.
"""
from fractions import Fraction as Q
from itertools import product


def require(ok, text):
    if not ok:
        raise ValueError(text)


def distribution(rows, choices):
    losses={}
    for row,x in zip(rows,choices):
        mu,f,q=row["mass"],row["fee"],row["correct"]
        atoms=((f-1,mu*q),(f+1,mu*(1-q))) if x else ((f,mu),)
        for loss,weight in atoms:
            if weight:losses[loss]=losses.get(loss,Q(0))+weight
    require(sum(losses.values(),Q(0))==1,"reference unit mass")
    return losses


def tail(losses,alpha):
    cumulative=Q(0)
    for eta,mass in sorted(losses.items()):
        cumulative+=mass
        if cumulative>=alpha:
            return eta+sum((p*max(Q(0),loss-eta) for loss,p in losses.items()),Q(0))/(1-alpha)
    raise AssertionError("missing quantile")


def enumerate_reference(rows,alpha,cap,check_budget=None):
    free=[i for i,r in enumerate(rows) if r["can_commit"] and r["mass"]>0]
    require(len(free)<=10,"synthetic exhaustive support cap")
    policies=[]
    for bits in product((0,1),repeat=len(free)):
        choices=[0]*len(rows)
        for i,x in zip(free,bits):choices[i]=x
        losses=distribution(rows,choices)
        reward=-sum((l*p for l,p in losses.items()),Q(0))
        policies.append(dict(choices=choices,losses=losses,mean=reward,cvar=tail(losses,alpha)))
    # Vertex PMFs contain every attainable positive-mass atom. This eta set can
    # be smaller than the primary's conservative formal-support set.
    atoms=sorted({loss for policy in policies for loss in policy["losses"]})
    best=None;pair_eta_checks=0;feasible_pairs=0
    for eta in atoms:
        if check_budget is not None:check_budget()
        limit=(1-alpha)*(cap-eta)
        hs=[sum((p*max(Q(0),l-eta) for l,p in x["losses"].items()),Q(0)) for x in policies]
        for i,first in enumerate(policies):
            for j in range(i,len(policies)):
                pair_eta_checks+=1
                second=policies[j];slope=hs[i]-hs[j]
                low,high=Q(0),Q(1)
                if slope>0:high=min(high,(limit-hs[j])/slope)
                elif slope<0:low=max(low,(limit-hs[j])/slope)
                elif hs[j]>limit:continue
                if low>high:continue
                feasible_pairs+=1
                weight=high if first["mean"]>second["mean"] else low
                reward=weight*first["mean"]+(1-weight)*second["mean"]
                if best is None or reward>best["mean"]:
                    best=dict(mean=reward,eta=eta,first=i,second=j,first_probability=weight)
    if best is not None:
        a,b=policies[best["first"]],policies[best["second"]]
        w=best["first_probability"];losses={}
        for policy,weight in ((a,w),(b,1-w)):
            for l,p in policy["losses"].items():losses[l]=losses.get(l,Q(0))+weight*p
        losses={l:p for l,p in losses.items() if p}
        best["cvar"]=tail(losses,alpha)
        require(best["cvar"]<=cap,"independent mixed policy feasible")
        require(-sum((l*p for l,p in losses.items()),Q(0))==best["mean"],"mixed objective")
    minimum_risk=min(p["cvar"] for p in policies)
    require((minimum_risk<=cap)==(best is not None),"complete family feasibility")
    return dict(status="OPTIMAL" if best is not None else "INFEASIBLE",best=best,
                exact_minimum_family_CVaR=minimum_risk,policies=policies,
                deterministic_policies=len(policies),eta_count=len(atoms),
                pair_eta_checks=pair_eta_checks,feasible_pairs=feasible_pairs)
