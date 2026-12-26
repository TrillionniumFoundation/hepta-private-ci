"""Read two immutable, already exposed summaries. Never fetch new objects implicitly."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess

REV = "5bb826a44b29a15edfb3edafcae25be5f0c24461"
BASE = "research/wsp_continuation_20261225_3b67/"
LAW = "law_mixture_robustness/RESULT.json"
LANG = "pythia_same_support/SUMMARY.json"
DIGESTS = {
    LAW: "9e071c418233b52387a624da30af0fe05a3af63b5faa98ea6716cb11a0c501d1",
    LANG: "a20ba7254d9b8795515bf2d05e53b683d04da55221b9b472853a43cfa2d927c0",
}


def read(repo, path):
    raw = subprocess.check_output(
        ["git", "--no-lazy-fetch", "-C", str(repo), "cat-file", "blob", f"{REV}:{BASE}{path}"]
    )
    if sha256(raw).hexdigest() != DIGESTS[path]:
        raise ValueError("unexpected study bytes")
    return json.loads(raw)


def need(test):
    if not test:
        raise ValueError("upstream result differs")


def bracket(v):
    scaled = v * (1 << 64)
    return [scaled // 1, -(-scaled // 1)]


def value(record):
    x = F(record["fraction"])
    need(bracket(x) == record["Q64"])
    return x


def base(data):
    need(data["status"] == "passed" and data["common_eta"]["eta"] == "1")
    first, second = (data["laws"][key] for key in ("primary", "secondary"))
    a, b = (value(law["J_slope"]) for law in (first, second))
    q = value(data["retained_q"])
    cap = value(data["risk_cap"])
    need(a > 0 > b and q == F(data["retained_K"], 2**32))
    for law in (first, second):
        need(value(law["eta"]) == 1 and value(law["call_slope"]) == 6)
        need(q <= value(law["right"]) and 1 + q * value(law["risk_slope"]) <= cap)
    right = min(value(law["right"]) for law in (first, second))
    need([F(t) for t in data["common_eta"]["q_interval"]] == [0, right])
    need(q <= right < q + F(1, 2**32))
    need(a/6 == value(data["primary_extra_logical_price_cliff"]))
    cliff = a / (a - b)
    need(cliff == value(data["theta_star"]))
    signs = [a + (b-a)*F(i, 2**64) for i in bracket(cliff)]
    need(signs[0] > 0 > signs[1])
    need(signs == [value(x) for x in data["Q64_adjacent_coefficients"]])
    need(len(data["rectangles"]) == 10)
    for rectangle in data["rectangles"]:
        lo, hi = map(value, rectangle["theta_interval"])
        dl, dh = map(value, rectangle["delta_interval"])
        need(0 <= lo <= hi <= 1 and 0 <= dl <= dh)
        coeff = a*(1-hi) + b*hi - 6*dh
        need(coeff == value(rectangle["coefficient"]))
        need(q*coeff == value(rectangle["worst_gain_at_retained_K"]))
        need(rectangle["boundary_rule"] == (
            "Kmax" if coeff > 0 else "zero" if coeff < 0 else "all"))
    return a, b, q


def comparison(data):
    need(data["status"] == "completed" and data["tasks_evaluated"] == 6)
    keys = ("method", "target_successes", "tasks", "heldout_prefix_hits", "heldout_prefix_count",
            "preservation_top1_mean", "preservation_kl_mean",
            "parent_inclusive_build_seconds_sum", "build_backward_calls")
    rows = []
    for row in data["methods"]:
        if row["method"] != "original":
            need(row["delta_l0_each_task"] == [257]*6)
        rows.append({k: row[k] for k in keys})
    need(len(rows) == 7)
    return {"model": data["model"], "revision": data["revision"], "upstream_only": True,
            "device": data["device"], "rows": rows}


def load(repo=Path(__file__).resolve().parent):
    return base(read(repo, LAW)), comparison(read(repo, LANG))
