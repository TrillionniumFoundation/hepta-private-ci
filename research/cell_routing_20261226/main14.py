"""Independent rational checks for f36123c1. No science subprocess or Actor is imported."""
import ast
from fractions import Fraction as F
from hashlib import sha1,sha256
from itertools import product
import json
from pathlib import Path
import sys

from prefix import HERE, require

V6 = Path("research/wsp_continuation_20261226_e044")
HEAD = "f36123c1ea558187fd893dab88b332d9dec0e718"
Q = 1<<32


def verify(root):
    jobs = json.loads((HERE/"main_files14.json").read_bytes())
    require(len(jobs)==63,"delta")
    total = 0
    for path,oid in jobs.items():
        raw = (root/path).read_bytes()
        require(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==oid,"object")
        total += len(raw)
    path = root/V6/"safe_action_margin_v6"
    p = json.loads((path/"PROTOCOL.json").read_bytes())
    ref = json.loads((path/"independent_review/FROZEN_SOURCE_AUDIT.json").read_bytes())
    require(p["sources"]==ref["scientific_sources"] and len(p["sources"])==27,"source list")
    for f,c in {**p["sources"],"PROTOCOL.json":ref["protocol"]}.items():
        raw = (path/f).read_bytes()
        require(c==dict(bytes=len(raw),sha256=sha256(raw).hexdigest()),"pin")
        if f.endswith(".py"):
            ast.parse(raw)
    require(p["network_words_total"]-p["protected_network_words"]==3*(48+1),"edit budget")
    return dict(blobs=len(jobs),bytes=total,scientific=len(p["sources"]),
                protocol=ref["protocol"]["sha256"],model_words=p["network_words_total"],
                editable=147,protected=p["protected_network_words"])


def dot(a,b):
    return sum((x*y for x,y in zip(a,b,strict=True)),F(0))


def hinge(a,b,r,x,mu):
    y = [max(F(0),target-dot(row,x)) for row,target in zip(a,b,strict=True)]
    z = [dot(col,y) for col in zip(*a,strict=True)]
    primal = (dot(x,x)+dot(y,y))/2
    dual = dot(b,y)-dot(y,y)/2-dot(z,z)/(2*(1+mu))-mu*r*r/2
    require(dot(x,x)<=r*r and mu>=0 and primal>=dual, "primal dual")
    return primal,dual


def solvers(path):
    common = [[1],[-1]]
    cases = {
        "opposing_active":(common,[1,F(1,4)],F(2)),
        "ball_active":(common,[1,F(1,4)],F(1,8)),
        "enter_at_zero":(common,[1,0],F(2)),
        "cross_active_boundary":(common,[1,F(-1,4)],F(2)),
        "zero_row_constant":([[0]],[1],F(1)),
        "zero_objective":(common,[-1,-1],F(1)),
        "two_independent":([[1,0],[0,1]],[1,F(1,2)],F(2))}
    source = json.loads((path/"MARGIN_SOLVER_FUNCTIONAL_QUALIFICATION_v2.json").read_bytes())
    require(len(source["cases"])==len(cases),"case count")
    methods = {s:[] for s in ("direct","head_adam","apg")}
    for item in source["cases"]:
        a,b,r = cases.pop(item["name"])
        opt = list(map(F,item["exact_minimizer"]))
        mu = F(3) if item["name"]=="ball_active" else F(0)
        optimum,bound = hinge(a,b,r,opt,mu)
        require(optimum==bound==F(item["exact_objective"]), "optimum")
        require(item["methods"].keys()==methods.keys(),"methods")
        for name,v in item["methods"].items():
            c = v["certificate"]
            x = [F(u) for u in v["delta"]]
            val,lower = hinge(a,b,r,x,F(c["mu"]))
            require(val==F(c["objective"]) and lower==F(c["lower_bound"])
                    and val-lower==F(c["gap_upper_bound"]) and lower<=optimum<=val
                    and val-optimum==F(v["exact_objective_excess"]), "certificate")
            methods[name].append(val-optimum)
    return {k:dict(cases=len(v),maximum_excess=str(max(v)),exact=v.count(0))
            for k,v in methods.items()}


def envelopes(path):
    # Merged law with equal world mass, exact finite minimization over loss breakpoints.
    laws = [
        (F(7,3),{-3:F(1,3),1:F(2,3)}),
        (F(1),{-1:F(1,20),1:F(19,20)}),
        (F(3,2),{-1:F(1,21),0:F(1,42),1:F(13,14)}),
        (F(11,6),{-2:F(1,20),F(-1,2):F(1,14),1:F(9,20)+F(3,7)}),
        (F(1),{1:F(1)}),(F(7),{-3:F(1)})]
    saved = json.loads((path/"POOLED_ENCLOSURE_FUNCTIONAL_QUALIFICATION_v2.json").read_bytes())
    pending = set(product(range(6),(8,128)))
    for row in saved["cases"]:
        pending.remove((row["case"],row["bits"]))
        calls,law = laws[row["case"]]
        require(sum(law.values())==1,"mixture")
        def support(t):
            return t+20*sum(p*max(0,-x-t) for x,p in law.items())
        risk = min(support(-x) for x in law)
        mean = sum(x*p for x,p in law.items())
        j = mean-risk/4-calls/100
        c = row["enclosure"]
        gap = (support(F(c["eta"]))-risk)/4
        require(F(row["exact"]["J_eta_gap"])==gap and 0<=gap<=F(c["baseline_J_eta_gap_upper"]),
                "eta error")
        for k,val in dict(cvar=risk,mean=mean,J=j,calls=calls).items():
            require(F(c[k]["lo"])<=val<=F(c[k]["hi"]) and F(row["exact"][k])==val,"interval")
    require(not pending,"coverage")
    return dict(cases=len(saved["cases"]),intervals=4*len(saved["cases"]))


