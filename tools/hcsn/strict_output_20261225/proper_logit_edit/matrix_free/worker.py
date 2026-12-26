"""One fresh process per scale condition for independent RSS/time measurement."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
from time import perf_counter

import numpy as np
import scipy
from threadpoolctl import threadpool_info

from mf_logit import MatrixFreeLogit
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"softmax_decoder"))
from logit_edit import ProtectedLogit
from domains import PairedTargets
from decoder import decode, metrics
from target_domain import paired


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def run(data, speaker, shots, protected, level, method, output):
    started = perf_counter()
    rss_after_imports = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    data, output = Path(data), Path(output)
    protocol = json.loads((Path(__file__).parent/"PROTOCOL.json").read_text())
    receipt = json.loads((data/"RECEIPT.json").read_text())
    selected = next(row for row in receipt["records"] if row["speaker"]==speaker and row["shots"]==shots)
    if digest(data/"base.npz") != receipt["base_sha256"] or digest(data/selected["input_file"]) != selected["input_sha256"]:
        raise ValueError("scale cache hash differs")
    at = perf_counter()
    with np.load(data/"base.npz",allow_pickle=False) as arrays:
        base = {key: arrays[key] for key in arrays.files}
    with np.load(data/selected["input_file"],allow_pickle=False) as arrays:
        task = {key: arrays[key] for key in arrays.files}
    with np.load(data/f"speaker{speaker}_shots20.npz",allow_pickle=False) as arrays:
        common_query = arrays["query"]
    features, labels = base[f"features_{speaker}"], base[f"labels_{speaker}"]
    keys = features[task["support"]]
    weights = paired(base["w0"])
    columns = base["columns"] if protected else base["columns"][:,:0]
    load_seconds = perf_counter()-at
    at = perf_counter()
    solver = (ProtectedLogit if method=="dense" else MatrixFreeLogit)(keys,weights,columns,lam=protocol["ridge"])
    constructor_seconds = perf_counter()-at
    at = perf_counter()
    domain = PairedTargets(task["lo_"+level],task["hi_"+level])
    domain_seconds = perf_counter()-at
    at = perf_counter()
    delta, audit = solver.solve(domain, **protocol["solver_budget"],require_convergence=False)
    solve_seconds = perf_counter()-at
    at = perf_counter()
    edited = weights+delta
    other = [k for k in protocol["speakers"] if (k==11)!=(speaker==11)]
    older_features = np.concatenate([base[f"features_{k}"] for k in other])
    older_labels = np.concatenate([base[f"labels_{k}"] for k in other])

    def evaluate(matrix, target, parameters):
        p,lp,decision,numerical=decode(matrix@parameters)
        return dict(**metrics(p,lp,decision,target),**numerical)

    inputs = dict(query=(features[task["query"]], labels[task["query"]]),
                  common_query=(features[common_query], labels[common_query]),
                  older=(older_features,older_labels))
    quality = {name:evaluate(x,y,edited) for name,(x,y) in inputs.items()}
    before = {name:evaluate(x,y,weights) for name,(x,y) in inputs.items()}
    prior_before, prior_after = base["prior"]@weights, base["prior"]@edited
    anchor = dict(logit_drift=float(np.max(abs(prior_after-prior_before))),
                  probability_drift=float(np.max(abs(decode(prior_after)[0]-decode(prior_before)[0]))))
    evaluation_seconds=perf_counter()-at
    peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    result=dict(speaker=speaker,shots=shots,protected=protected,level=level,method=method,
                support_n=len(keys),query_n=len(task["query"]),common_query_n=len(common_query),
                quality=quality,before=before,anchor=anchor,audit=audit,
                cost=dict(load_seconds=load_seconds,constructor_seconds=constructor_seconds,
                          domain_seconds=domain_seconds,solve_seconds=solve_seconds,
                          evaluation_seconds=evaluation_seconds,worker_wall_seconds=perf_counter()-started),
                memory=dict(rss_after_imports_bytes=rss_after_imports,peak_process_rss_bytes=peak_rss,
                            estimated_dense_hessian_bytes=(solver.z.shape[1]*weights.shape[1])**2*8,
                            hessian_materialized=method=="dense",
                            scope="Linux process peak includes imports, inputs, factorization, solve and evaluation"),
                input_sha256=selected["input_sha256"],base_sha256=receipt["base_sha256"],
                data_receipt_sha256=digest(data/"RECEIPT.json"),
                delta_sha256=hashlib.sha256(delta.tobytes()).hexdigest(),
                sources={p.name:digest(p) for p in [Path(__file__),Path(__file__).parent/"mf_logit.py",
                         Path(__file__).parent/"pcg.py",Path(__file__).parent/"PROTOCOL.json",
                         Path(__file__).parent.parent/"logit_edit.py",Path(__file__).parent.parent/"domains.py"]},
                environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                                 cpu_affinity=sorted(os.sched_getaffinity(0)),threadpools=threadpool_info()))
    np.save(output.with_suffix(".delta.npy"),delta)
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",required=True)
    parser.add_argument("--speaker",type=int,required=True)
    parser.add_argument("--shots",type=int,required=True)
    parser.add_argument("--protected",type=int,choices=[0,1],required=True)
    parser.add_argument("--level",required=True)
    parser.add_argument("--method",choices=["dense","matrix_free"],required=True)
    parser.add_argument("--out",required=True)
    args=parser.parse_args()
    if Path(args.out).exists():raise FileExistsError("fresh worker output required")
    result=run(args.data,args.speaker,args.shots,bool(args.protected),args.level,args.method,args.out)
    print(json.dumps({key:result[key] for key in ["speaker","shots","protected","level","method","cost","memory"]}))
