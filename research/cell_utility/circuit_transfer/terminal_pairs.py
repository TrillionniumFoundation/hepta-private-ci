"""Reconcile public endpoints. No private observations or native artifacts required."""
from fractions import Fraction as F
from hashlib import sha1
from itertools import permutations
from math import floor,ceil
from pathlib import Path
import json
import sys

HOME = Path(__file__).resolve().parent
REV = "48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf"
BASE = "research/wsp_continuation_20261226_29b5/root_terminal_32768"
PINS = {
    "RESULT.public.json":"5b08174ef2122780e844bdfa4594acbabd1a1ed2",
    "STATISTICS.public.json":"4802724dfe7b6fe4799627ad5bdbcfc2d7d45984",
    "independent_raw_review/RESULT.public.json":"a57da025c0401ffea27c0b7c725efad8f4806d2d",
    "independent_statistics_review/REVIEW.public.json":"6597f0c14fe92276a119dd91ba8441eef4eb99df",
}
LAWS = ("learned","independent")
MODELS = ("b17","ball_direct","ball_adam","full_mlp_adam")
N = 32768


def check(t):
    if not t:
        raise ValueError("terminal evidence mismatch")


def extract(root):
    tables = []
    for name,h in PINS.items():
        raw = (root/name).read_bytes()
        check(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==h)
        tables.append(json.loads(raw))
    run,stats,replay,second = tables
    check(run["completed"] and not run["production_eligible"] and run["new_training"]==0)
    check(run["counts"]["worlds_complete"]==N==replay["world_records"])
    nroot = run["counts"]["root_submit_worlds"]
    check(nroot==23374 and run["fixed_endpoint_only"] and not run["pass_latching"])
    for k,v in replay["prediction_counts"].items():
        check(v==run["Actor_counts"][k+"_predict_returns"]==(N if k=="e6" else nroot))
    check(set(replay["prediction_counts"])==set(MODELS)|{"e6"})
    check(all(run["evaluation_counts"][k+"_endpoint_returns"]==nroot for k in LAWS))
    check(replay["saved_endpoint_records"]==2*nroot)
    check(stats["complete"] and stats["family_size"]==len(stats["coordinates"])==10)
    check(stats["final_endpoint_only"] and not stats["pass_latching"])
    check(stats["count"]==N and F(stats["family_alpha"])==F(1,1000))
    check(second["passed"] and second["checks"]["final_coordinates_exactly_replayed"])
    check(replay["all_eight_sign_counts_recomputed"] and replay["all_ten_exact_empirical_means_recomputed"])
    return dict(commit=REV,blobs=PINS,root_submits=nroot,cases=N,
                coordinates=stats["coordinates"],quality=stats["quality"],passes=second["conditional_graph_passes"],
                flips=replay["side_changes"],tail=replay["empirical_child_root_tail_means"])


def terminal(row):
    components = list(map(F,row["component_lower"]))
    n = len(components)
    check(n==(6 if row["coordinate"]=="tail" else 7))
    check(len(row["bet_fractions"])==n and F(row["alpha"])==F(1,10000))
    check(F(row["target"])==(F(1,10) if n==6 else F(1,10000)))
    check(row["count"]==N and row["precision"]==80 and row["rounding"]=="Decimal ROUND_FLOOR")
    check(F(row["component_cap"])==n*10000 and F(row["threshold"])==10000)
    check(all(0<=c<=n*10000 for c in components))
    # Allow the final downward rounding to 80 significant decimal digits.
    exact = sum(components)/n
    saved = F(row["mixture_lower"])
    check(0<=exact-saved<=max(exact,1)*F(1,10**75))
    check(row["passed"]==(saved>=10000)==(exact>=10000))
    return saved>=10000


def masses(n,avg,counts):
    total = n*F(avg)
    p,r = counts["positive"],counts["negative"]
    check(sum(counts.values())==n and min(counts.values())>=0)
    limit = min(4*p-total,4*r+total)
    check(abs(total)<=limit<=2*n)
    return total,limit,p,r


def compare(n,a,b):
    # Both graphs can only keep or invert the same parent's binary terminal side.
    # On overlapping flips they have identical gains, so their difference is in [-2,2].
    g = a[0]-b[0]
    h = min(2*n,a[1]+b[1],4*(a[2]+b[3])-g,4*(a[3]+b[2])+g)
    check(abs(g)<=h)
    wins_min = max(0,a[2]-b[2])+max(0,b[3]-a[3])
    loss_min = max(0,b[2]-a[2])+max(0,a[3]-b[3])
    # Secant lower bound on product(1 + X_i/4), rounded down with integer powers.
    p = floor((h+g)/4)
    q = ceil((h-g)/4)
    lower = F(3,2)**p*F(1,2)**q
    # Analytic upper bound on the *best secant lower bound* for x in [0,1).
    # It does not upper bound any test computed with raw paired observations.
    cap = F(0) if g<=0 else g*g*h/(4*(h*h-g*g)) if h>g else h/2
    return dict(delta=str(g/n),max_absolute_sum=str(h),win_floor=wins_min,loss_floor=loss_min,
                positive_power=p,negative_power=q,product_at_least_10000=lower>=10000,
                log_bound_ceiling=str(cap),ceiling_below_nine=cap<9)


def audit(data):
    check(data["blobs"]==PINS and data["commit"]==REV and data["cases"]==N)
    check(len(data["coordinates"])==10 and len(data["quality"])==4)
    coords = {(r["law"],r["coordinate"]):r for r in data["coordinates"]}
    check(len(coords)==10)
    tests = {k:terminal(v) for k,v in coords.items()}
    report = {}
    for law in LAWS:
        t = F(coords[law,"tail"]["empirical_mean"])
        check(t>F(1,10) and tests[law,"tail"])
        table = {"e6":(F(0),F(0),0,0)}
        passed = []
        for k in MODELS:
            quality, = (q for q in data["quality"] if q["proposal"]==k)
            avg = F(coords[law,k]["empirical_mean"])
            check(avg==F(quality["empirical_OOD_mean"][law]))
            counts = quality["sign_counts"][law]
            check(counts["positive"]+counts["negative"]==data["flips"][k]<=data["root_submits"])
            child = F(data["tail"][law][k])
            check(t-avg/2==child>F(1,10))
            table[k] = masses(N,avg,counts)
            ok = all(tests[x,k] and tests[x,"tail"] for x in LAWS)
            check(quality["conditional_model_quality_pass"]==ok)
            if ok:
                passed.append(k)
        check(passed==data["passes"])
        report[law] = {a+"-"+b:compare(N,table[a],table[b]) for a,b in permutations(table,2)}
    return dict(endpoint_only=True,raw_pairs=False,retrained=False,
                worlds=N,actors=N+len(MODELS)*data["root_submits"],endpoints=2*data["root_submits"],
                passes=passed,passed_coordinates=sum(tests.values()),pairs=report)


def render(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"))


if __name__=="__main__":
    if len(sys.argv)>1:
        print(render(extract(Path(sys.argv[1]))))
    else:
        print(render(audit(json.loads((HOME/"terminal_projection.json").read_bytes()))))
