"""Independent rational action audit via conditional variance and price breakpoints."""
from fractions import Fraction as F
import json

from room_data import HERE, PRICES, Q, check, digest


def gain(parent,children):
    n,s = parent
    check([sum(row[i] for row in children) for i in (0,1)]==parent,"partition")
    return sum(F(k,n)*(F(j,k)-F(s,n))**2 for k,j in children)


def cutoff(target,mix):
    # D(c)=target-E[max(c,G1)]. At c=0 a tie already means abstention.
    future = sum(w*g for w,g in mix)
    if target<=future:
        return F(0)
    active = F(0)
    for w,g in sorted(mix,key=lambda item:item[1]):
        if active and active*g+future>=target:
            return (target-future)/active
        active += w
        future -= w*g
    check(active==1 and future==0,"mass")
    return target


def audit(policy):
    t = json.loads(policy)
    r,m = t["rules"],t["mass"]
    info = {}
    checks = 0
    for k,(n,s) in m.items():
        check(t["probs"][k]==int(Q*F(s,n)+F(1,2)),"rounding")
    for x in range(8):
        parent = m[f"a{x}"]
        g0 = gain(parent,[m[f"b{x}{z}"] for z in range(2)])
        mix = []
        saved = F(0)
        for b in range(8):
            k = f"c{x}{b}"
            w = F(m[k][0],parent[0])
            g1 = gain(m[k],[m[f"d{x}{b}{z}"] for z in range(2)])
            saved += w*gain(m[k],[m[f"e{x}{z}{b}"] for z in range(2)])
            mix.append((w,g1))
            for p in PRICES:
                check(r[str(p)][f"s{x}{b}"]==int(g1>F(p,Q)),"second")
                checks += 1
        cut = cutoff(g0+saved,mix)
        def gap(price):
            return g0+saved-sum(w*max(price,g) for w,g in mix)
        check((cut>0 and gap(cut)==0) or (cut==0 and gap(cut)<=0),"breakpoint")
        at = {}
        for p in PRICES:
            c = F(p,Q)
            check(r[str(p)][f"m{x}"]==int(g0>c),"myopic")
            check(r[str(p)][f"f{x}"]==int(gap(c)>0)==int(c<cut),"planning")
            checks += 2
            at[str(p)] = dict(wait=float(g0+saved-c-gap(c)),gap=float(gap(c)),
                              flips=(g0>c)!=(gap(c)>0))
        info[x] = dict(mass=parent[0],instant=float(g0),retained=float(saved),cut=float(cut),
                       exact_cut=str(cut),prices=at)
    return dict(policy=digest(policy),states=info,matched=checks,probs=len(m))


if __name__=="__main__":
    print(json.dumps(audit((HERE/"room_policy.json").read_bytes()),indent=2,sort_keys=True))
