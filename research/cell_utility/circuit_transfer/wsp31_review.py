"""Independent reconstruction of v6 fixtures and signed recursive value bounds."""
from pathlib import Path
import json
import sys
from fractions import Fraction as F
from hashlib import sha256, sha1
from itertools import product


def check(ok):
    if not ok:
        raise ValueError("inconsistent finite witness")


def bounds(c, a, b):
    return min(c*a, c*b), max(c*a, c*b)


def envelope(edges, intervals):
    # Exact root projection over the box of local residuals of an affine DAG.
    check(len(edges) == len(intervals) > 0 and all(a <= b for a,b in intervals))
    mass = [F(1)] + [F(0)]*(len(edges)-1)
    for i, row in enumerate(edges):
        for j, w in row.items():
            check(i < j < len(edges))
            mass[j] += mass[i]*w
    return tuple(map(sum, zip(*(bounds(w, a, b) for w,(a,b) in zip(mass, intervals)))))


def recursive(edges, intervals):
    # Standard marginal interval recursion loses dependence at a common child.
    boxes = []
    for i in reversed(range(len(edges))):
        lo, hi = intervals[i]
        for j,w in edges[i].items():
            a,b = bounds(w, *boxes[len(edges)-1-j])
            lo += a
            hi += b
        boxes.append((lo,hi))
    return boxes[-1]


def replay(edges, vals):
    v = list(vals)
    for i in reversed(range(len(v))):
        v[i] += sum(w*v[j] for j,w in edges[i].items())
    return v[0]


def signed():
    a = [F(i,2) for i in range(-2,5)]
    cases = strict = rescued = missed = 0
    box = [(0,0), (0,1), (0,1), (0,2)]
    vertices = list(product(*[sorted(set(x)) for x in box]))
    for t, r, s in product(a,repeat=3):
        graph = [{1:t,2:1-t},{3:r},{3:s},{}]
        exact = envelope(graph,box)
        outer = recursive(graph,box)
        all_v = [replay(graph,x) for x in vertices]
        check((min(all_v),max(all_v)) == exact and outer[0] <= exact[0] <= exact[1] <= outer[1])
        strict += outer != exact
        missed += exact[0] < 0
        rescued += outer[0] < 0 <= exact[0]
        cases += 1
    return dict(graphs=cases, vertex_checks=cases*len(vertices), tighter=strict,
                nonnegative_locals_can_lose=missed, additional_certified_nonloss=rescued)


def pmfs(items):
    # Independent risk computation from six synthetic laws by minimizing H over atoms.
    cases = [([(F(-3),F(1,3)), (1,F(2,3))],F(7,3)),
             ([(-1,F(1,20)), (1,F(19,20))],F(1)),
             ([(-1,F(1,21)), (0,F(1,42)), (1,F(13,14))],F(3,2)),
             ([(-2,F(1,20)), (F(-1,2),F(1,14)), (1,F(9,20)+F(3,7))],F(11,6)),
             ([(1,F(1))],F(1)), ([(-3,F(1))],F(7))]
    check(len(items)==12 and {(x["case"], x["bits"]) for x in items}==set(product(range(6),(8,128))))
    for x in items:
        law, cost = cases[x["case"]]
        b = x["enclosure"]
        check(sum(p for r,p in law)==1)
        h = lambda eta: eta+20*sum(p*max(0,-r-eta) for r,p in law)
        cvar = min(h(-r) for r,p in law)
        mean = sum(r*p for r,p in law)
        truth = dict(mean=mean, calls=cost, cvar=cvar, J=mean-cvar/4-cost/100)
        for k,v in truth.items():
            l,r = (F(b[k][t]) for t in ("lo","hi"))
            check(l <= v <= r and r-l <= F(b["rounding_error_bounds"][k+"_width"]))
        gap = (h(F(b["eta"]))-cvar)/4
        check(0<=gap<=F(b["baseline_J_eta_gap_upper"]))
        check(dict(truth,J_eta_gap=gap)=={k:F(v) for k,v in x["exact"].items()})
    return len(items)


def identity(blob):
    return {"bytes": len(blob), "sha256": sha256(blob).hexdigest()}


def read(path):
    return json.loads(path.read_bytes())


def audit(theory, package, host):
    v = read(theory/"RECURSIVE_NDU_QUALIFICATION.json")["finite_euler"]["nonmonotone_counterexample"]
    vals = [F(0),F(1),F(0)]
    z = (vals[1]-vals[2])/2
    direct = sum(vals[1:])/2-2*z
    check(direct == F(v["candidate_root"]) == replay([{1:F(-1,2),2:F(3,2)},{},{}], vals))
    pub = read(host.parent/"evidence/r26_v6_preregistration_publication.json")
    check(pub["commit"]=="bae2d866c53472d1b113917fad95735e4e46caa6")
    protocol = package/"PROTOCOL.json"
    check(identity(protocol.read_bytes()) == pub["protocol"])
    p = read(protocol)
    for f in pub["files"]:
        raw = (package/Path(f["path"]).relative_to("research/wsp_continuation_20261226_e044/safe_action_margin_v6")).read_bytes()
        check(identity(raw)=={k:f[k] for k in ("bytes","sha256")})
        check(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==f["git_blob"])
    meta = read(host/"independent_review/HOST_STATIC_REVIEW.json")
    for group in (p["sources"],meta["host_sources"]):
        for name, expected in group.items():
            path = host/name if name=="run_bounded_rog_pipeline.py" else package/name
            check(identity(path.read_bytes())==expected)
    old = read(package/"ORIGINAL32_TRAIN_FUNCTIONAL_QUALIFICATION.json")
    check(not any(meta["execution"].values()) and not old["new_model_candidates"] and not old["selection_or_test_read"])
    cases = read(package/"POOLED_ENCLOSURE_FUNCTIONAL_QUALIFICATION_v2.json")["cases"]
    return dict(publication_files=len(pub["files"]), science_sources=len(p["sources"]),
                host_sources=len(meta["host_sources"]), old_census={k:old[k] for k in
                ("augmented_states","classes","alias_classes","classes_with_safe_alternatives",
                 "safety_constraint_rows","positive_occupancy_unsafe_rows","new_model_candidates")},
                planned_only=[p[k+"_worlds"] for k in ("train","selection","test")],
                host_executions_in_static_receipt=meta["execution"]["science_runs"],
                artificial_risk_rechecks=pmfs(cases), signed_graph=signed(),
                order_failure_root=str(direct))


if __name__ == "__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
