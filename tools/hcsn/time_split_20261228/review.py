"""Independent replay, standard library and NumPy only. No original model imports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def review(report, scores, streams, times, mode):
    t0 = np.concatenate([np.asarray(t)[7:-1] for t in times])
    t1 = np.concatenate([np.asarray(t)[8:] for t in times])
    y = np.concatenate([np.array(list(s["y"][8:]), int) for s in streams])
    source = np.concatenate([np.repeat(i,len(t)-8) for i,t in enumerate(times)])
    sets = []
    if mode == "global_time":
        threshold = np.partition(t1,295)[295]
        sets.append((t1 < threshold, t0 > threshold))
    else:
        for i in range(6):
            indexes = np.flatnonzero(source==i)
            middle = indexes[len(indexes)//2]
            seq = np.arange(len(t1))
            sets.append(((source==i) & (seq<middle), (source==i) & (seq>middle)))
    comparisons, retained = {}, {}
    for name, entry in report[mode]["methods"].items():
        p = np.concatenate([scores[name][i, 7:len(t)-1, i%4] for i,t in enumerate(times)]).astype(float)
        error = (p-y)**2
        groups = np.digitize(p, [.25,.5,.75])
        decisions = []
        unknown = excessive = 0
        shifts = []
        for history, future in sets:
            require(max(t1[history]) < min(t0[future]), "overlap")
            labels = []
            for j in range(4):
                fit = error[history & (groups==j)]
                live = error[future & (groups==j)]
                rmse = float(fit.mean()**.5) if fit.size else None
                if len(fit) < 5:
                    unknown += len(live)
                    labels.append(False)
                else:
                    labels.append(bool(np.rint(rmse*2**24) <= 2**23))
                    excessive += int(not labels[-1])*len(live)
                if name == "dense":
                    shifts.append([len(fit), len(live), rmse,
                                   float(live.mean()**.5) if len(live) else None])
            did = np.asarray(labels)[groups[future]]
            choice = np.rint((1-p[future])*2**24) <= np.rint(p[future]*2**24)
            decisions.extend(np.where(did, np.where(choice,"1","0"),"-"))
        all_test = np.logical_or.reduce([b for _,b in sets])
        require(entry["decisions"] == "".join(decisions), "different exported choices")
        retained[name] = np.array(decisions) != "-"
        mask = retained[name]
        total_err = float(error[all_test].mean())
        accept_err = float(error[all_test][mask].mean()) if mask.any() else None
        require(abs(total_err-entry["brier"]) < 1e-12 and (not mask.any() or
                abs(accept_err-entry["retained_brier"]) < 1e-12), "Brier mismatch")
        wrong = sum(k != "-" and int(k)!=int(label) for k,label in zip(decisions,y[all_test]))
        require(wrong == entry["accepted_errors"] and entry["deferred"] == unknown+excessive,
                "error or deferral mismatch")
        comparisons[name] = dict(unsupported=unknown, above_threshold=excessive,
                                 by_stream=[int((mask & (source[all_test]==i)).sum()) for i in range(6)])
        if shifts:
            comparisons[name]["bin_shifts"] = shifts
    return comparisons


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("panel", "clock", "measured", "evaluated", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    records = {}
    for size in ("0.1B","0.5B","1B"):
        doc = json.loads((args.evaluated/(size+".json")).read_bytes())
        path = args.measured / size / "predictions.npz"
        require(sha256(path.read_bytes()).hexdigest() == doc["prefix"]["predictions_sha256"],
                "prediction file changed")
        with np.load(path, allow_pickle=False) as z:
            records[size] = {mode:review(doc, z, json.loads(args.panel.read_bytes()),
                                         json.loads(args.clock.read_bytes()), mode)
                             for mode in ("within_stream","global_time")}
    with args.out.open("x") as f:
        json.dump(records, f, allow_nan=False, separators=(",",":"))
        f.write("\n")
    print("Reconstructed 27 method-size pairs on both time splits.")
