"""Read-only independent array verification; never imports a Hepta model.

Checks archived hashes, matrix conjugacy, trajectories, and real-number Adam
formulas with 60-digit Decimal arithmetic. No training or recurrence is run.
"""

import argparse
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("result_dir", type=Path)
    args = parser.parse_args()
    directory = args.result_dir
    protocol = json.loads((directory / "protocol.json").read_text())
    result = json.loads((directory / "result.json").read_text())
    manifest = json.loads((directory / "artifact_manifest.json").read_text())
    source = json.loads((directory / "source_manifest.json").read_text())
    atol, rtol = protocol["absolute_tolerance"], protocol["relative_tolerance"]
    failures, checks = [], 0
    maxima = {"trajectory": 0.0, "gradient": 0.0, "parameter_mapping": 0.0, "decimal_adam": 0.0}
    negative_rows, exact_rows = [], []

    def check(name, condition):
        nonlocal checks
        checks += 1
        if not condition:
            failures.append(name)

    def close(name, actual, expected, category):
        actual, expected = np.asarray(actual), np.asarray(expected)
        if actual.shape != expected.shape:
            check(name + ":shape", False)
            return
        difference = np.abs(actual - expected)
        maxima[category] = max(maxima[category], float(difference.max()))
        check(name, bool(np.isfinite(actual).all() and np.isfinite(expected).all() and np.all(difference <= atol + rtol * np.maximum(np.abs(actual), np.abs(expected)))))

    def exact_fields(actual, expected):
        return {
            "numeric_exact_equal": bool(np.array_equal(actual, expected)),
            "bitwise_equal": bool(actual.dtype == expected.dtype and actual.shape == expected.shape and actual.tobytes(order="C") == expected.tobytes(order="C")),
        }

    for row in manifest["files"]:
        path = directory / row["path"]
        raw = path.read_bytes()
        check("artifact:" + row["path"], len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"])
    for row in source["files"]:
        raw = (directory / "vendor" / row["path"]).read_bytes()
        git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        check("source:" + row["path"], hashlib.sha256(raw).hexdigest() == row["sha256"] and git_blob == row["git_blob"])
    check("source_ref", source["source_ref"] == protocol["source_ref"] == result["source_ref"])
    check("scope", result["owner_adoptions"] == result["wrapper_state_rebindings"] == result["product_api_changes"] == result["independent_scientific_tasks"] == 0)
    check("count", len(result["cases"]) == len(protocol["seeds"]) * len(protocol["kernels"]))
    calls = json.loads((directory / "calls.json").read_text())
    check("physical_steps", sum(calls["physical_optimizer_step_deltas"]) == protocol["expected_physical_optimizer_steps"])
    check("no_source_unwind", all(x["attempted"] == x["returned"] and x["unwound"] == 0 for x in calls["methods"].values()))
    p = np.eye(protocol["dimensions"]["hidden"])[:, protocol["permutation"]]
    h, d, a = protocol["dimensions"]["hidden"], protocol["dimensions"]["input"], protocol["dimensions"]["action"]
    r = np.zeros((d + h, d + h))
    r[:d, :d] = np.eye(d)
    r[d:, d:] = p
    s = np.zeros((h + a, h + a))
    s[:h, :h] = p
    s[h:, h:] = np.eye(a)

    def matrix_map(name, value, kind):
        if name == "Wh":
            return s.T @ value
        if name in ("bh", "Wy", "by"):
            return value
        if name.startswith("b") or name == "decay":
            return value @ p
        if kind == "gru":
            return p.T @ value @ p if name.startswith("U") else value @ p
        if kind == "cfc":
            return r.T @ value @ p
        return value @ p

    def decimals(values):
        return [Decimal.from_float(float(x)) for x in values.ravel()]

    for case in result["cases"]:
        kind, seed = case["kind"], case["seed"]
        label = f"{kind}:{seed}"
        check(label + ":status", case["status"] == "passed")
        with np.load(directory / f"case-{kind}-{seed}.npz", allow_pickle=False) as raw:
            keys = [key.split("__", 2)[2] for key in raw.files if key.startswith("before__p__")]
            for key in keys:
                for group in ("p", "m", "v"):
                    close(label + ":map:" + group + ":" + key, raw["mapped_before__" + group + "__" + key], matrix_map(key, raw["before__" + group + "__" + key], kind), "parameter_mapping")
                close(label + ":gradient:" + key, raw["gradient_mapped__" + key], matrix_map(key, raw["gradient_before__" + key], kind), "gradient")
                for group in ("p", "m", "v"):
                    close(label + ":successor:" + group + ":" + key, raw["successor_mapped__" + group + "__" + key], matrix_map(key, raw["successor_original__" + group + "__" + key], kind), "parameter_mapping")
            close(label + ":hidden", raw["mapped_hidden"], raw["reference_hidden"] @ p, "trajectory")
            close(label + ":logits", raw["mapped_logits"], raw["reference_logits"], "trajectory")
            close(label + ":replay", raw["mapped_hidden"], raw["replay_hidden"][protocol["cutover_after_events"]:], "trajectory")
            exact = {}
            for name, actual, expected in (
                ("state_equivariance", raw["mapped_hidden"], np.take(raw["reference_hidden"], protocol["permutation"], axis=2)),
                ("output_equivariance", raw["mapped_logits"], raw["reference_logits"]),
                ("prefix_replay_equivariance", raw["mapped_hidden"], raw["replay_hidden"][protocol["cutover_after_events"]:]),
                ("output_replay_equivariance", raw["mapped_logits"], raw["replay_logits"][protocol["cutover_after_events"]:]),
            ):
                exact[name] = exact_fields(actual, expected)
                for field, value in exact[name].items():
                    check(label + ":reported:" + name + ":" + field, case["checks"][name][field] == value)
            exact_rows.append({"kind": kind, "seed": seed, "checks": exact})
            negative = {
                "unmapped_hidden": float(np.max(np.abs(raw["stale_logits"] - raw["reference_logits"]))),
                "zero_hidden": float(np.max(np.abs(raw["reset_logits"] - raw["reference_logits"]))),
                "unmapped_moments": max(float(np.max(np.abs(raw["successor_stale_moments__p__" + key] - raw["successor_mapped__p__" + key]))) for key in keys),
                "reset_moments_and_step": max(float(np.max(np.abs(raw["successor_reset_moments__p__" + key] - raw["successor_mapped__p__" + key]))) for key in keys),
            }
            for name, value in negative.items():
                check(label + ":negative_report:" + name, value == case["negative_control_differences"][name])
            negative_rows.append({"kind": kind, "seed": seed, "differences": negative})
            for arm in ("original", "mapped", "stale_moments", "reset_moments"):
                grad_prefix = "gradient_before__" if arm == "original" else "gradient_mapped__"
                with localcontext() as context:
                    context.prec = 60
                    gradients = {key: decimals(raw[grad_prefix + key]) for key in keys}
                    norm = sum((x * x for values in gradients.values() for x in values), Decimal(0)).sqrt()
                    clip = Decimal(str(protocol["gradient_norm_cap"]))
                    scale = min(Decimal(1), clip / max(norm, Decimal("1e-12")))
                    beta1, beta2 = Decimal("0.9"), Decimal("0.999")
                    lr, eps = Decimal(str(protocol["learning_rate"])), Decimal("1e-8")
                    before_steps = int(raw["successor_input_" + arm + "__steps"])
                    check(label + ":step:" + arm, int(raw["successor_" + arm + "__steps"]) == before_steps + 1)
                    for key in keys:
                        prefix = "successor_input_" + arm
                        oldp = decimals(raw[prefix + "__p__" + key])
                        oldm = decimals(raw[prefix + "__m__" + key])
                        oldv = decimals(raw[prefix + "__v__" + key])
                        expected = []
                        for parameter, moment, variance, gradient in zip(oldp, oldm, oldv, gradients[key]):
                            gradient *= scale
                            newm = beta1 * moment + (1 - beta1) * gradient
                            newv = beta2 * variance + (1 - beta2) * gradient * gradient
                            mh = newm / (1 - beta1 ** (before_steps + 1))
                            vh = newv / (1 - beta2 ** (before_steps + 1))
                            expected.append(float(parameter - lr * mh / (vh.sqrt() + eps)))
                        close(label + ":decimal_adam:" + arm + ":" + key, raw["successor_" + arm + "__p__" + key].ravel(), np.asarray(expected), "decimal_adam")
    with np.load(directory / "drift.npz", allow_pickle=False) as raw:
        cut = protocol["drift_case"]["cutover_after_events"]
        observed = raw["carry_hidden"] - raw["new_hidden"][cut:]
        expected = (raw["old_hidden"][cut] - raw["new_hidden"][cut]) * raw["alpha_new"][None, None, :] ** np.arange(len(observed))[:, None, None]
        close("drift:identity", observed, expected, "trajectory")
        rho = float(np.max(raw["alpha_new"]))
        epsilon = 2 * np.max(np.abs(raw["alpha_new"] - raw["alpha_old"])) + np.max(np.abs(raw["observations"] @ (raw["new__p__Wx"] - raw["old__p__Wx"]) + raw["new__p__bx"] - raw["old__p__bx"]), axis=1)
        close("drift:epsilon_formula", raw["epsilon"], epsilon, "trajectory")
        replay_bound = [0.0]
        for local_bound in epsilon:
            replay_bound.append(rho * replay_bound[-1] + float(local_bound))
        close("drift:replay_bound_formula", raw["replay_bound"], np.asarray(replay_bound), "trajectory")
        replay_error = np.max(np.abs(raw["new_hidden"] - raw["old_hidden"]), axis=(1, 2))
        carry_error = np.max(np.abs(observed), axis=(1, 2))
        logit_error = np.max(np.abs(raw["carry_logits"] - raw["new_logits"][cut:]), axis=(1, 2))
        carry_bound = np.max(np.abs(raw["old_hidden"][cut] - raw["new_hidden"][cut])) * rho ** np.arange(len(observed))
        head_lipschitz = float(np.linalg.norm(raw["new__p__Wh"][:h], 1) * np.linalg.norm(raw["new__p__Wy"], 1))
        close("drift:carry_bound_formula", raw["carry_bound"], carry_bound, "trajectory")
        close("drift:head_bound_formula", raw["head_lipschitz"], np.asarray(head_lipschitz), "trajectory")
        check("drift:whole_replay_bound", bool(np.all(replay_error <= np.asarray(replay_bound) + atol)))
        check("drift:local_bound", bool(np.all(raw["actual_defect"] <= raw["epsilon"] + atol)))
        check("drift:carry_bound", bool(np.all(np.max(np.abs(observed), axis=(1, 2)) <= raw["carry_bound"] + atol)))
        check("drift:logit_bound", bool(np.all(np.max(np.abs(raw["carry_logits"] - raw["new_logits"][cut:]), axis=(1, 2)) <= float(raw["head_lipschitz"]) * np.max(np.abs(observed), axis=(1, 2)) + atol)))
        drift_summary = dict(identity_maximum_absolute_error=float(np.max(np.abs(observed-expected))), identity_exact_equality=exact_fields(observed, expected), maximum_carry_state_error=float(np.max(carry_error)), maximum_carry_logit_error=float(np.max(logit_error)), rho=rho, head_lipschitz=head_lipschitz, whole_replay_bound_passed=bool(np.all(replay_error <= np.asarray(replay_bound) + atol)), carry_bound_passed=bool(np.all(carry_error <= carry_bound + atol)), head_bound_passed=bool(np.all(logit_error <= head_lipschitz * carry_error + atol)))
        for field in ("rho", "head_lipschitz", "maximum_carry_state_error", "maximum_carry_logit_error"):
            check("drift:reported:"+field, result["drift"][field] == drift_summary[field])
    negative_summary = {}
    for kind in protocol["kernels"]:
        rows = [row for row in negative_rows if row["kind"] == kind]
        negative_summary[kind] = {}
        for name in protocol["negative_controls"]:
            values = [row["differences"][name] for row in rows]
            discriminating = [row["seed"] for row in rows if row["differences"][name] > protocol["negative_control_minimum_absolute_difference"]]
            observed = bool(discriminating)
            negative_summary[kind][name] = {"minimum_absolute_difference": min(values), "maximum_absolute_difference": max(values), "seeds_above_threshold": discriminating, "all_seeds_discriminating": len(discriminating) == len(rows), "predeclared_gate_passed": observed}
            check("negative_gate:" + kind + ":" + name, observed and result["negative_control_gates"][kind][name] == observed)
    report = {"schema": "hepta.temporal-coordinate-readonly-verification.v1", "passed": not failures, "checks": checks, "failures": failures, "maximum_absolute_errors": maxima, "negative_control_discrimination": negative_summary, "exact_equality_reports": exact_rows, "drift": drift_summary, "model_imports": 0, "model_forward_calls": 0, "optimizer_steps": 0, "artifacts_modified": 0, "decimal_precision": 60}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
