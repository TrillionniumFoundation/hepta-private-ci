"""Frozen 147-parameter actor gate; run only after separate review/approval."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

CONTROL = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PINS = {
    "global_ndu_20261216/budgeted_action_reference/budgeted_four_neuron.py": "39a098712a83959c9484a92588299a60b7d1aa37",
    "global_ndu_20261216/budgeted_action_reference/README.md": "c38c51dc38e53723b7971ba2fa0385043e271b71",
    "global_ndu_20261216/budgeted_action_reference/fixtures.json": "52fbc425165c81c91a213c2ae9b6fb0bf3778cad",
    "renewal/initial_gap_20261217/torch_initial_gap.py": "9934243e291e1d5f78091b75c786f09694052bb7",
    "renewal/initial_gap_20261217/initial_gap_kernel.py": "607ec103d97a4abb6fa4805a658b5abbfb5fc996",
    "global_ndu_20261216/trajectory_partition/partition_utility.py": "a30362c156377ba8538e813210a15735d5bf9fc8",
    "global_ndu_20261216/polynomial_cotangent/torch_polynomial.py": "ec64289e24a55b77cf9fda5291ff1102721af491",
    "global_ndu_20261216/polynomial_cotangent/polynomial_cotangent.py": "4288aef86f1b57718c6d499f5feaf88127c36c4f",
}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def serial(value):
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    if hasattr(value, "tolist"):
        return serial(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


def rejections(checks, fixtures):
    model, torch = checks.model, checks.torch
    theta, prompt = model.deterministic_parameters(True), torch.tensor(fixtures["prompt"], dtype=torch.float64)
    bases = [torch.tensor(fixtures["supplied_base_cases"][0][k], dtype=torch.float64)
             for k in ("action_uniform", "normal", "exponential")]
    rows = []
    checks.PARTIAL["rejections"] = rows
    def reject(name, call, expected=(ValueError, TypeError, ArithmeticError), message=None):
        try:
            call()
        except expected as error:
            if message is not None and message not in str(error):
                raise AssertionError(name+": wrong rejection message") from error
            rows.append(dict(name=name, exception=type(error).__name__, message=str(error)))
        else:
            raise AssertionError(name+": accepted a forbidden input")
    def replay(history=None, overrides=None, parameter=None, fixed_prompt=None):
        return model.replay(theta if parameter is None else parameter,
            prompt if fixed_prompt is None else fixed_prompt,
            [[{"action": "STOP"}] if history is None else history], checks.profile(fixtures, overrides or {}))
    def rollout(which=None, value=None, grad=False, supplied=None):
        chosen = [x.clone() for x in bases] if supplied is None else supplied
        if which is not None:
            if grad:
                chosen[which].requires_grad_(True)
            else:
                chosen[which][0, 0] = value
        return model.rollout(theta, prompt, *chosen)
    for name, change in [
        ("unfunded reserve", {"budget": 3}), ("nonpositive init cost", {"cost_init": 0}),
        ("nonpositive policy cost", {"cost_policy": 0}), ("nonpositive decoder cost", {"cost_decoder": 0}),
        ("nonpositive refine cost", {"cost_refine": [0, 3, 3, 4]}),
        ("negative price", {"price_init": -0.01}), ("infinite price", {"price_policy": float("inf")}),
        ("nan price", {"price_decoder": float("nan")}), ("negative refine price", {"price_refine": [-1, 0, 0, 0]}),
        ("zero discount", {"gamma": 0}), ("discount above one", {"gamma": 1.1}),
        ("negative horizon", {"horizon": -1}), ("boolean budget", {"budget": True}),
    ]:
        reject(name, lambda change=change: checks.profile(fixtures, change))
    for name, history, override in [
        ("noncanonical action", [{"action": "text"}], {}),
        ("illegal mask", [{"action": "AUDIO", "count": 1, "gap": 0.4}], {"budget": 7}),
        ("missing decision", [], {}), ("action after STOP", [{"action": "STOP"}]*2, {}),
        ("action after horizon", [{"action": "STOP"}], {"horizon": 0}),
        ("action after budget", [{"action": "STOP"}], {"budget": 4}),
        ("STOP extra fields", [{"action": "STOP", "count": 0}], {}),
    ]:
        reject(name, lambda history=history, override=override: replay(history, override))
    for count in (-1, 0.5, 2**52+1, True):
        reject("bad count "+repr(count), lambda count=count: replay(
            [{"action": "TEXT", "count": count, "gap": 0.6}, {"action": "STOP"}]))
    for gap in (0.0, -1.0, float("inf"), float("nan")):
        reject("bad gap "+repr(gap), lambda gap=gap: replay(
            [{"action": "TEXT", "count": 0, "gap": gap}, {"action": "STOP"}]))
    for name, which, value in [("uniform zero", 0, 0.0), ("uniform one", 0, 1.0),
                              ("normal nonfinite", 1, float("nan")),
                              ("exponential zero", 2, 0.0), ("exponential negative", 2, -1.0)]:
        reject(name, lambda which=which, value=value: rollout(which, value))
    for which in range(3):
        reject("gradient-bearing base "+str(which), lambda which=which: rollout(which, grad=True))
    reject("wrong H", lambda: rollout(supplied=[x[:, :3] for x in bases]))
    reject("empty M", lambda: rollout(supplied=[x[:0] for x in bases]))
    reject("mismatched bases", lambda: rollout(supplied=[bases[0], bases[1][:1], bases[2]]))
    reject("parameter shape", lambda: replay(parameter=theta[:146]))
    reject("parameter dtype", lambda: replay(parameter=theta.float()))
    reject("prompt shape", lambda: replay(fixed_prompt=torch.zeros(3, dtype=torch.float64)))
    reject("prompt dtype", lambda: replay(fixed_prompt=prompt.float()))
    reject("gradient-bearing prompt", lambda: replay(fixed_prompt=prompt.clone().requires_grad_(True)))
    def higher_order(which):
        graph = replay(fixtures["replay_cases"][2]["history"])
        value = checks.objective(graph, 0.7) if which == "utility" else graph["trajectories"][0]["trace"][0]["reset"]["log_density"]
        return torch.autograd.grad(value, theta, create_graph=True)
    for which in ("density", "utility"):
        reject("create_graph "+which, lambda which=which: higher_order(which), (RuntimeError,), "first-order")
    assert len(rows) == 46
    return {"rejections": rows, "count": len(rows), "higher_order_scope": "custom density and full utility API"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh gate output; do not overwrite an earlier receipt")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    result = {"status": "running", "scope": "fixed-history CPU/F64 147-parameter engineering",
              "root_center": 0.0, "etas": [0.0, 0.7, 3.0], "fd_steps": [1e-5, 5e-6],
              "training_updates": 0, "rng_draw_calls": 0, "scientific_trial": False,
              "iid_expectation_validation": False, "uniform_numeric_error_bound": False,
              "gpu_requested": False, "actual_just_fmt": "separate workflow gate",
              "predeclared_counts": {"replay_histories": 8, "separate_profiles": 4, "supplied_base_profiles": 2, "rejections": 46},
              "stages": []}
    paths, phase = {}, "source and dependency preflight"
    def save():
        result["wall_seconds"] = time.perf_counter()-started
        args.output.write_text(json.dumps(serial(result), indent=2, allow_nan=False)+"\n")
    save()
    try:
        if sys.flags.optimize:
            raise RuntimeError("Python optimization disables assertion checks; run without -O")
        paths = {name: CONTROL/name for name in PINS}
        paths.update({name: HERE/name for name in ("verify_budgeted_actor.py", "actor_verifier_checks.py", "GATE_PROTOCOL.md")})
        raw = {name: path.read_bytes() for name, path in paths.items()}
        result["source_before"] = {name: identity(data) for name, data in raw.items()}
        for name, pin in PINS.items():
            if result["source_before"][name]["git_blob"] != pin:
                raise RuntimeError("frozen source identity mismatch: "+name)
        fixture_key = "global_ndu_20261216/budgeted_action_reference/fixtures.json"
        fixtures = json.loads(raw[fixture_key])
        if fixtures["source_git_blob"] != PINS["global_ndu_20261216/budgeted_action_reference/budgeted_four_neuron.py"]:
            raise RuntimeError("fixture source binding mismatch")
        sys.path.insert(0, str(CONTROL))
        from global_ndu_20261216.budgeted_action_reference import actor_verifier_checks as checks
        checks.torch.set_num_threads(1)
        versions = (platform.python_version(), checks.np.__version__, checks.torch.__version__)
        result.update(python=versions[0], numpy=versions[1], torch=versions[2], threads=checks.torch.get_num_threads())
        if versions != ("3.12.16", "2.4.6", "2.14.1+cpu"):
            raise RuntimeError("this gate requires the reviewed pinned Python/NumPy/Torch CPU environment")
        result["parameters"] = checks.model.deterministic_parameters().tolist()
        result["source_identity_preflight"] = "passed"
        save()
        groups = {}
        for case in fixtures["replay_cases"]:
            groups.setdefault(json.dumps(case["profile_overrides"], sort_keys=True), []).append(case)
        jobs = [("replay "+key, lambda cases=cases: checks.replay_check(fixtures, cases)) for key, cases in groups.items()]
        jobs += [("supplied bases "+case["name"], lambda case=case: checks.base_check(fixtures, case))
                 for case in fixtures["supplied_base_cases"]]
        jobs += [("static STOP comparison", lambda: checks.static_check(fixtures)),
                 ("domain and first-order rejections", lambda: rejections(checks, fixtures))]
        for phase, call in jobs:
            checks.PARTIAL.clear()
            stage_started = time.perf_counter()
            metrics = call()
            result["stages"].append(dict(name=phase, status="passed", seconds=time.perf_counter()-stage_started, metrics=metrics))
            save()
        result["status"] = "passed"
    except Exception as error:
        result["status"] = "failed"
        result["stages"].append(dict(name=phase, status="failed", exception_type=type(error).__name__,
            message=str(error), traceback=traceback.format_exc(), partial=getattr(locals().get("checks"), "PARTIAL", {})))
        traceback.print_exc()
    try:
        result["source_after"] = {name: identity(path.read_bytes()) for name, path in paths.items()}
        result["source_unchanged"] = result.get("source_before") == result["source_after"]
        if not result["source_unchanged"]:
            raise RuntimeError("gate input or verifier changed during execution")
    except Exception as error:
        result["status"] = "failed"
        result["final_identity_error"] = dict(type=type(error).__name__, message=str(error))
    save()
    print(json.dumps(dict(status=result["status"], stages=len(result["stages"]), output=str(args.output))))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
