"""Post-hoc fixed-menu inversion using exact aggregates from the pinned E6 root study."""
from decimal import Context, Decimal, ROUND_FLOOR, ROUND_CEILING, Underflow
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from massive_panel import require

HOME = Path(__file__).resolve().parent.parent / "wsp_continuation_20261226_29b5" / "root_terminal_32768"
PINS = {
    "STATISTICS.public.json":"b48097b623cdc5a3d7cb9615b15623e15817dd926cd83b153435d7f1e907bda4",
    "ROOT_TERMINAL_SUMMARY.public.json":"b348848bdd7f7aad13dfba0a2a6141bb2b73bacccc458dca7341aec05a5704a4",
    "root_scope_core.py":"27adc371e5b2816b8fd8fba4e080e0a91d677f1d880f60f4ca6af665fcba8165",
    "root_scope_run.py":"7d2c2a53ceda0168aa3b3645e93e4c297d2a0e308ee46cd9a7c2ffef4b61c749",
}
BETS = tuple(F(k,16) for k in (1,2,4,8,12,14,15))
LAWS = ("learned","independent")
PROPOSALS = ("b17","ball_direct","ball_adam","full_mlp_adam")
SCALE = 10**9
LIMIT = 10000


def extremal(n, p, m, mean):
    require(all(type(k) is int and k>=0 for k in (n,p,m)) and n>0 and p+m<=n,"counts")
    require(type(mean) in (int,F),"exact mean")
    s = n*F(mean)/2
    plus = min(F(p), F(m)+s)
    minus = plus-s
    out = []
    used = 0
    for mass,slots,sign in ((plus,p,2),(minus,m,-2)):
        require(0<=mass<=slots and bool(mass)==bool(slots),"infeasible signs")
        whole,rem = divmod(mass,1)
        if whole:
            out.append((F(sign),whole))
            used+=whole
        if rem:
            out.append((sign*rem,1))
            used+=1
    if used<n:
        out.append((F(0),n-used))
    require(used<=n and sum(x*k for x,k in out)==2*s and sum(k for x,k in out)==n,"extreme")
    return out


def integer_power(c, base, count):
    acc = Decimal(1)
    while count:
        if count&1:
            acc = c.multiply(acc,base)
        count >>= 1
        if count:
            base = c.multiply(base,base)
    return acc


def envelope(atoms, u, rounding):
    require(type(u) in (int,F) and -2<u<2, "null")
    c = Context(prec=64,rounding=rounding,Emin=-999999,Emax=999999)
    c.traps[Underflow] = True
    value = Decimal(0)
    for b in BETS:
        term = Decimal(1)
        for x,count in atoms:
            factor = 1-b+b*(x+2)/(u+2)
            require(factor>0, "positive factor")
            base = c.divide(Decimal(factor.numerator),Decimal(factor.denominator))
            term = c.multiply(term,integer_power(c,base,count))
        value = c.add(value,term)
    return c.divide(value,Decimal(len(BETS)))


def invert(atoms):
    lo,hi = -SCALE,SCALE
    require(envelope(atoms,-1,ROUND_FLOOR)>=LIMIT and envelope(atoms,1,ROUND_CEILING)<LIMIT,
            "bracket only for the stated panel")
    while hi-lo>1:
        x = (lo+hi)//2
        u = F(x,SCALE)
        if envelope(atoms,u,ROUND_FLOOR)>=LIMIT:
            lo = x
        else:
            require(envelope(atoms,u,ROUND_CEILING)<LIMIT,"ambiguous interval")
            hi = x
    return lo,hi


def inputs():
    obj = {}
    for name,pin in PINS.items():
        data = (HOME/name).read_bytes()
        require(sha256(data).hexdigest()==pin,"upstream "+name)
        if name.endswith(".json"):
            obj[name] = json.loads(data)
    stats,summary = obj["STATISTICS.public.json"],obj["ROOT_TERMINAL_SUMMARY.public.json"]
    require(stats["count"]==32768 and stats["complete"] is True and stats["final_endpoint_only"]
            and not stats["pass_latching"] and not stats["production_eligible"]
            and stats["family_size"]==len(stats["coordinates"])==10
            and stats["family_alpha"]=="1/1000","scope")
    saved = {(r["law"],r["proposal"]):r for r in summary["rows"]}
    require(len(saved)==len(summary["rows"])==8,"summary")
    quality = {r["proposal"]:r for r in stats["quality"]}
    result = {}
    for row in stats["coordinates"]:
        a,b = row["law"],row["coordinate"]
        require(row["count"]==32768 and row["alpha"]=="1/10000" and row["threshold"]=="10000","budget")
        if b=="tail":
            require(row["passed"] and row["target"]=="1/10","original tail result")
            continue
        ref = saved[a,b]
        mean = F(row["empirical_mean"])
        signs = ref["sign_counts"]
        require(mean==F(ref["OOD_mean_delta_exact"])==F(quality[b]["empirical_OOD_mean"][a])
                and signs==quality[b]["sign_counts"][a] and sum(signs.values())==32768
                and tuple(map(F,row["bet_fractions"]))==BETS and row["target"]=="1/10000"
                and ref["calls_delta_exact"]=="0" and (a,b) not in result,"identity")
        result[a,b] = (mean,signs)
    require(set(result)=={(a,b) for a in LAWS for b in PROPOSALS},"completeness")
    return result


def produce():
    source = inputs()
    rows = {}
    for b in PROPOSALS:
        by_law = {}
        for a in LAWS:
            mean,signs = source[a,b]
            v = extremal(32768, signs["positive"], signs["negative"], mean)
            lo,hi = invert(v)
            by_law[a] = dict(mean=str(mean),signs=signs,pass_units=lo,next_fail_units=hi,
                atoms=[[str(x),n] for x,n in v],pass_lower=str(envelope(v,F(lo,SCALE),ROUND_FLOOR)),
                fail_upper=str(envelope(v,F(hi,SCALE),ROUND_CEILING)))
        d = F(min(r["pass_units"] for r in by_law.values()), SCALE)
        robust = None
        if d>0:
            robust = dict(ood=str(d),iid="0",half_mix=str(d/2),tv_open=str(d/4),
                          contamination_open=str(d/(2+d)),half_mix_fee_in_loss_open=str(2*d/5))
        rows[b] = dict(laws=by_law,positive_certificate=robust)
    return dict(source=PINS,scale=SCALE,rows=rows,additional_worlds=0,production=False,
                conditions="fixed common conditional mean; pre-world mixture; root-only preserved stopping")


if __name__=="__main__":
    print(json.dumps(produce(),indent=2,sort_keys=True))
