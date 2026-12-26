"""Use the immutable WSP LS159 selection rationals and test aggregates to recheck local editing."""

from fractions import Fraction
from hashlib import sha256
from math import isclose
import subprocess, json

BASE = "e97eadd75d6da5222614c97b18b021cb025544c8"
ROOT = "research/wsp_continuation_20261225_e044/ls159/results/"


def run():
    source = {}

    def get(name):
        raw = subprocess.check_output(
            ["git", "show", BASE + ":" + ROOT + name + ".json"]
        )
        source[name] = sha256(raw).hexdigest()
        return json.loads(raw)

    r = get("RESULT.public")
    t = get("STATISTICS")
    f = get("CANDIDATES_SEALED")
    p = get("PROTOCOL")
    assert (
        r["protocol_sha256"] == source["PROTOCOL"]
        and r["seal_sha256"] == source["CANDIDATES_SEALED"]
    )
    assert r["statistics"] == t and r["selection_gates"] == f["decisions"]
    assert (
        not f["production_adoption"]
        and not f["independent_law_loaded"]
        and f["test_worlds_generated"] == 0
    )
    sets = {k: len(get(k + "_PUBLICS")) for k in ("TRAIN", "SELECTION", "TEST")}
    assert list(sets.values()) == [32, 16, 64] and t["worlds"] == sets["TEST"]
    assert p["adam_steps"] == 4096 and f["gradient_calls"] == {
        "adam": 4096,
        "direct": 0,
        "encoder": 0,
    }
    exact = {}
    for key, v in f["selection_metrics"].items():
        x = {k: Fraction(item["exact"]) for k, item in v.items()}
        for k, z in x.items():
            assert float(z) == r["selection_metrics"][key][k]
            assert Fraction(v[k]["lower"]) <= z <= Fraction(v[k]["upper"])
        assert x["J"] == x["mean"] - x["pooled_CVaR95"] / 4 - x["calls"] / 100
        exact[key] = x
    original = exact["e6"]
    decisions = {}
    output = {}
    for family in ("adam", "direct"):
        candidates = ["e6"]
        for weight in p["alpha_menu"]:
            key = family + "_" + str(weight)
            z = exact[key]
            q = dict(
                calls=z["calls"] <= original["calls"],
                mean=z["mean"] >= original["mean"],
                risk=z["pooled_CVaR95"] <= original["pooled_CVaR95"],
            )
            decisions[key] = q
            if all(q.values()):
                candidates.append(key)
        output[family] = max(candidates, key=lambda k: exact[k]["J"])
    assert decisions == f["decisions"] and output == f["selected"] == r["selected"]
    assert all(k == "e6" for k in output.values())
    results = {}
    for law, rows in r["test_metrics"].items():
        assert rows["selected_adam"] == rows["e6"] == rows["selected_direct"]
        for item in rows.values():
            v = {k: a["display"] for k, a in item.items()}
            assert isclose(
                v["mean"] - v["pooled_CVaR95"] / 4 - v["calls"] / 100,
                v["J"],
                abs_tol=1.0e-14,
                rel_tol=0.0,
            )
        pairs = {}
        for name, metrics in t["laws"][law]["contrasts"].items():
            a, b = name.split(" minus ")
            for k, info in metrics.items():
                delta = rows[a][k]["display"] - rows[b][k]["display"]
                assert abs(delta - info["point"]) < 1.0e-12
            pairs[name] = metrics["J"]
        results[law] = dict(
            contrast=pairs, J={k: v["J"]["display"] for k, v in rows.items()}
        )
    sol = r["solver"]
    assert sol["adam"]["shared_lower_bound"] == sol["direct"]["shared_lower_bound"]
    for m in ("adam", "direct"):
        v = sol[m]
        assert (
            abs(v["objective"] - v["shared_lower_bound"] - v["certified_gap"]) < 1.0e-14
            and v["dimensions"] == 159
        )
    a, d = [sol[m]["CPU_seconds"] for m in ("adam", "direct")]
    return dict(
        commit=BASE,
        source=source,
        worlds=sets,
        selected=output,
        decisions=decisions,
        law=results,
        solver_ratio=a / d,
        seconds_saved=a - d,
        fraction_of_all_phases=(a - d)
        / r["timing"]["total_measured_phase_CPU_seconds"],
    )


if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False, indent=1))
