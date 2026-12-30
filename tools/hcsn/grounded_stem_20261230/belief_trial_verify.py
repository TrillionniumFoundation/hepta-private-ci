"""Post-run checks on the same synthetic specification only, independent of all JSON outputs."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import belief_trial as b


def joint(t, first):
    """Alternative algebra, marginalize the latent transition before expanding observations."""
    one = t.prior
    if first=="wait":
        return {"idle":(1-one,one)}
    one = one+t.flip*(1-2*one)
    zero = 1-one
    visible = 1-t.masked
    rest0,rest1 = visible*zero, visible*one*(1-t.rare)
    return {"0":(rest0*t.accuracy,rest1*(1-t.accuracy)),
            "1":(rest0*(1-t.accuracy),rest1*t.accuracy),
            "mask":(zero*t.masked,one*t.masked),
            "rare":(F(0),visible*one*t.rare)}


def terminal_law(t, p):
    out = dict(hold=F(0),wrong=F(0),right=F(0),proposal=F(0))
    signals = joint(t,p[0])
    b.check(b.allowed(p),"action validity")
    for y,a in zip(b.OBS,p[1:]):
        if y not in signals:
            continue
        hidden = signals[y]
        n = sum(hidden)
        if a=="hold":
            out["hold"] += n
        else:
            out["proposal"] += n
            raw_error = hidden[1-int(a)]
            err = raw_error*(1-2*t.scorer_flip)+n*t.scorer_flip
            out["wrong"] += err
            out["right"] += n-err
    b.check(out["hold"]+out["wrong"]+out["right"]==1,"mass")
    out["conditional_miss"] = out["wrong"]/out["proposal"] if out["proposal"] else None
    return out


def check_bayes(m):
    for first in ("read","wait"):
        f = b.filtered(m,first)
        for y,w in joint(m,first).items():
            mass = sum(w)
            b.check(f[y]==(mass,w[1]/mass if mass else None),"Bayes identity")


def inside_sqrt(x):
    lo,hi = b.square_root_box(x)
    return lo>=0 and lo**2<=x<=hi**2 and hi-lo<=F(1,b.GRID)


def replay():
    for i in range(23):
        for j in range(1,18):
            b.check(inside_sqrt(F(i,j)),"sqrt")
    ps = b.policies()
    b.check(len(set(ps))==162 and all(b.allowed(p) for p in ps),"legal policy count")
    stats = {}
    risk = {}
    equal_policies = True
    for source,t in b.TRUE.items():
        old,new = b.approximation(t,-1),b.approximation(t,1)
        for m in (t,old,new):
            check_bayes(m)
            for p in ps:
                result = terminal_law(m,p)
                _,_,paths = b.forward(m,p)
                for key,z in (("hold","abstained"),("wrong","miss"),("right","win")):
                    b.check(result[key]==sum(v for (y,l),v in paths.items() if l==z),
                            "direct marginal score law")
        optimal_old = b.solve(old)["plan"]
        fitted = b.solve(new)["plan"]
        equal_policies &= optimal_old==fitted
        baseline = b.policy("wait","hold" if source=="balanced" else "1")
        plans = {"wait":baseline,"true_opt":b.solve(t)["plan"],
                 **{k:b.solve(new,k)["plan"] for k in ("exact","copies","stale")}}
        stats[source] = {tag:terminal_law(t,p) for tag,p in plans.items()}
        # A stricter gate, added after reviewing the original utility-only result.
        def error_band(m,p):
            estimate = terminal_law(m,p)["wrong"]
            actual = terminal_law(t,p)["wrong"]
            radius = b.budget(t,m)["m_coupled"][2]
            lo,hi = max(F(0),estimate-radius),min(F(1),estimate+radius)
            b.check(lo<=actual<=hi,"visible error probability interval")
            return lo,hi
        o,n = error_band(old,baseline),error_band(new,fitted)
        risk[source] = dict(old=o,new=n,nonincrease_certified=n[1]<=o[0],
                            increase_certified=n[0]>o[1])
    controls = b.trials()
    b.check(controls["gate"]["accepted"] and len(controls["negative_controls"])==12,
            "decision replay")
    b.check(equal_policies, "the two model versions differ in an optimal action")
    # An unknown observation law must not be inferred from one logged policy.
    ctr = b.counterexamples()
    b.check(ctr["accuracy_edit"]["value_effect"]==F(-26,375),"accuracy shift")
    b.check(ctr["rare"]["posterior_tv"]==1,"rare event")
    b.check(ctr["off_support"]["read_kernel_tv"]==F(9,10),"unseen outcome")
    return dict(post_run=True,wrong_per_episode=risk,
                combined_gate_accepted=controls["gate"]["accepted"] and
                    all(x["nonincrease_certified"] for x in risk.values()),policy_law_checks=3*len(b.TRUE)*len(ps),
                root_enclosures=23*17,identical_optimized_policies=equal_policies,
                gate_accepted=controls["gate"]["accepted"],
                negative_controls=len(controls["negative_controls"]),outcomes=stats)


if __name__=="__main__":
    print(json.dumps(replay(),default=str,indent=2,sort_keys=True))