def policies(table):
    rules = ("linear_discounted","worst_of_two_positive_kernels","clipped_positive_kernel")
    results = []
    for f in rules:
        def root(action,x,y):
            if not action:
                return F(0)
            z = (x+y)/2
            if f==rules[1]:
                z = (3*min(x,y)+max(x,y))/4
            value = F(7,8)*z-F(1,10)
            return max(F(-1,4),min(F(1,4),value)) if f==rules[2] else value
        def valuation(k):
            x,y = F((k>>1)&1),F(3*(k>>2)-1,4)
            return root(k&1,x,y),x,y
        safe = strong = local_only = loses = 0
        for a,b in product(range(8),repeat=2):
            u,x,y = valuation(a)
            v,p,q = valuation(b)
            old_root_ok = root(b&1,x,y)>=u
            ok = p>=x and q>=y
            if old_root_ok and ok:
                require(v>=u,"order")
                safe += 1
                strong += int(v>u)
            # A policy that stopped at root did not expose either child.
            if old_root_ok and ((a&1)==0 or ok):
                local_only += 1
                loses += int(v<u)
        record = dict(profile=f,all_policy_pairs=64,safe_pairs=safe,strict_root_improvements=strong)
        require(record==table[len(results)], "policy")
        results.append(dict(**record,baseline_coverage_accepted=local_only,
                            root_regressions_among_these=loses))
    return results


def arithmetic(saved):
    def mul(g,v):
        return round(F(g*v,Q))
    def clip(x):
        return max(-Q,min(Q,x))
    grid = sorted(set(range(-9,10))|{sign*(Q+k) for sign in (-1,1) for k in (-1,0,1,Q)})
    seen = projected = 0
    for g in (0,1,Q//8,Q//2,Q-1,Q):
        for i,x in enumerate(grid):
            for y in grid[i:]:
                a,b = mul(g,x),mul(g,y)
                require(0<=b-a<=min(y-x,F(g*(y-x),Q)+1),"lattice")
                seen += 1
                for c in (-Q,0,Q):
                    require(0<=clip(c+b)-clip(c+a)<=y-x, "projection")
                    projected += 1
    require(seen==saved["monotone_multiplier_pairs"] and projected==saved["projected_monotone_pairs"],
            "Q32 coverage")
    words = [Q]
    for v in [Q//4,Q//2]:
        words.insert(0,v+mul(round(F(4*Q,5)),words[0]))
    require(words==saved["golden_values_raw"],"Q32 recurrence")
    return dict(multiplied=seen,projected=projected,words=words,
                half_rate_output_gap=mul(Q//2,3)-mul(Q//2,1))


def monotone(evidence):
    samples = list(product((0,1),repeat=4))
    ordered = [(v,w) for v,w in product(samples,repeat=2) if all(x<=y for x,y in zip(v,w))]
    cases = evidence["two_driver_nonstandard_scale_cases"]
    require(len(cases)==9 and len(ordered)==81,"dimension")
    for row in cases:
        u = F(row["ay"])
        b,c = map(F,row["bz"])
        def linear(v):
            # Solve two centered regressions directly in this symmetric four-point law.
            s = F(sum(v),4)
            z1,z2 = F(v[0]-v[1],2),F(v[2]-v[3],4)
            return s+(u*s+b*z1+c*z2)/4
        basis = [linear(tuple(int(i==j) for i in range(4))) for j in range(4)]
        require(basis==list(map(F,row["coefficients"])) and min(basis)>=0,"basis")
        for v,w in ordered:
            require(linear(w)>=linear(v),"monotonicity")
    for name,delta in [("nonmonotone_counterexample",F(1)),("shorter_step_example",F(1,4))]:
        item = evidence[name]
        h = F(item["dt"])
        coefficients = [F(1,2)-h/delta,F(1,2)+h/delta]
        require(coefficients==list(map(F,item["effective_weights"])) and
                coefficients[0]==F(item["candidate_root"]),"two atoms")
    return dict(pairs=len(ordered)*len(cases),two_atom_controls=2)


def main(root):
    info = verify(root)
    path = root/V6/"safe_action_margin_v6"
    saved = json.loads((root/V6/"root_theory/RECURSIVE_NDU_QUALIFICATION.json").read_bytes())
    result = dict(head=HEAD,inputs=info,methods=solvers(path),envelopes=envelopes(path),
                  policies=policies(saved["finite_policy_comparisons"]),
                  arithmetic=arithmetic(saved["q32_reference"]),drivers=monotone(saved["finite_euler"]))
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
