"""Finite synthetic belief trial, using exact probabilities and certified enclosures.

No data, model files, network, device APIs or randomness. Python 3.10+.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import isqrt
import json


Z, ONE = F(0), F(1)
BETA, C, KAPPA, L = F(1,4), F(2,3), F(5,4), F(9,8)
R = C*KAPPA
GRID = 10**18
OBS = ("idle", "0", "1", "rare", "mask")
CHOICES = ("hold", "0", "1")
SCHEDULE = ("source", "query", "response", "decision", "score")
SOURCES = ("balanced", "skewed")
MASS = {"balanced":F(4,5), "skewed":F(1,5)}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def legal(y):
    check(y in OBS,"unknown observable state")
    return ("hold",) if y=="mask" else CHOICES


@dataclass(frozen=True)
class Model:
    prior: F
    accuracy: F
    flip: F = Z
    masked: F = Z
    rare: F = Z
    scorer_flip: F = Z
    cost: F = Z
    miss: F = ONE
    hold: F = F(2,5)

    def __post_init__(self):
        for v in vars(self).values():
            check(isinstance(v,F) and 0<=v<=1,"probability/score outside data contract")


TRUE = {
    "balanced":Model(F(1,2),F(9,10),F(1,200),F(1,100),F(1,1000),F(1,500),F(1,1000)),
    "skewed":Model(F(4,5),F(41,50),F(1,1000),F(1,1000),F(1,1000),F(1,1000),F(1,1000)),
}


def approximation(m, sign):
    """Two separate model versions for the same target law, set before evaluation."""
    d = F(sign,10000)
    return replace(m, prior=m.prior+d, flip=m.flip+d, accuracy=m.accuracy+d,
                   masked=m.masked-d, rare=Z, scorer_flip=m.scorer_flip+d,
                   cost=m.cost+d, hold=m.hold+d)


def policy(first, idle="hold", zero="hold", one="hold", rare="hold", mask="hold"):
    return (first,idle,zero,one,rare,mask)


def allowed(p):
    return (len(p)==6 and p[0] in ("wait","read") and
            all(a in legal(y) for y,a in zip(OBS,p[1:])))


def policies():
    return list(product(("wait","read"),*(legal(y) for y in OBS)))


def tv(p,q):
    return sum((abs(p.get(k,Z)-q.get(k,Z)) for k in p.keys()|q.keys()),Z)/2


def square_root_box(z):
    check(z>=0,"negative radicand")
    n = isqrt(z.numerator*GRID**2//z.denominator)
    a = F(n,GRID)
    return a, a if a*a==z else F(n+1,GRID)


def clip(x):
    return max(-ONE,min(Z,x))


def backup(items,cost=Z):
    """B with rho=1/2, lambda=0, beta=1/4. Monotonicity allows endpoint inputs."""
    items = tuple(items)
    check(cost>=0 and sum(p for p,v in items)==1 and
          all(p>=0 and -1<=v[0]<=v[1]<=0 for p,v in items), "bad backup")
    bound = []
    for i in (0,1):
        u = sum(p*v[i] for p,v in items)
        variance = sum(p*(v[i]-u)**2 for p,v in items)
        root = square_root_box(1+variance)[1-i]
        bound.append(clip(C*(u-BETA*(root-1)-cost)))
    return tuple(bound)


def max_box(boxes):
    boxes = tuple(boxes)
    return max(v[0] for v in boxes),max(v[1] for v in boxes)


def choose(q):
    # Lower bound, then dictionary insertion order (hold or wait first).
    return max(q,key=lambda a:q[a][0])


@lru_cache(None)
def first_kernel(m,x,first):
    if first=="wait":
        return {(x,"idle"):ONE}
    check(first=="read","illegal query")
    out = {}
    for u in (0,1):
        trans = ONE-m.flip if u==x else m.flip
        rr = m.rare if u==1 else Z
        out[u,"mask"] = trans*m.masked
        out[u,"rare"] = trans*(1-m.masked)*rr
        for bit in (0,1):
            p = m.accuracy if bit==u else ONE-m.accuracy
            out[u,str(bit)] = trans*(1-m.masked)*(1-rr)*p
    check(sum(out.values())==1,"kernel 0")
    return out


def terminal_kernel(m,u,a):
    if a=="hold":
        return {"abstained":ONE}
    check(a in ("0","1"),"illegal prediction")
    win = 1-m.scorer_flip if a==str(u) else m.scorer_flip
    return {"win":win,"miss":1-win}


@lru_cache(None)
def filtered(m,first):
    weights = defaultdict(lambda:[Z,Z])
    for x,prior in enumerate((1-m.prior,m.prior)):
        for (u,y),p in first_kernel(m,x,first).items():
            weights[y][u] += prior*p
    total = {y:sum(v) for y,v in weights.items()}
    check(sum(total.values())==1,"predictive normalization")
    return {y:(total[y], v[1]/total[y] if total[y] else None)
            for y,v in weights.items()}


def posterior(m,first,y,mode):
    _,b = filtered(m,first).get(y,(Z,None))
    if b is None:
        return None
    if mode=="exact":
        return b
    if mode=="stale":
        return m.prior
    if mode=="copies":
        # Four aliases of the same capture. Deliberately wrong to assume independence.
        prior = m.prior if first=="wait" else m.prior*(1-m.flip)+(1-m.prior)*m.flip
        w = []
        for j,pr in enumerate((1-prior,prior)):
            likelihood = first_kernel(replace(m,flip=Z),j,first).get((j,y),Z)
            w.append(pr*likelihood**4)
        return w[1]/sum(w)
    raise ValueError("posterior mode")


@lru_cache(None)
def final_box(m,b,a):
    check(b is not None,"unobserved posterior")
    if a=="hold":
        return backup([(ONE,(-m.hold,-m.hold))])
    # Closed form independent of the forward trajectory enumeration.
    p = b if a=="1" else ONE-b
    win = p*(1-m.scorer_flip)+(1-p)*m.scorer_flip
    return backup([(win,(Z,Z)),(1-win,(-m.miss,-m.miss))])


@lru_cache(None)
def evaluate(m,p):
    check(allowed(p),"illegal complete policy")
    f = filtered(m,p[0])
    vs = []
    for y,a in zip(OBS,p[1:]):
        q,b = f.get(y,(Z,None))
        if q:
            vs.append((q,final_box(m,b,a)))
    return backup(vs,m.cost if p[0]=="read" else Z)


@lru_cache(None)
def forward(m,p):
    """Enumerate x, hidden successor, observation, action, then score, no Bayes update."""
    check(allowed(p),"illegal complete policy")
    actions = dict(zip(OBS,p[1:]))
    paths = defaultdict(F)
    for x,initial in enumerate((1-m.prior,m.prior)):
        for (u,y),q in first_kernel(m,x,p[0]).items():
            for z,r in terminal_kernel(m,u,actions[y]).items():
                if initial*q*r:
                    paths[y,z] += initial*q*r
    prefix = defaultdict(F)
    for (y,z),mass in paths.items():
        prefix[y] += mass
    check(sum(paths.values())==1,"trajectory law")
    score = {"win":Z,"miss":-m.miss,"abstained":-m.hold}
    continuation = {}
    for y,prob in prefix.items():
        continuation[y] = backup((mass/prob,(score[z],score[z]))
                                 for (o,z),mass in paths.items() if o==y)
    v = backup(((prob,continuation[y]) for y,prob in prefix.items()),
               m.cost if p[0]=="read" else Z)
    check(v==evaluate(m,p),"Bayes vs direct trajectory mismatch")
    return v,dict(prefix),dict(paths)


@lru_cache(None)
def solve(m,mode="exact"):
    """Route selection is frozen to the exact filter. Only the final posterior is perturbed."""
    candidates = {}
    selection = {}
    for first in ("wait","read"):
        choices = []
        for y in OBS:
            b = posterior(m,first,y,"exact")
            q = {a:final_box(m,b,a) for a in legal(y)} if b is not None else {"hold":(Z,Z)}
            choices.append(choose(q))
        pp = (first,*choices)
        candidates[first] = evaluate(m,pp)
        selection[first] = pp
    first = choose(candidates)
    choices = []
    delta = zeta = Z
    for y in OBS:
        b = posterior(m,first,y,"exact")
        approx = posterior(m,first,y,mode)
        if approx is None:
            choices.append("hold")
            continue
        delta = max(delta,abs(b-approx))
        q = {a:final_box(m,approx,a) for a in legal(y)}
        a = choose(q)
        zeta = max(zeta,max_box(q.values())[1]-q[a][0])
        choices.append(a)
    pol = (first,*choices)
    opt = max_box(evaluate(m,p) for p in policies())
    root_upper = opt[1] - evaluate(m,selection[first])[0]
    eps = min(ONE,root_upper+C*(zeta+2*C*L*delta))
    loss = max(Z,opt[1]-evaluate(m,pol)[0])
    check(loss<=eps,"filter/select bound")
    return dict(plan=pol,value=evaluate(m,pol),opt=opt,plan_gap_upper=loss,
                root_gap_upper=root_upper,delta1=delta,zeta1=zeta,
                filter_select_upper=eps)


def budget(t,m):
    delta = abs(t.prior-m.prior)
    eta0 = max(tv(first_kernel(t,x,a),first_kernel(m,x,a))
               for x in (0,1) for a in ("read","wait"))
    eta1 = max(tv(terminal_kernel(t,x,a),terminal_kernel(m,x,a))
               for x in (0,1) for a in CHOICES)
    dc = abs(t.cost-m.cost)
    dg = max(abs(t.miss-m.miss),abs(t.hold-m.hold))
    union = (Z,min(ONE,delta+eta0),min(ONE,delta+eta0+eta1))
    coupled = (Z,1-(1-delta)*(1-eta0),1-(1-delta)*(1-eta0)*(1-eta1))
    def bound(b,refine):
        term = sum(R**k*(min(ONE,b[k]+b[k+1]) if refine else b[k]+b[k+1])
                   for k in range(2))
        return min(ONE,C*L*term+C*dc+C*C*dg)
    raw, tight = bound(union,False), bound(coupled,True)
    check(tight<=raw,"coupling optimization")
    return dict(delta0=delta,eta0=eta0,eta1=eta1,dc0=dc,dG=dg,
                m_union=union,m_coupled=coupled,E=raw,E_tight=tight)


def conditional_tv(tp,tz,mp,mz):
    out = Z
    for y,q in tp.items():
        p = {z:w/q for (o,z),w in tz.items() if o==y}
        qhat = mp.get(y,Z)
        a = ({z:w/qhat for (o,z),w in mz.items() if o==y} if qhat else {"abstained":ONE})
        out += q*tv(p,a)
    return out


def compare(t,m):
    b = budget(t,m)
    D1 = D2 = Dcond = worst = Z
    ps = policies()
    for p in ps:
        vt,pt,zt = forward(t,p)
        vm,pm,zm = forward(m,p)
        d1,d2 = tv(pt,pm),tv(zt,zm)
        avg = conditional_tv(pt,zt,pm,zm)
        check(avg<=d1+d2,"conditional TV")
        check(d1<=b["m_coupled"][1] and d2<=b["m_coupled"][2],"prefix TV")
        D1,D2,Dcond = max(D1,d1),max(D2,d2),max(Dcond,avg)
        gap = max(vt[1]-vm[0],vm[1]-vt[0])
        worst = max(worst,gap)
        check(gap<=b["E_tight"],"fixed-policy model error")
    true_opt = solve(t)["opt"]
    modes = {}
    for mode in ("exact","stale","copies"):
        fitted = solve(m,mode)
        p = fitted["plan"]
        model_value = evaluate(m,p)
        real_value = evaluate(t,p)
        real_upper = max(Z,true_opt[1]-real_value[0])
        regret_upper = min(ONE,2*b["E_tight"]+fitted["filter_select_upper"])
        check(real_upper<=regret_upper,"end-to-end regret bound")
        modes[mode] = {**fitted,"true_value":real_value,"true_gap_upper":real_upper,
                       "true_regret_bound":regret_upper}
        check(model_value==fitted["value"],"policy score")
    return dict(budget=b,policies=len(ps),max_abs_value_error_upper=worst,
                max_D1=D1,max_D2=D2,max_conditional_tv=Dcond,modes=modes)


@dataclass(frozen=True)
class Event:
    same_schedule: bool = True
    same_actions: bool = True
    same_task: bool = True
    observed_or_bounded: bool = True
    costs_bounded: bool = True
    simultaneously_valid: bool = True
    agreed_fallback: bool = True


def admit(event,comparisons):
    """A decision about complete frozen policies only, never a certificate of task permission.

    Input entries are (old value interval, old model budget, new value interval,
    new model budget, old complete policy, new complete policy) in each source.
    """
    for field,v in vars(event).items():
        if v is not True:
            return dict(accepted=False,reason=field)
    if set(comparisons)!=set(MASS):
        return dict(accepted=False,reason="missing_source")
    margins = {}
    for s,(old,eo,new,en,po,pn) in comparisons.items():
        if not (allowed(po) and allowed(pn)):
            return dict(accepted=False,reason="illegal")
        if po[4]!="hold" or pn[4]!="hold":
            return dict(accepted=False,reason="rare_fallback_mismatch")
        if any(not isinstance(e,F) or not 0<=e<=1 for e in (eo,en)):
            return dict(accepted=False,reason="unknown_budget")
        if any(not (len(v)==2 and all(isinstance(t,F) for t in v)
                    and -1<=v[0]<=v[1]<=0) for v in (old,new)):
            return dict(accepted=False,reason="invalid_value_interval")
        margins[s] = new[0]-old[1]-eo-en
    lower = sum(MASS[s]*margins[s] for s in MASS)
    ok = min(margins.values())>=0 and lower>0
    return dict(accepted=ok,reason="proved" if ok else "margin",lower=lower,
                source_lower=margins)


def trials():
    result, pairs = {}, {}
    for s,t in TRUE.items():
        old,new = approximation(t,-1),approximation(t,1)
        op = policy("wait","hold" if s=="balanced" else "1")
        np = solve(new)["plan"]
        eo,en = budget(t,old)["E_tight"],budget(t,new)["E_tight"]
        pairs[s] = (evaluate(old,op),eo,evaluate(new,np),en,op,np)
        result[s] = dict(truth=t.__dict__,old_model=old.__dict__,new_model=new.__dict__,
                         true_read=filtered(t,"read"),new_model_read=filtered(new,"read"),
                         duplicated={y:posterior(new,"read",y,"copies") for y in OBS[1:]},
                         true_opt=solve(t),old=compare(t,old),new=compare(t,new),
                         true_old=evaluate(t,op),true_new=evaluate(t,np),
                         old_plan=op,new_plan=np)
    gate = admit(Event(),pairs)
    actual_lower = sum(MASS[s]*(x["true_new"][0]-x["true_old"][1])
                       for s,x in result.items())
    check(gate["lower"]<=actual_lower,"edit certificate")
    for s,r in result.items():
        check(gate["source_lower"][s]<=r["true_new"][0]-r["true_old"][1],
              "source certificate")
    # The same policies with a less informative yet still valid common upper budget.
    loose = {s:(v[0],F(1,4),v[2],F(1,4),v[4],v[5]) for s,v in pairs.items()}
    wrong = pairs.copy()
    v = pairs["balanced"]
    wrong["balanced"] = (*v[:-1],(*v[-1][:-1],"1"))
    bad_rare = pairs.copy()
    bad_rare["balanced"] = (*v[:-1],(*v[-1][:4],"1","hold"))
    unknown = pairs.copy()
    unknown["balanced"] = (v[0],None,*v[2:])
    blocks = {k:admit(replace(Event(),**{k:False}),pairs)
              for k in vars(Event())}
    blocks.update(rare_mismatch=admit(Event(),bad_rare),loose=admit(Event(),loose),unknown=admit(Event(),unknown),
                  illegal=admit(Event(),wrong),missing=admit(Event(),{}))
    check(not any(x["accepted"] for x in blocks.values()),"fail closed")
    return dict(sources=result,gate=gate,realized_lower=actual_lower,negative_controls=blocks)


def counterexamples():
    # The signed decision parameter chooses 0 when negative and 1 when positive.
    # Same source weights, observations, cost, scorer and hidden laws for each policy.
    prior_models = {"balanced": Model(F(3,4),F(1,2),miss=F(1,10)),
                    "skewed": Model(F(1,100),F(1,2))}
    p0,p1 = policy("wait","0"),policy("wait","1")
    old_acc = sum(MASS[s]*(1-t.prior) for s,t in prior_models.items())
    new_acc = 1-old_acc
    pairs = {s:(evaluate(t,p0),Z,evaluate(t,p1),Z,p0,p1) for s,t in prior_models.items()}
    effect = C**2*sum(MASS[s]*t.miss*(2*t.prior-1) for s,t in prior_models.items())
    # At the two opposite guesses, within-source variances are equal and cancel.
    gate = admit(Event(),pairs)
    check(new_acc>old_acc and effect<0 and not gate["accepted"],"accuracy counterexample")
    check(gate["lower"]<=effect<=gate["lower"]+F(4,GRID),"exact effect")
    # A missing read outcome cannot be inferred from a perfect record for wait.
    good,bad = Model(F(1,2),F(19,20)),Model(F(1,2),F(1,20))
    incumbent, edit = policy("wait"),policy("read","hold","0","1")
    check(forward(good,incumbent)==forward(bad,incumbent),"identical logged event")
    check(forward(good,edit)[1]==forward(bad,edit)[1],"identical signal marginal")
    v0 = evaluate(good,incumbent)
    yes,no = evaluate(good,edit), evaluate(bad,edit)
    check(yes[0]>v0[1] and no[1]<v0[0],"opposite unobserved consequences")
    # Identical rare observation probability, disjoint hidden posteriors.
    e = F(1,1000000)
    a = {("plain",0):1-e,("rare",0):e}
    b = {("plain",0):1-e,("rare",1):e}
    check(tv(a,b)==e,"joint TV")
    rare_p = lambda d:{x:q/e for (y,x),q in d.items() if y=="rare"}
    # Inconsistent hidden authorization: intersect legal sets, never infer it from a score.
    robust_actions = {"hold","0"} & {"hold","1"}
    check(robust_actions=={"hold"},"legal intersection")
    return dict(accuracy_edit=dict(old=old_acc,new=new_acc,value_effect=effect,gate=gate),
                off_support=dict(old=v0,read_good=yes,read_bad=no,
                    logged_tv=tv(forward(good,incumbent)[2],forward(bad,incumbent)[2]),
                    unlabelled_read_tv=tv(forward(good,edit)[1],forward(bad,edit)[1]),
                    read_kernel_tv=budget(good,bad)["eta0"]),
                rare=dict(joint_tv=tv(a,b),posterior_tv=tv(rare_p(a),rare_p(b))),
                common_actions=sorted(robust_actions))


def run():
    return dict(schema=1,steps=2,clock=SCHEDULE,mass=MASS,
                rho=F(1,2),lambda_=Z,beta=BETA,M=ONE,c=C,kappa=KAPPA,r=R,L=L,
                grid=GRID,observations=OBS,trial=trials(),counterexamples=counterexamples())


if __name__=="__main__":
    print(json.dumps(run(),default=str,indent=2,sort_keys=True))
