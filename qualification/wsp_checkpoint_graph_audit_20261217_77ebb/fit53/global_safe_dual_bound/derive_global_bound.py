"""Reuse a frozen dual direction on constraints necessary for all safe witnesses.

No optimizer, model execution, world generation or parameter edit is performed.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse
import datetime
import gzip
import hashlib
import io
import json
import math
import os
import time

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                       allow_nan=False)+"\n").encode()


def save(path,x,zipped=False):
    raw=canonical(x)
    if zipped:
        raw=gzip.compress(raw,mtime=0)
    with Path(path).open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return {"bytes":len(raw),"sha256":sha(raw)}


def dot_sparse(row,vector):
    return sum((x*vector[i] for i,x in row.items()),F(0))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    raw=args.protocol.read_bytes();p=json.loads(raw)
    assert sha(Path(__file__).read_bytes())==p["source_sha256"]
    args.output.mkdir(exist_ok=False)
    cpu,wall=time.process_time(),time.monotonic()
    save(args.output/"STARTED.json",{"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                    "protocol_sha256":sha(raw)})
    inputs={}
    for name,pin in p["inputs"].items():
        b=Path(pin["path"]).read_bytes()
        assert len(b)==pin["bytes"] and sha(b)==pin["sha256"],name
        inputs[name]=b
    rows=json.loads(gzip.decompress(inputs["constraints"]))
    witness=json.loads(gzip.decompress(inputs["dual_witness"]))
    assert len(rows)==19801
    assert witness["schema"]=="hepta.fixed-q147.exact-dual-diagnostic.v1.private-witness"
    assert witness["protocol_sha256"]==p["original_dual_protocol_sha256"]
    assert witness["unlisted_original_rows_have_multiplier_zero"] is True
    pairs=witness["nonzero_multipliers"]
    assert len(pairs)==38 and len({i for i,_ in pairs})==38
    assert all(type(i) is int and 0<=i<len(rows) and F(v)>0 for i,v in pairs)
    with np.load(io.BytesIO(inputs["qp"])) as a:
        center=tuple(F(float(x)) for x in a["center"])
        candidate=tuple(F(float(x)) for x in a["theta"])
    assert len(center)==len(candidate)==147
    with np.load(io.BytesIO(inputs["representations"])) as a:
        hidden=a["hidden49"].copy();masks=a["masks"].copy()
    with np.load(io.BytesIO(inputs["forward"])) as a:
        scores=a["hybrid_q"].copy()
    groups=json.loads(inputs["groups"])["groups"]
    by_group={g["group"]:g for g in groups}
    metadata=json.loads(inputs["metadata"])
    previous=json.loads(inputs["all_safe_summary"])
    previous_protocol=json.loads(inputs["all_safe_protocol"])
    assert previous["protocol_sha256"]==sha(inputs["all_safe_protocol"])
    assert previous["source_sha256"]==previous_protocol["source_sha256"]
    for name in ("qp","representations","forward","groups","metadata"):
        old=previous_protocol["inputs"][previous_protocol[name]]
        assert old["sha256"]==p["inputs"][name]["sha256"]
        assert old["bytes"]==p["inputs"][name]["bytes"]
    assert previous["candidate_closure_failures"]==0 and previous["groups"]==8202
    assert previous["states"]==13452
    delta=tuple(a-b for a,b in zip(candidate,center))
    primal=sum((x*x for x in delta),F(0))/2
    assert 2*primal==F(previous["candidate_q_distance_squared_upper_bound_exact"])
    g=[F(0)]*147;b=F(0);retained=[];dropped=[]
    all_a=[F(0)]*147;all_b=F(0)
    counts={"singleton_safe":0,"all_fixed_safe":0}
    margin=F(p["original_strict_margin"])
    for index,word in pairs:
        row=rows[index];lam=F(word);group=by_group[row["tag"]]
        members=group["member_indices"];first=members[0]
        h=tuple(F(float(x)) for x in hidden[first]);safe=set(metadata[first]["safe"])
        for j in members:
            assert np.array_equal(hidden[first],hidden[j]) and np.array_equal(masks[first],masks[j])
            assert np.array_equal(scores[first,[0,4,5]],scores[j,[0,4,5]])
            safe &= set(metadata[j]["safe"])
        assert safe==set(group["safe_intersection"])
        legal={a for a in range(6) if bool(masks[first,a])}
        a,u=row["witness"],row["unsafe"]
        assert a in safe and u in legal-safe
        expected={}
        for action,sign in ((a,1),(u,-1)):
            if action in (1,2,3):
                for j,value in enumerate(h):
                    i=(action-1)*49+j;expected[i]=expected.get(i,F(0))+sign*value
        expected={i:v for i,v in expected.items() if v}
        coeff={i:F(x) for i,x in row["coeff"]}
        assert len(coeff)==len(row["coeff"]) and coeff==expected
        fixed={j:F(float(scores[first,j])) for j in (0,4,5)}
        constant=lambda action:fixed[action] if action in fixed else F(0)
        strict=bool(u<a)
        assert row["strict_lower_index"]==strict
        closed_rhs=constant(u)-constant(a)
        assert F(row["rhs"])==closed_rhs+(margin if strict else F(0))
        all_b+=lam*(F(row["rhs"])-dot_sparse(coeff,center))
        for i,x in coeff.items():all_a[i]+=lam*x
        kind=None
        if len(safe)==1:
            kind="singleton_safe"
        elif safe<={0,4,5} and fixed[a]==max(fixed[j] for j in safe):
            kind="all_fixed_safe"
        if kind is None:
            dropped.append({"row":index,"group":row["tag"],"safe":sorted(safe),
                            "reason":"chosen row not established necessary for every safe-witness choice"})
            continue
        slack=dot_sparse(coeff,candidate)-closed_rhs
        assert slack>=0
        b+=lam*(closed_rhs-dot_sparse(coeff,center))
        for i,x in coeff.items():g[i]+=lam*x
        counts[kind]+=1
        retained.append({"row":index,"group":row["tag"],"kind":kind,"lambda":lam,
                         "closed_rhs":closed_rhs,"candidate_slack":slack,"coeff":coeff})
    g2=sum((x*x for x in g),F(0))
    if b>0:
        assert g2>0,"positive Farkas contradiction conflicts with feasible candidate"
        scale=b/g2
    else:
        scale=F(0)
    lower=scale*b-scale*scale*g2/2
    unscaled=b-g2/2
    orig=all_b-sum((x*x for x in all_a),F(0))/2
    residual=sum(((d-scale*x)**2 for d,x in zip(delta,g)),F(0))/2
    complementarity=sum((scale*r["lambda"]*r["candidate_slack"] for r in retained),F(0))
    assert lower>=0 and primal>=lower
    assert primal-lower==residual+complementarity
    private={"schema":"all-safe-necessary-polyhedron-private-dual-v1",
             "retained":[{**{k:v for k,v in r.items() if k not in {"lambda","closed_rhs","candidate_slack","coeff"}},
                          "lambda":str(r["lambda"]),"scaled_lambda":str(scale*r["lambda"]),
                          "closed_rhs":str(r["closed_rhs"]),"candidate_slack":str(r["candidate_slack"]),
                          "coeff":[[i,str(x)] for i,x in sorted(r["coeff"].items())]} for r in retained],
             "dropped":dropped,"scale":str(scale),"direction":[str(x) for x in g]}
    private_pin=save(args.output/"PRIVATE_FILTERED_DUAL.json.gz",private,True)
    summary={"schema":"all-safe-necessary-polyhedron-dual-bound-v1",
             "protocol_sha256":sha(raw),"source_sha256":p["source_sha256"],
             "original_nonzero_multipliers":len(pairs),"retained":len(retained),"dropped":len(dropped),
             "retained_counts":counts,"original_fixed_witness_dual_exact":str(orig),
             "unscaled_filtered_dual_exact":str(unscaled),"ray_scale_exact":str(scale),
             "necessary_polyhedron_dual_exact":str(lower),"candidate_objective_exact":str(primal),
             "candidate_minus_lower_exact":str(primal-lower),"gap_identity_exact":True,
             "half_stationarity_squared_exact":str(residual),"complementarity_exact":str(complementarity),
             "q_distance_lower_display":math.sqrt(float(2*lower)),
             "q_distance_candidate_closure_upper_display":math.sqrt(float(2*primal)),
             "squared_distance_lower_to_upper_ratio":float(lower/primal),
             "private_dual":private_pin,"optimizer_calls":0,"actor_calls":0,"new_worlds":0,
             "fresh_entropy_draws":0,"weights_changed":False,"scope":p["scope"],
             "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall}
    save(args.output/"SUMMARY.json",summary)
    print(json.dumps(summary,sort_keys=True))


if __name__=="__main__":main()
