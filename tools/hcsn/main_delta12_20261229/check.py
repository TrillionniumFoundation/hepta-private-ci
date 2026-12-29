"""Check the upstream change list and compare two independent CPU reruns with public control arrays."""
import json,sys
from pathlib import Path
import numpy as np
from hashlib import sha256
from ..main_delta11_20261229.check import check,blob,HEAD as PARENT

HERE=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta12_20261229"
HEAD="26686f182825bc04f05d9030b76ac55ed90c1e3a"
FIN="experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229"
DYN="experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229"


def read(p):
    return json.loads(p.read_bytes())


def compare(p,q):
    count=equal=0
    maxerr=0
    with np.load(p,allow_pickle=False) as orig,np.load(q,allow_pickle=False) as local:
        check(set(orig.files)==set(local.files),"keys")
        for k in sorted(orig.files):
            x,y=orig[k],local[k]
            check(x.shape==y.shape and x.dtype==y.dtype and x.dtype.kind in "iufb",k)
            check(np.isfinite(x).all() and np.isfinite(y).all(),k)
            count+=1
            equal+=x.tobytes()==y.tobytes()
            if x.dtype.kind!="f":
                check(np.array_equal(x,y),"changed action "+k)
            maxerr=max(maxerr,float(np.max(np.abs(x.astype(float)-y),initial=0)))
    return dict(arrays=count,byte_equal=equal,peak=maxerr)


def verify(tree,out):
    src=read(HERE/"SOURCES.json")
    check(src["base"]==PARENT and src["commit"]==HEAD and src["commits"][-1]==HEAD
          and len(set(src["commits"]))==len(src["commits"])==19,"commit range")
    changes=src["changes"]
    check(len(changes)==len({v["filename"] for v in changes})==195,"coverage")
    n=sum(len(blob(tree,v["filename"],v["sha"])) for v in changes)
    def report(folder,path,section):
        v=read(out/path)
        for k,h in v["source_sha256"].items():
            check(h==sha256((tree/folder/k).read_bytes()).hexdigest(),k)
        check(v[section] is True,path)
        return v
    a=report(FIN,"fin_a/QUALIFICATION.json","all_passed")
    b=report(FIN,"basis_a/BASIS_QUALIFICATION.json","all_passed")
    d=report(DYN,"dyn_a/ORACLE_QUALIFICATION.json","passed")
    check(a["torch_flow_executed_in_this_run"] is False,"flow")
    h=read(tree/"research/cell_system_review_20261229/temporal_v2/hia/EXECUTION.json")
    status={v["claim"]:v["status"] for v in h["claims"]}
    check(h["workload"]["native_workload_cases_executed"]==0 and status["lowering_refinement"]=="unsupported","scope")
    dyn={k:len(v) for k,v in d["results"].items()}
    check(all(item["passed"] for cases in d["results"].values() for item in cases),"dynamic")
    stats=[dict(units=r["profile"]["units"],value=r["value"],gain_over_wait=r["gain_over_wait"],
                blind=r.get("best_blind",{}).get("value")) for r in a["control"]["grids"]]
    c1=compare(tree/FIN/"results_local_v1/FINITE_CONTROL.npz",out/"fin_a/FINITE_CONTROL.npz")
    c2=compare(tree/FIN/"results_basis_local_v1/BASIS_CHANGE.npz",out/"basis_a/BASIS_CHANGE.npz")
    return dict(commit=HEAD,objects=len(changes),bytes=n,upstream_claims=status,upstream_evaluation=h["evaluation"]["error"]["code"],
                dynamic_counts=dyn,minimum_grid_gain_over_wait=min(x["gain_over_wait"] for x in d["results"]["grid"]),
                finite=stats,roots=a["independent_roots"],basis_cases=b["cases"],basis_metrics=b["metrics"],
                finite_arrays=c1,basis_arrays=c2,environment=a["environment"],torch_run=False,training_run=False)


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2))
