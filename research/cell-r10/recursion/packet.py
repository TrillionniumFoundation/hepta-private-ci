"""Prepare anonymous, exact weighted payoff numerators for the independent enumeration."""
from collections import Counter
from pathlib import Path
import math
import json
import zlib
import base64

from ledger import HOME, ACTIONS, read
import numpy as np


def export(states, choices):
    items = read(HOME/"holdout.csv.gz")
    groups = [(s["panel"], s["cluster"]) for s in items]
    counts = Counter(groups)
    denominators = [len(counts)*counts[k]*int(r["n_audit"]) for r,k in zip(items, groups)]
    lcm = math.lcm(*denominators)
    values = [[int(s["a"+str(j)])*(lcm//d) for j in ACTIONS] for s,d in zip(items, denominators)]
    small = [int(s["n_gate"]) < 100 for s in items]
    packets = []
    for gen, decision in choices.items():
        score = {}
        for branch in ("all", "small", "large"):
            keep = [i for i, flag in enumerate(small) if branch == "all" or flag == (branch == "small")]
            score[branch] = [sum(values[i][row[i]] for i in keep) for row in decision.tolist()]
        assert all(u+v == t for t, u, v in zip(score["all"],score["small"],score["large"]))
        k = gen-1
        for branch, (log, credits, support) in states.items():
            self_g = log["self"]
            paths = []
            for i, parent in enumerate(self_g["worker"][k]):
                intent = self_g["intent"][k, i].tolist()
                kids = []
                menu = self_g["menu"][k, i].tolist()
                for name in ("self", "swap_frozen", "swap_external"):
                    nominated = [menu.index(u) for u in log[name]["authors"][k, i].tolist()]
                    kids.append([nominated, int(log[name]["new_worker"][k, i])])
                paths.append([int(parent), intent, kids])
            cert = [row.tolist() for row in support[k][0]]
            payments = np.rint(credits[2*k:2*k+2]*1e12).astype(int).tolist()
            packets.append([gen, branch, payments, score[branch], paths, cert])
    payload = json.dumps([lcm, packets], separators=(",", ":")).encode("ascii")
    text = base64.b64encode(zlib.compress(payload, 9)).decode("ascii")
    src = (HOME/"enumerate.template").read_text()
    assert src.count("__BLOB__") == 1
    (HOME/"cloud.py").write_text(src.replace("__BLOB__", text))
