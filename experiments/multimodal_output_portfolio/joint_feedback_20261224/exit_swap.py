"""Switch only the causal stop decision or only the body. Keep every vote coupling paired."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import numpy as np
from av_data import digest, dump
from exit_eval import contrast, forecast, lock
from exit_fit import LABELS, panel
from exit_tree import Exit, FEES
from resource_opt import require

BASE = "leak_fixed"


def evaluate(pair):
    name, fee = pair
    fit = FIT[str(fee)]
    corners, text = {}, {}
    for i, body in enumerate((BASE, name)):
        p = Exit(LAW, HISTORY, COSTS[body], fee)
        for j, policy in enumerate((BASE, name)):
            k = str(i)+str(j)
            corners[k], v = forecast(p, fit[policy]["robust"], INFO[body])
            text[k] = {j: v[j] for j in ("characters", "exact", "saved", "hit", "production", "ce")}
    terms = {}
    for label, x, y in (("decision_L", "01", "00"), ("decision_alt", "11", "10"),
                        ("body_L", "10", "00"), ("body_alt", "11", "01"), ("total", "11", "00")):
        terms[label] = contrast(LAW, corners[x], corners[y])
    for i, j in (("decision_L", "body_alt"), ("decision_alt", "body_L")):
        require(abs(terms[i]["independent"]+terms[j]["independent"]-terms["total"]["independent"])
                < 1.e-11 and terms[i]["lower"]+terms[j]["lower"] <= terms["total"]["lower"]+1.e-10
                and terms[i]["upper"]+terms[j]["upper"] >= terms["total"]["upper"]-1.e-10,
                "same coupling, both decompositions")
    old = RECORD["models"][str(fee)][name]["pairs"]["robust__leak_fixed_robust"]
    require(max(abs(terms["total"][j]-old[j]) for j in ("lower", "upper", "independent")) < 1.e-10,
            "recorded effect")
    return name, fee, dict(corners=text, terms=terms)


def run(root):
    global FIT, LAW, HISTORY, COSTS, INFO, RECORD
    FIT = lock()
    RECORD = json.loads(Path("exit-results.json").read_bytes())
    LAW, HISTORY, COSTS, INFO = panel(root, "outer")
    result = {str(k): {} for k in FEES}
    with ProcessPoolExecutor(max_workers=5, mp_context=mp.get_context("fork")) as pool:
        for name, fee, result_one in pool.map(evaluate, product(LABELS[1:], FEES)):
            result[str(fee)][name] = result_one
            print(name, fee, round(result_one["terms"]["body_alt"]["lower"], 7), flush=True)
    return dict(models=result, reference=BASE, sources={k: digest(k) for k in (
                "exit-freeze.json", "exit-results.json", "exit_swap.py", "exit_eval.py")})


if __name__ == "__main__":
    dump(Path("exit-swap.json"), run(Path(os.environ["AV_CACHE"])))
