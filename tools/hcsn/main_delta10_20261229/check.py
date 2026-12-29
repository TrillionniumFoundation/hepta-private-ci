"""Offline source and result binding. Takes the public source tree and a new control replay."""
from hashlib import sha256,sha1
from pathlib import Path
import json
import sys

import numpy as np

PUB=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta10_20261229"


def need(value,case):
    if not value:
        raise ValueError(case)


def read(path):
    return json.loads(path.read_bytes())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def normalized(a):
    if isinstance(a,dict):
        return {k:normalized(v) for k,v in a.items() if k not in {"elapsed_seconds","reference_seconds"}}
    if isinstance(a,list):
        return list(map(normalized,a))
    return a


def verify(root,replay):
    info=read(PUB/"SOURCES.json")
    need(len(info["commits"])==6 and info["commits"][-1]==info["commit"],"delta")
    paths={}
    for f in info["changes"]:
        n=f["filename"]
        p=root/n
        need(f["status"]=="added" and n not in paths and p.resolve().is_relative_to(root),"path")
        b=p.read_bytes()
        need(sha1(b"blob %d\0"%len(b)+b).hexdigest()==f["sha"],n)
        paths[n]=len(b)
    need(len(paths)==53,"coverage")
    up=root/"research/hcsn_rollover_theta_20261229"
    t=up/"torch_qualification"
    for line in (t/"SHA256SUMS").read_text().splitlines():
        h,n=line.split()
        need(digest(t/n)==h,n)
    prior=read(t/"RESULTS.json")
    need(len(prior["checks"])==49 and all(e["passed"] for e in prior["checks"]),"prior")
    entry=read(PUB/"NATIVE.json")
    local=entry["output"]
    need(entry["runner"]==digest(Path(__file__).with_name("torch.py")) and entry["exit"]==0,"runner")
    need(local["tests"]==4 and local["passed"] and local["commit"]==info["commit"] and
         sum(local[k] for k in ["errors","failures","skips","expected","unexpected"])==0,"native")
    need(all(local["sources"][n]==h for n,h in prior["source_sha256"].items()),"three common inputs")
    need(len(local["sources"])==5,"source scope")
    src=root/"experiments/multimodal_output_portfolio/general_ndu_control_20261229"
    a,b=(src/("results_"+p+"_v2") for p in ("local","rog"))
    q="CONTROL_NUMERICS.npz"
    need(digest(a/q)==digest(b/q)==digest(replay/q),"array archive")
    with np.load(replay/q,allow_pickle=False) as z:
        arrays=len(z.files)
        count=sum(z[k].size for k in z)
    docs=[read(p/"QUALIFICATION.json") for p in (a,b,replay)]
    need(all(d["all_passed"] for d in docs),"qualification")
    need(normalized(docs[0])==normalized(docs[-1]),"report beyond timings")
    scalar=read(up/"long_duration_fix/SCALAR_ORACLE.json")
    need(scalar["model_after_sha256"]==local["sources"]["tools/hcsn/direct_stem_20261227/upstream/model.py"],
         "scalar model")
    return dict(main=info["commit"],changes=len(paths),bytes=sum(paths.values()),
                unique=len({k["sha"] for k in info["changes"]}),
                related=sum(k.startswith("research/hcsn_") for k in paths),
                scalar={k:scalar[k] for k in ["cases","nonfinite_before","nonfinite_after","max_scaled_error"]},
                native_tests=local["tests"],adapted_prior_checks=49,source_files=len(local["sources"]),
                control=dict(arrays=arrays,elements=count,sha=digest(replay/q),reports_equal_excluding_times=True),
                actions_run=False,production=False)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()),indent=2))
