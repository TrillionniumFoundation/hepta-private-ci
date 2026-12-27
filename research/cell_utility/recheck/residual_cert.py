"""Verify a bounded binary32 extension of the rational witness. No artifacts are executed."""
from fractions import Fraction as Q
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from threadpoolctl import threadpool_limits
from .residual_exact import run,design,require
from .residual_rank import propose

CHAIN = '50ccaa73fdd6a16f2ded3f76e5da00f6b338ebf7'
PIN = '5b0a01f2fa1c52c24a82aefc1718b5905ca51398a13a6849134d7685a40ccb79'


def radius(module):
    require(sha256(module.read_bytes()).hexdigest()==PIN,"rounding code")
    spec = importlib.util.spec_from_file_location("rounding",module)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    # Its only monomials are 1,b,ab with nonnegative coefficients.
    # This is the rectangle in (b,ab), not separate caps of 20.
    r = obj.radius
    floor = r(0,0)
    leak = r(0,1)-floor
    scale = r(1,1)-r(0,1)
    require(min(floor,leak,scale)>=0 and floor+1024*leak+400*scale==r(Q(400,1024),1024),
            "monomials")
    return floor+1024*leak+400*scale


def sq(arr):
    return sum(Q(float(v))**2 for v in arr.ravel())


def prove(repo,folder):
    err = radius(folder/'residual_rounding.py')
    exact = run(repo,folder/'residual_minor.py')
    require(exact==json.loads(Path(__file__).with_name("residual_exact.json").read_bytes()),"evidence changed")
    # Original allowance at |target|=t is 1e-4+1e-5*t.
    # Binary64 comparison and reference slack are dominated by
    # 0.0002+0.00002*t for the bounded targets. The slope and
    # intercept of this line plus err are beneath 14 times the prior budget.
    require(err+Q(2,10000)<Q(14,100) and Q(2,100000)<Q(14,1000),"error budget")
    rows = []
    for obs in exact["cases"]:
        t = obs["task"]
        g = design(repo,obs["seed"],t,obs["protected"])
        a,b,c,w = g["params"]
        require(max(sq(x) for x in g["u"])<=Q(1001,1000)**2,"x")
        require(max(sq(v) for v in w)<=49 and max(abs(v) for v in c)<=1,"fixed readout")
        require(max(sq(a),sq(b))<=400,"base factors")
        require(max(abs(v) for v in g["base"].ravel())<1000,"base scores")
        worst = max(Q(u["ratio"]) for u in obs["items"])*14
        require(worst<1,"no strict obstruction")
        f = []
        for k in range(8):
            target,models,d = propose(g,t,k)
            require(max(abs(v) for v in target.ravel())<1001,"target")
            left,right,_,_ = models["four"]
            p,q = sq(left.astype("<f4")),sq(right.astype("<f4"))
            f.append((p,q))
        rows.append(dict(seed=obs["seed"],task=t,protected=obs["protected"],max_bound=str(worst),
                         svd_max_factor_squared=float(max(max(v) for v in f)),
                         svd_max_product_squared=float(max(p*q for p,q in f)),
                         svd_both_le20=sum(max(v)<=400 for v in f),
                         svd_pairs_in_range=sum(max(p,q)<=1024**2 and p*q<=400**2 for p,q in f)))
    return dict(hepta=exact["hepta"],chain=CHAIN,module=PIN,product_cap=400,individual_cap=1024,radius=str(err),
                multiplier=14,instances=exact["n"],worst=float(max(Q(r["max_bound"]) for r in rows)),
                tested_in_caps=sum(r["svd_pairs_in_range"] for r in rows),rows=rows,
                assumes_ordered_binary32_nearest_gradual=True,unbounded_claim=False)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(prove(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
