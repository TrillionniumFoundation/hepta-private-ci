"""Fixed-horizon and robust policies on the same four recording panels."""
import json
import os
from pathlib import Path
import numpy as np
from av_data import digest
from clock_opt import choices, BASE, OBJECTIVES, at_clock
from dates_data import test_data
from dates_eval import PANELS, measure, compare
from dates_opt import Allocation
from resource_opt import require


def policies(r):
    for t, fixed in enumerate(r["known"]):
        yield "end"+str(t), fixed
    for k in OBJECTIVES:
        yield k, r["robust"][k]
        yield k+"_response", r["robust"][k]["response"]


def observe(root, name, p, record, pred, goal, scale):
    path = root/"clocks"/(name+".npy")
    require(digest(path) == record["table"], "frozen policy")
    x = np.load(path, allow_pickle=False)
    row, y, _ = measure(p, x, pred, goal, scale)
    q = p.quality(x)[0]
    loss = (np.einsum("n,ntm->tm", p.w, 1.-q)*scale).tolist()
    require(abs(np.mean(loss, 0)-row["loss"]).max() < 1.e-11, "loss")
    row["by_date"] = loss
    return row, y


def panel(root, key, lock, constants, frozen, history, old):
    label, data, _, predictions, goal = test_data(root, key, constants, lock)
    scale = np.array(json.loads(Path("av-training.json").read_bytes())["scale"])
    refs = {}
    nets = {}
    for tag in (*BASE, "forward_dist_feedback"):
        name = label+"_"+tag
        p = Allocation(data, label, "forward", "dist", tag.split("_")[-1])
        file = root/"dates"/(name+".npy")
        require(digest(file) == old["policies"][name]["table"], "parent")
        x = np.load(file, allow_pickle=False)
        row, y, _ = measure(p, x, predictions, goal, scale)
        steps = history["panels"][key]["policies"][tag]["stages"]
        require(abs(np.array(row["stages"])-steps).max() < 1.e-11, "reference")
        refs[tag] = steps
        nets[tag] = y
    target = np.max([refs[tag] for tag in BASE], 0)
    comparisons = {}
    tables = {}
    for name, (design, kind, mode) in choices():
        if design != label:
            continue
        info = frozen["models"][name]
        p = Allocation(data, label, "fixed", kind, mode)
        output = {}
        for tag, policy in policies(info):
            row, net = observe(root, name+"_"+tag, p, policy, predictions, goal, scale)
            if tag in OBJECTIVES:
                if mode == "feedback" and kind == "dist":
                    comparisons[tag] = {k: compare(net, v, data["ids"]) for k, v in nets.items()}
                row["induced"] = at_clock(np.array(row["stages"]), np.array(policy["law"]))
            output[tag] = row
        known = np.array([output["end"+str(t)]["stages"][t] for t in range(4)])
        for tag in OBJECTIVES:
            s = np.array(output[tag]["stages"])
            output[tag]["worst_margin"] = min(s-target)
            output[tag]["worst_regret"] = max(known-s)
            output[tag]["margin"] = (s-target).tolist()
            price = np.array(info["robust"][tag]["law"])
            alt = at_clock(np.array(output[tag+"_response"]["stages"]), price)
            output[tag]["induced_difference"] = alt-output[tag]["induced"]
        tables[name] = output
    return dict(reference=refs, best_reference=target.tolist(), calibration=label,
                rows=len(data["ids"]), tables=tables, comparisons=comparisons)


def evaluate(root):
    lock, info, freeze, history, old = [json.loads(Path(name+".json").read_bytes()) for name in
                                       ("dates-data", "novel-panel", "clock-freeze",
                                        "dates-results", "dates-freeze")]
    require(freeze["parent"] == history["freeze"] == digest("dates-freeze.json")
            and history["inputs"] == digest("novel-panel.json") and
            old["inputs"] == digest("dates-data.json"), "inputs")
    for pack in (freeze, old):
        require(all(digest(k) == v for k, v in pack["source"].items()), "code")
    panels = {name: panel(root, name, lock, info, freeze, history, old) for name in PANELS}
    return dict(freeze=digest("clock-freeze.json"), prior=digest("dates-results.json"),
                code=digest(__file__), panels=panels)


if __name__ == "__main__":
    os.umask(0o077)
    result = evaluate(Path(os.environ["AV_CACHE"]))
    Path("clock-results.json").write_text(json.dumps(result, sort_keys=True, separators=(",", ":"),
                                                      allow_nan=False)+"\n")
    for k, a in result["panels"].items():
        p = a["tables"][a["calibration"]+"_dist_feedback"]["protect"]
        print(k, p["worst_margin"], p["worst_regret"])
