"""Paired evaluation of the edited actor, with all policies using one backend's payloads."""
import argparse
import io
import json
from math import exp,log,fsum
from pathlib import Path
from statistics import fmean
import zipfile

import numpy as np

from prepare import ARCHIVE, bound, sha
from saved import check, panel, read_tree, decode
from count16 import fixed, masses, informed, solve
from analyze import (EVAL, TRAIN, COST, SCHEDULES, schedule, measure, law, plan, cutoff,
                     paired, pooled, summary, test_policy)


def read(bank, archive, directory):
    manifest = json.loads((directory/"private_manifest.json").read_bytes())
    def get(name):
        return bound((directory/name).read_bytes(), manifest[name])
    stats = json.loads(get("stats.json"))
    check(sha(get("edited.words")) == stats["edited"], "edited checkpoint")
    before = json.loads(get("counterfactual.json"))
    items, targets = panel(bank)
    counts = [0]*4
    changed = [0]*4
    maximum = [0]*4
    max_readout = 0.
    trees, controls = {}, {}
    with zipfile.ZipFile(io.BytesIO(bound(archive.read_bytes(),ARCHIVE))) as z:
        for i in range(16):
            scores = json.loads(get(f"edited_{i:02d}.json"))
            with zipfile.ZipFile(io.BytesIO(get(f"edited_{i:02d}.zip"))) as zz:
                tree = read_tree(zz.read,scores,items[i],targets,i)
                trees[i] = tree
                check(law(tree) == fixed(stats["optimizer"]["two"]["pair"]), "edited leaf law")
                controls[i] = masses(before[str(i)])
                if i not in TRAIN:
                    continue
                root = f"science/candidates/step_1_128/context_{i:02d}/"
                g = json.loads(z.read(root+"GENERATION.json"))
                cur = json.loads(zz.read("GENERATION.json"))
                for p, q in zip(g["policy_nodes"],cur["policy_nodes"],strict=True):
                    def vec(node):
                        return np.frombuffer(bytes.fromhex(node["state"]["readout_f32_le_hex"]),"<f4")
                    max_readout = max(max_readout,float(np.max(abs(vec(p)-vec(q)))))
                for p, q in zip(g["payloads"],cur["payloads"],strict=True):
                    check(p["mode_index"] == q["mode_index"], "mode")
                    m = p["mode_index"]
                    counts[m] += 1
                    if p["sha256"] == q["sha256"]:
                        continue
                    changed[m] += 1
                    x = decode(m,bound(z.read(root+p["original_file"]),p["sha256"]))
                    y = decode(m,bound(zz.read(q["original_file"]),q["sha256"]))
                    if m == 0:
                        v = int(x != y)
                    else:
                        v = int(np.max(abs(x-y)))
                    maximum[m] = max(maximum[m],v)
    stats["backend_delta"] = dict(training_counts=counts, byte_changes=changed,
                                 max_decoded_step=maximum,max_abs_readout=max_readout)
    return stats,trees,controls


def study(trees, controls, cases, binary, selected):
    policies = {k:[] for k in ("original","edited","emit","static","prior","free","bounded","floor")}
    switches, max_err = [], 0.
    all_weights = {}
    for i in cases:
        t = trees[i]
        native, err = test_policy(t,[j for j in TRAIN if j!=i],binary)
        max_err = max(max_err,err)
        full, free, _ = plan(t,i)
        limit, floor, _ = plan(t,i,floor=True)
        aware, local = informed(t,i)
        weights = dict(original=controls[i],edited=law(t),emit={0:1.},static=schedule(selected),
                       prior=native,free=free,bounded=local,floor=floor)
        all_weights[i] = weights
        for name,w in weights.items():
            policies[name].append(measure(t,i,w))
        switches.append(cutoff(t,i))
        check(full+1e-13 >= limit and limit+1e-13 >= aware and
              aware+1e-13 >= max(policies[k][-1]["ce"] for k in ("original","edited"))
              and abs(aware-policies["bounded"][-1]["ce"]) < 1e-13,"ordered optima")
    sensitivity = {}
    for price in (0,.25,.5,1,2):
        by_policy = {k:[] for k in ("original","edited","emit","bounded","floor","free")}
        for i in cases:
            t = trees[i]
            for k in ("original","edited","emit"):
                z = fsum(w*exp(price*COST[j]-float(t[j]["gross"][i]))
                         for j,w in all_weights[i][k].items())
                by_policy[k].append(z)
            by_policy["bounded"].append(exp(-informed(t,i,price)[0]))
            for k in ("floor","free"):
                by_policy[k].append(exp(-plan(t,i,price,floor=k=="floor")[0]))
        sensitivity[str(price)] = {k:-log(fmean(x)) for k,x in by_policy.items()}
    check(all(abs(sensitivity["1"][k]-pooled(policies[k]))<1e-13
              for k in sensitivity["1"]), "unit price")
    return dict(n=len(cases),policies={k:summary(x) for k,x in policies.items()},
                edited_minus_original=paired(policies["original"],policies["edited"]),
                edited_minus_emit=paired(policies["emit"],policies["edited"]),
                prior_minus_static=paired(policies["static"],policies["prior"]),
                bounded_minus_edited=paired(policies["edited"],policies["bounded"]),
                free_minus_emit=paired(policies["emit"],policies["free"]),
                root_cutoff=[min(switches),fmean(switches),max(switches)],
                price_sensitivity=sensitivity,native_max_error=max_err)


def compare(bank, archive, directory, binary):
    stats, trees, controls = read(bank,archive,directory)
    repeated = solve(trees)
    schedule0 = max(SCHEDULES,key=lambda s:pooled([measure(trees[i],i,schedule(s)) for i in TRAIN]))
    return dict(run=stats,best_schedule=schedule0,fit_on_backend_train_for_parity_only=repeated,
                train=study(trees,controls,TRAIN,binary,schedule0),
                evaluation=study(trees,controls,EVAL,binary,schedule0))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("bank","archive","directory","binary","destination"):
        ap.add_argument(k,type=Path)
    a = ap.parse_args()
    report = compare(a.bank,a.archive,a.directory,a.binary.resolve())
    with a.destination.open("x") as f:
        print(json.dumps(report,indent=2,allow_nan=False,sort_keys=True),file=f)
