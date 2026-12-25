"""Load all frozen offers, with two independent zero-mass continuation diagnostics."""
import json
from pathlib import Path
import numpy as np
from av_data import digest
from bank_opt import tasks
from resource_opt import C, require


BASE = "forward_feedback_RLH"
CONTRASTS = ("forward_feedback_RL", "forward_single_RLH", "fixed_feedback_RLH")
ORIGINAL = {"old_single": "forward_single", "old_preset": "forward_dist_preset",
            "old_feedback": "forward_dist_feedback"}


def index(history, mode):
    count = {"single": np.ones(4, int), "preset": np.full(4, 2),
             "feedback": np.array([2, 4, 8, 16])}[mode]
    return np.cumsum([0, *count[:-1]])+history//(2**np.arange(1, 5)//count)


def paths():
    return np.arange(16)[:, None]//np.array([8, 4, 2, 1])


def complete(table, single, counts, kind):
    require(kind in ("stop", "shared") and len(counts) == 16, "continuation")
    original = table.copy()
    h = paths()
    nodes = index(h, "feedback")
    occupied = np.bincount(nodes.ravel(), weights=np.repeat(counts, 4), minlength=30) > 0
    for t in range(4):
        for i in range(2**(t+1)):
            branch = i*(8 >> t)
            here = nodes[branch, t]
            if occupied[here]:
                continue
            if kind == "stop":
                table[here] = 0.
                continue
            previous = table[nodes[branch, :t]].sum((0, 2))
            request = single[t]
            by_head = (1.-previous).clip(0.)/request.sum(1).clip(1.e-15)
            u = request*np.minimum(1., by_head)[:, None]
            cash = max(0., 15.-previous @ C)
            table[here] = u*min(1., cash/max(1.e-15, u.sum(1) @ C))
    require(np.array_equal(original[occupied], table[occupied]), "unchanged on calibration")
    return table


def policies(root, subset, frozen):
    folder = root/"bank"
    counts = json.loads(Path("bank-cal-data.json").read_bytes())["sets"][subset]["per_node"]
    rows = {}
    for name, (label, risk, mode, group) in tasks():
        if label != subset:
            continue
        path = folder/(name+".npy")
        require(frozen["models"][name]["table"] == digest(path), "frozen policy")
        table = np.load(path, allow_pickle=False).reshape(-1, 4, len(group))
        key = name.split("_", 1)[1]
        rows[key] = (mode, group, table)
        if key == BASE:
            single = rows["forward_single_RLH"][2]
            for stop in ("stop", "shared"):
                alt = complete(table.copy(), single, counts, stop)
                rows["empty_"+stop] = (mode, group, alt)
    prior = json.loads(Path("dates-freeze.json").read_bytes())
    for k, old in ORIGINAL.items():
        name = subset+"_"+old
        path = root/"dates"/(name+".npy")
        require(digest(path) == prior["policies"][name]["table"], "old policies")
        rows[k] = k.split("_")[1], "R", np.load(path, allow_pickle=False).reshape(-1, 4, 1)
    for name, (mode, group, table) in rows.items():
        taken = table[index(paths(), mode)].sum((1, 3))
        require(table.min() >= 0. and taken.max() <= 1.+1.e-10 and
                (taken @ C).max() <= 15.+1.e-10, "counterfactual history")
        if subset == "script":
            require(not table[:, 0].any(), "support")
    return rows
