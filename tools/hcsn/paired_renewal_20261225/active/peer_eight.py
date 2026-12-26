"""Verify publication bytes and recompute the implications of published WSP summaries."""

from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import json, subprocess
from relation_results import read

MAIN = "49b9125c1ada1a8ecf43be6065442b668c28d937"
PREFIX = "research/wsp_continuation_20261225_3b67/"
OLD = "5b69a046d886cf4c2a73c50e58197360ea15d8f5"
STAGE = "tools/hcsn/digital_joint_20261102/"


def get(c, p):
    return subprocess.check_output(["git", "show", c + ":" + p])


def verified():
    work = json.loads(get(MAIN, PREFIX + "MILESTONE_18_PUBLICATION.json"))
    index = {}
    assert not work["checkpoint_or_individual_TRAIN_arrays_included"]
    for f in work["files"]:
        k = f["path"]
        blob = get(MAIN, PREFIX + k)
        assert sha256(blob).hexdigest() == f["sha256"] and len(blob) == f["bytes"]
        oid = (
            subprocess.check_output(["git", "hash-object", "--stdin"], input=blob)
            .strip()
            .decode()
        )
        assert oid == f["git_blob"] and k not in index
        index[k] = blob
    assert len(index) == 145
    old = json.loads(get(OLD, STAGE + "FORMAL_SOURCE_FREEZE_ATTEMPT2.json"))
    code = old["sources"]
    assert len(code) == 20
    for f, d in code.items():
        assert sha256(get(OLD, f)).hexdigest() == d
    key = code[STAGE + "joint_kernel.py"]
    assert key.encode() in index["e6_core_gauge_bridge_v2/THEORY.zh.md"]
    return index, dict(
        files=len(index),
        bytes=sum(map(len, index.values())),
        prior=len(code),
        kernel=key,
    )


def numeric(data):
    name = "native_lsq159_train_fixed_lambda_recovery_v2/"
    n = json.loads(data[name + "PUBLIC_RESULT.json"])
    q = json.loads(data[name + "ROOT_SAVED_NUMERIC_AUDIT.json"])
    p = n["certificate"]

    def f(key):
        return Fraction(p[key])

    lower = f("matrix_lower_bound")
    lam = f("common_lambda")
    slack = f("radius") ** 2 - f("actual_norm_squared")
    assert (
        lower == Fraction(1, 131072)
        and lam > 0
        and slack > 0
        and slack == Fraction(q["radius_squared_slack"])
    )
    assert all(f(k) == Fraction(v) for k, v in q["exact_values"].items())
    primal = slack * lam
    residual = f("exact_residual_squared") / (lower + lam)
    assert primal + residual == f("certified_suboptimality_upper") and q["passed"]
    r = n["result"]
    assert (
        r["numeric_certified"]
        and r["actual_native_call_count"]
        == r["confirmed_native_returns"]
        == r["new_fixed_lambda_solves"]
        == 1
    )
    assert not any(
        r[k]
        for k in [
            "TEST_reads",
            "model_parameter_writes",
            "new_training_stages",
            "new_backward",
            "new_lambda_searches",
            "new_model_forwards",
            "production_adoption",
            "quality_evaluated",
        ]
    )
    return dict(
        gap=float(primal + residual),
        slack_term=float(primal),
        residual_term=float(residual),
        factorization_pivots=q["positive_diagonal_entries"],
        owner_time=r["owned_call_wall_seconds"],
        exact_receipt_time=r["exact_receipt_wall_seconds"],
    )


def gauge(data):
    e = "e6_core_gauge_bridge_v2/q1/"
    r = json.loads(data[e + "RECONSTRUCTION.json"])
    s = json.loads(data[e + "RESULT.json"])
    g = json.loads(data[e + "GAUGE.json"])
    d = json.loads(data[e + "DERIVATIVES.json"])
    assert len(d) == 24 and len({(a["parameter"], a["index"]) for a in d}) == 12
    assert len({(a["parameter"], a["index"], a["step"]) for a in d}) == 24 and {
        a["step"] for a in d
    } == {2**-12, 2**-13}
    for row in d:
        assert (
            abs(row["central_difference"] - row["analytic"])
            == row["abs_error"]
            <= row["bound"]
        )
    assert s["passed"] and not s["quality_admitted"] and not s["production_adoption"]
    c = s["counts"]
    assert (
        c["optimizer_steps"] == c["quality_evaluations"] == 0
        and c["backward_returns"] == 1
    )
    assert r["states"] == 554 and not any(
        r[k]
        for k in [
            "numpy_parent_action_differences",
            "numpy_parent_output_word_differences",
            "torch_parent_action_differences",
        ]
    )
    assert len(g["finite_scale_checks"]) == 2 and all(
        z["action_differences"] == 0 and z["changed_raw_words"] == 4
        for z in g["finite_scale_checks"]
    )
    return dict(
        states=r["states"],
        derivatives=len(d),
        coordinates=12,
        max_absolute=max(u["abs_error"] for u in d),
        max_fraction=max(u["abs_error"] / u["bound"] for u in d),
        scale_peak=max(v["score_max_abs"] for v in g["finite_scale_checks"]),
    )


def official(data):
    d = "official_wsp_reproductions_v1/"
    scan = json.loads(data[d + "weightcode_scan/OFFICIAL_RESULT.redacted.json"])
    assert (
        scan["replay"]["exact"]
        and scan["replay"]["n_changed"] == scan["replay"]["n_changed_of_record"] == 257
    )
    rates = []
    for side in ["new", "old"]:
        z = scan[side]
        u, v = [round(z[k] * z["n"]) for k in ["em_base", "em_child"]]
        assert (
            u + z["fixed"] - z["broken"] == v
            and u / z["n"] == z["em_base"]
            and v / z["n"] == z["em_child"]
        )
        rates.append([u, v, z["n"]])
    w = json.loads(data[d + "weightloop_r1/OFFICIAL_REPORT.json"])
    s = w["selection"]
    leader = max(s["trials"], key=lambda r: (r["utility"], -r["pair_loss"]))
    assert all(s[k] == leader[k] for k in ("recipe", "utility", "pair_loss"))
    assert w["backpropagation_steps"] == w["llm_calls"] == 0
    mse = w["query_MSE"]
    return dict(
        scan=rates,
        edited=257,
        total=scan["n_weights"],
        feedback=w["feedback_count"],
        queries=w["query_count"],
        loop_mse=[mse["original"], mse["updated"]],
        loop_changed=s["changed_parameters"],
    )


def run():
    assert read("eighth_census.json")["base"] == MAIN
    data, stats = verified()
    return dict(
        source=sha256(Path(__file__).read_bytes()).hexdigest(),
        main=MAIN,
        joint=OLD,
        verified=stats,
        numeric=numeric(data),
        gauge=gauge(data),
        official=official(data),
    )


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
