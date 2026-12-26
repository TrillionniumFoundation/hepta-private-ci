"""Score precommitted models separately from repeated, ordered time measurements."""

from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_info

from compact import batch, development, identity, moments, score, solve
from optimizers import ORDER, infer, run_arm
from prefix import DOMAINS, HERE, load, require

PIN = "c4e660a2795e30dd615ae66bccf95252c2cb36e924215ede3b6bc627e779d351"


def locked():
    raw = (HERE / "optimizers_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == PIN, "study pin")
    record = json.loads(raw)
    for name, h in record["code"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest() == h, "study source")
    return record


def tested(root, folder, domain, lock):
    with np.load(Path(folder)/(domain+".npz"),allow_pickle=False) as saved:
        models = {k:saved[k] for k in saved.files}
    require({k:sha256(v.tobytes()).hexdigest() for k,v in models.items()} == lock["digest"],
            "uncommitted candidate")
    require(identity(domain,lock["columns"]) == lock["manifest"], "columns")
    test = batch(load(root,domain,("score",)),lock["columns"])
    report = {"prior":score(test,infer(test.x,[models["prior"]]))}
    for name in ORDER:
        candidate = lock["methods"][name]
        def metric(step):
            params = [models[f"{name}_{step}_{j}"] for j in range(3 if name=="full_bp" else 1)]
            return score(test,infer(test.x,params))
        report[name] = {reason:metric(candidate[reason]) if candidate[reason] is not None else None
                        for reason in ("selected","first_joint")}
    return report


def timing(root, domain, lock):
    start = clock()
    cols, data, dev = development(root,domain)
    extraction = clock()-start
    require(cols == lock["columns"],"coordinates")
    before = data.subset(data.teacher < 2)
    prep,samples = [],{m:[] for m in ORDER}
    for rep in range(-1,8):
        start = clock()
        old = moments(before.x,before.y,before.actions)
        initial = solve(old)
        if rep >= 0:
            prep.append(clock()-start)
        offset = rep % len(ORDER)
        for method in ORDER[offset:]+ORDER[:offset]:
            start = clock()
            selected,r,snaps,train_ns = run_arm(method,data,dev,old,initial)
            total = clock()-start
            cfg = lock["methods"][method]
            require(selected==cfg["selected"],"selection mismatch")
            for step, params in snaps.items():
                for j, p in enumerate(params):
                    require(sha256(p.tobytes()).hexdigest() == lock["digest"][f"{method}_{step}_{j}"],
                            "repeat fit")
            if rep >= 0:
                first = cfg["first_joint"]
                samples[method].append({"selected_ns":r[selected]["train_ns"],
                  "first_ns":None if first is None else r[first]["train_ns"],
                  "all_training_ns":train_ns, "including_dev_ns":total,
                  "curve_ns":{j:e["train_ns"] for j,e in r.items()}})
            del snaps
    medians = {m:{field:None if a[0][field] is None else median(t[field] for t in a)
                for field in ("selected_ns","first_ns","all_training_ns","including_dev_ns")}
                for m,a in samples.items()}
    return {"data_and_features_ns":extraction, "prior_ns":prep,
            "medians":medians,"replicates":samples}


def main(root, folder, dest):
    lock = locked()
    dest = Path(dest)
    dest.mkdir(exist_ok=False)
    threads = [{k:p[k] for k in ("internal_api","num_threads","version")} for p in threadpool_info()]
    require(threads and all(p["num_threads"]==1 for p in threads),"single thread required")
    bench = {"python":platform.python_version(),"numpy":np.__version__,
             "architecture":platform.machine(),"threads":threads}
    scores = {}
    for d in DOMAINS:
        scores[d] = tested(root,folder,d,lock[d])
        bench[d] = timing(root,d,lock[d])
        print(d,bench[d]["medians"],flush=True)
    for name,r in (("test",scores),("times",bench)):
        (dest/(name+".json")).write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
