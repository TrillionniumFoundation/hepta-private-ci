"""Post-score aggregate checks; no runner, sample, label or prediction import."""
from decimal import Decimal as D, getcontext, ROUND_CEILING
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from struct import pack

getcontext().prec = 75
HERE = Path(__file__).resolve().parent
Q = 2**24
FEE = (1, 2, 3, 6)


def require(ok, part):
    if not ok:
        raise ValueError(part)


def sha(raw):
    return sha256(raw).hexdigest()


def canonical(data):
    return sha(json.dumps(data, separators=(",",":"), sort_keys=True, allow_nan=False).encode())


def read(name):
    return json.loads((HERE/name).read_bytes())


def check():
    s = read("summary.json")
    p = s["protocol"]
    require(p["freeze"]==sha((HERE/"FREEZE.md").read_bytes()),"protocol")
    require(p["files"]==read("CODE.json"),"sources")
    require(canonical(s)==read("review.json")["summary_digest"],"summary digest")
    q = [(Q*(1-(-D(f)/16).exp())/(1-(-D(1)).exp())).to_integral_value(rounding=ROUND_CEILING)
         for f in FEE]
    checks = 0
    total = 0
    opened = {}
    max_drive = 0.
    max_clock = 0.
    ad = read("adapt.json")
    hold = read("held.json")
    require(ad["root"]==canonical(p) and hold["root"]==canonical(ad)
            and s["locks"]==[canonical(ad),canonical(hold)],"seal chain")
    require(ad["sealed_bank_digest"]==hold["sealed_bank_digest"],"bank transfer")
    require(s["banks"]["main"]==s["banks"]["compact"],"compact weights")
    require(s["stages"]["combined"]["main_minus"]["compact"]["changed"]==0,"compact trials")
    for arm,columns in s["banks"].items():
        encoded=b"".join(pack("<6q", *row) for row in columns)
        require(len(encoded)==576 and sha(encoded)==ad["sealed_bank_digest"][arm],"receipt bytes")
        opened[arm]=[]
        for i,(n,y,f,u,low,high) in enumerate(columns):
            h=int(q[i//4+1])
            require(n==y+f+u and min(y,f,u)>=0,"outcomes")
            require(low==Q*y-h*n and high==Q*(y+u)-(h-1)*n,"integer bounds")
            allow=(Q*(2*y+1)>2*h*(n+1)) if arm=="smooth" else low>0
            if n and allow:
                opened[arm].append(i)
            checks+=1
        for j in (1,2,3):
            subset=columns[4*j-4:4*j]
            hits,miss,unknown=[sum(row[k] for row in subset) for k in (1,2,3)]
            r=s["stages"]["adapt"]["summary"][arm]
            if arm!="probe":
                require(hits==r["hits"][j] and hits+miss==r["calls"][j],"paid outcomes")
            require(unknown==0 or arm=="cautious","unknown receipts")
        a,b=ad["active"][arm],hold["active"][arm]
        require(a["start_sha"]==sha(bytes(576)) and b["start_sha"]==b["end_sha"]==
                a["end_sha"]==sha(encoded),"state endpoints")
        require(b["probe_spend"]==0 and not b["reached"].get("columns_written"),"held")
    for phase,g in (("adapt",ad),("held",hold)):
        for arm,trace in {**g["active"], **s["posthoc"][phase]}.items():
            w=trace["worker"]
            _,b,c,d=w["calls"]
            views=b+c+10*d
            count=w["physical_views"]
            require(count+w["analytic_views"]==views and
                    count==(0 if arm in ("compact","linear") else views),"views")
            require(w["dot_checks"]==count*4*240*2,"dot checks")
            total+=w["dot_checks"]
            max_drive=max(max_drive,w["peak_drive_abs"])
            max_clock=max(max_clock,w["peak_clock_abs"])
    require(max(max_clock,max_drive)<1e-4,"physical tolerance")
    price={}
    for phase,g in s["stages"].items():
        a,b,c=[g["summary"][k] for k in ("main","AB","ABC")]
        lower=F(16*(c["done"]-a["done"]),c["spent"]-a["spent"])
        upper=F(16*(a["done"]-b["done"]),a["spent"]-b["spent"])
        # Counterfactual coin flip, 3/4 AB plus 1/4 ABC. No sampler or rerun.
        done=F(3*b["done"]+c["done"],4)
        spent=F(3*b["spent"]+c["spent"],4)
        u=-(D("0.75")*(-D(str(b["ce"]))).exp()+D("0.25")*(-D(str(c["ce"]))).exp()).ln()
        price[phase]=dict(beat_ABC_requires_over=str(lower),beat_AB_requires_under=str(upper),
                          feasible_for_both=lower<upper,coin_expected_done=str(done),
                          coin_expected_spent=str(spent),coin_effective_ce=float(u),
                          coin_minus_main_net_ticks=str(16*(done-a["done"])-spent+a["spent"]),
                          coin_dominates=done>a["done"] and spent<a["spent"] and u>D(str(a["ce"])))
    return dict(checked_integer_columns=checks,upper_per_stage=list(map(int,q)),
                opened_after_adapt=opened,physical_dot_checks=total,
                peak_drive_abs=max_drive,peak_clock_abs=max_clock,
                fixed_actions_posthoc=price)


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True,indent=2))

