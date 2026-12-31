"""Frozen finite tail/frontier qualification; exact arithmetic, never a solver."""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

CAP = 4 * 1024 * 1024
sys.dont_write_bytecode = True


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def read_regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > CAP:
        raise ValueError("ordinary single-link file within 4 MiB required")
    raw = path.read_bytes()
    if len(raw) != info.st_size:
        raise OSError("input changed during read")
    return raw


def mathematical_menu(menu, saved, tb, fr, check):
    by_id = {row["id"]: row for row in saved["rows"]}
    inside, active = by_id["interior"], by_id["active_face"]
    base = tb.lump(menu["tail"]["known_p"], menu["tail"]["known_values"],
                   menu["tail"]["mass"], menu["tail"]["payoff"])
    beta, delta = F(menu["risk"]["beta"]), F(menu["risk"]["delta"])
    t = F(menu["risk"]["threshold"])
    lower = tb.exact_witness(base["p"], base["lower"], beta, delta, t)
    at = menu["active_tail"]
    active_witness = tb.exact_witness(("1/4", "3/4"), ("4", "0"),
                                     at["beta"], at["delta"], at["threshold"])
    check("saved-interior-input", inside["p"] == ["1/2", "1/2"]
          and inside["values"] == ["3/8", "0"] and inside["beta"] == "1" and inside["delta"] == "1/16")
    check("saved-interior-exact-in-interval", F(inside["value"][0]) <= lower["value"] <= F(inside["value"][1])
          and all(F(a) <= q <= F(b) for (a, b), q in zip(inside["q_bounds"], lower["q"])))
    check("saved-active-input", active["p"] == ["1/4", "3/4"] and active["values"] == ["4", "0"]
          and active["beta"] == "1" and active["delta"] == "4/9")
    check("saved-active-exact-in-interval",
          F(active["value"][0]) <= active_witness["value"] <= F(active["value"][1])
          and all(F(a) <= q <= F(b) for (a, b), q in zip(active["q_bounds"], active_witness["q"])))
    check("original-risk-tail-order-fails", 1 + F(3) == 4
          and 1 + F(75, 16) == F(91, 16) and (4 * (F(5, 4) + 1)) ** 2 == 81 < 91)
    grouping = menu["grouping"]
    lifted = tb.proportional_lift(grouping["p"], grouping["qbar"], grouping["groups"])
    compressed = tb.group_chi(grouping["p"], lifted, grouping["groups"])
    check("proportional-lift", lifted == (F(17, 40), F(23, 160), F(69, 160))
          and compressed["p"] == base["p"] and compressed["q"] == lower["q"])
    check("proportional-chi-equality", compressed["excess"] == 0
          and compressed["full_chi"] == compressed["compressed_chi"] == F(9, 400))
    other = tb.group_chi(grouping["p"], grouping["nonproportional_q"], grouping["groups"])
    check("nonproportional-chi-excess", other["excess"] == F(1, 2400))
    check("nonproportional-feasible-ball", other["full_chi"] == F(11, 480) < beta * beta * delta)
    check("lower-exact-value-q", lower["value"] == F(11, 64)
          and lower["q"] == (F(17, 40), F(23, 40)) and lower["penalty"] == (F(1, 80),) * 2)
    transport = tb.transport_from_exact_witness(base["p"], base["lower"], base["upper"], beta, delta, t)
    tail_dag = [
        {"kind": "stop", "value": ["3/8", "3/8"]},
        {"kind": "continue", "edges": [{"child": 0, "p": "1/2", "reward": ["0", "0"], "gamma": ["1", "1"]}],
         "tail": {"mass": "1/2", "payoff": ["0", "3/8"], "envelope_reference": "finite fixture tail values in [0,3/8]"},
         "beta": "1", "delta": "1/16", "threshold": "23/16", "cost": ["0", "0"],
         "outer": {"profile": "affine_reference", "gain": "1", "offset": "0"}}]
    tail_result = fr.evaluate(tail_dag)
    check("whole-tail-upper-exact-constant", transport["interval"] == (F(11, 64), F(3, 8))
          and tail_result["values"][-1] == transport["interval"])
    width = transport["interval"][1] - transport["interval"][0]
    check("tail-width-strictly-exceeds-nominal", width == F(13, 64) > F(1, 2) * F(3, 8))
    cap = tb.optimizer_tail_mass_cap(base["p"], base["lower"], beta, base["tail_index"])
    check("optimizer-tail-cap-exact", cap == F(19, 32))
    check("actual-optimal-tail-below-cap", lower["q"][-1] == F(23, 40) <= cap)
    check("range-weight-width-covers", width <= cap * F(3, 8))
    check("ball-upper-square-identity", (F(5, 8) - F(1, 2)) ** 2
          == beta * beta * delta * F(1, 2) * (1 - F(1, 2)) and cap < F(5, 8))
    mean_case = tb.transport_from_exact_witness(base["p"], base["lower"], base["upper"], 0, delta)
    check("beta-zero-exact-mean", mean_case["interval"] == (F(3, 16), F(3, 8)))
    empty = tb.lump(("1/2", "1/2"), (("3/8", "3/8"), ("0", "0")), 0, ("-99", "99"))
    check("tau-zero-no-coordinate", empty["tail_index"] is None and len(empty["p"]) == 2)
    empty_value = tb.transport_from_exact_witness(empty["p"], empty["lower"], empty["upper"], beta, delta, t)
    check("tau-zero-exact-point", empty_value["interval"] == (F(11, 64),) * 2)
    all_tail = tb.lump((), (), 1, ("-2", "3"))
    all_tail_value = tb.transport_from_exact_witness(all_tail["p"], all_tail["lower"], all_tail["upper"], beta, delta, -1)
    check("tau-one-exact-interval", all_tail_value["interval"] == (F(-2), F(3)))
    constant = tb.lump(("1/2",), (("3/8", "3/8"),), "1/2", ("0", "0"))
    constant_value = tb.transport_from_exact_witness(constant["p"], constant["lower"], constant["upper"], beta, delta, t)
    check("constant-tail-exactness", constant_value["interval"] == (F(11, 64),) * 2)
    active_lump = tb.lump(at["known_p"], at["known_values"], at["mass"], at["payoff"])
    active_value = tb.transport_from_exact_witness(active_lump["p"], active_lump["lower"], active_lump["upper"],
                                                   at["beta"], at["delta"], at["threshold"])
    check("active-face-zero-tail-weight", active_value["q"][-1] == 0)
    check("active-face-tail-width-zero", active_value["interval"] == (F(2, 9),) * 2)
    check("interval-product-negative-values", fr.multiply_intervals(("-2", "-1"), ("1", "2")) == (F(-4), F(-1)))
    check("affine-inverse-cost-sides", fr.affine_inverse(transport["interval"], ("1/64", "3/64"), 2, 0)
          == (F(1, 4), F(23, 32)))
    dag = fr.evaluate(menu["dag"])
    check("stop-no-inverse", dag["values"][2] == (F(35, 64),) * 2)
    check("recursive-inner-value", dag["values"][3] == (F(11, 64),) * 2)
    check("recursive-root-value", dag["values"][4] == (F(11, 32),) * 2)
    flat = (F(0), F(3, 8), F(35, 64), F(35, 64))
    flat_mean = sum(flat) / 4
    flat_var = sum(y * y for y in flat) / 4 - flat_mean * flat_mean
    check("flattened-mean-variance", flat_mean == F(47, 128) and flat_var == F(817, 16384))
    check("flattening-is-not-recursion", 1 + flat_var / delta == F(1841, 1024)
          and (flat_mean + beta * delta) * 512 - F(11, 32) * 512 == 44 and 44 * 44 > 1841)
    check("intersect-refinement", tb.intersect((0, 1), ("1/4", "3/4")) == (F(1, 4), F(3, 4)))
    check("conditional-mean-fixedweights", fr.conditional_mean((dag["values"][3], dag["values"][2]), ("1/2", "1/2"))
          == (F(23, 64),) * 2)
    return {"base": base, "lower_witness": lower, "proportional_grouping": compressed,
            "nonproportional_grouping": other, "transport": transport, "optimizer_tail_mass_cap": cap,
            "active_tail_transport": active_value, "finite_dag": dag, "tail_dag": tail_result}


def negative_menu(menu, tb, fr, check):
    def reject(name, function):
        try:
            function()
        except ValueError:
            check(name, True)
        else:
            check(name, False)
    reject("negative-unbalanced-tail", lambda: tb.lump(("1/2",), ((0, 0),), "1/4", (0, 1)))
    reject("negative-reversed-tail", lambda: tb.lump(("1/2",), ((0, 0),), "1/2", (1, 0)))
    reject("negative-overlapping-groups", lambda: tb.group_chi(
        menu["grouping"]["p"], ("1/2", "1/8", "3/8"), ((0,), (0, 1, 2))))
    reject("negative-false-kkt", lambda: tb.exact_witness(("1/2", "1/2"), ("3/8", 0), 1, "1/16", 1))
    reject("negative-invalid-penalty", lambda: tb.transport_from_certified_lower(
        ("1/2", "1/2"), ("3/8", 0), ("3/8", "3/8"), 1, "1/16", 0,
        ("1/2", "1/2"), ("1/128", "1/128")))
    forward = deepcopy(menu["dag"])
    forward[3]["edges"][0]["child"] = 4
    reject("negative-forward-child", lambda: fr.evaluate(forward))
    reject("negative-stop-continuation", lambda: fr.evaluate([
        {"kind": "stop", "value": (0, 0), "outer": {"profile": "affine_reference", "gain": 1, "offset": 0}}]))
    negative_gamma = deepcopy(menu["dag"])
    negative_gamma[3]["edges"][0]["gamma"] = ("-1", "0")
    reject("negative-negative-gamma", lambda: fr.evaluate(negative_gamma))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--saved-result", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--execute-frozen-menu", action="store_true")
    args = parser.parse_args()
    base, output = Path(__file__).resolve().parent, Path(args.output).absolute()
    start = time.monotonic()
    record = {"schema": "ndu.r372.tail-frontier.finite-result.v1", "complete": False, "passed": False,
              "checks": [], "errors": [], "integrity_errors": [], "final_errors": [],
              "normal_provider_qualification": False, "original_solver_imports": 0,
              "new_ndu_root_solves": 0, "sqrt_calls": 0, "native_model_training_calls": 0}
    tracked, output_ready = {}, False
    def check(name, condition):
        record["checks"].append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)
    def failure(phase, error):
        return {"phase": phase, "type": type(error).__name__, "message": str(error)[:2048],
                "traceback": traceback.format_exc()[:8192]}
    def read(path, expected):
        key = str(path)
        tracked[key] = {"expected": expected, "before": None}
        raw = read_regular(path)
        tracked[key]["before"] = pin(raw)
        if not all(pin(raw)[k] == v for k, v in expected.items()):
            raise ValueError("identity mismatch: " + key)
        return raw
    try:
        if not args.execute_frozen_menu or not sys.flags.isolated or not sys.flags.no_site or sys.flags.optimize:
            raise ValueError("explicit menu and isolated nonoptimized Python required")
        output.mkdir(mode=0o700, exist_ok=False)
        output_ready = True
        freeze = json.loads(read(base / "SOURCE_FREEZE.json", {"sha256": args.freeze_sha256}))
        own = {}
        for name, expected in freeze["files"].items():
            if Path(name).name != name:
                raise ValueError("flat source names required")
            own[name] = read(base / name, expected)
        menu = json.loads(own["MENU.json"])
        saved = json.loads(read(Path(args.saved_result), {key: menu["saved_input"][key] for key in ("bytes", "sha256")}))
        if not saved["complete"] or not saved["passed"]:
            raise ValueError("fixed saved input not complete")
        modules = {}
        for name in ("tail_bounds", "frontier"):
            module = types.ModuleType(name)
            sys.modules[name] = module
            exec(compile(own[name + ".py"], str(base / (name + ".py")), "exec"), module.__dict__)
            modules[name] = module
        record["details"] = mathematical_menu(menu, saved, modules["tail_bounds"], modules["frontier"], check)
        negative_menu(menu, modules["tail_bounds"], modules["frontier"], check)
        if [c["name"] for c in record["checks"]] != menu["positive_checks"] + menu["negative_checks"]:
            raise ValueError("frozen ordered menu mismatch")
        if len(record["checks"]) != menu["expected_mathematical_checks"]:
            raise ValueError("frozen check count mismatch")
        record["complete"] = True
    except BaseException as error:
        record["errors"].append(failure("main", error))
    finally:
        for name, item in tracked.items():
            try:
                item["after"] = pin(read_regular(Path(name)))
                if item["before"] is None or item["before"] != item["after"]:
                    record["integrity_errors"].append({"path": name, "type": "InputChangedOrUnverified"})
            except BaseException as error:
                record["integrity_errors"].append(failure("identity:" + name, error))
    record["source_inputs"] = tracked
    record["elapsed_seconds"] = time.monotonic() - start
    record["passed"] = record["complete"] and not record["errors"] and not record["integrity_errors"]
    seal = None
    try:
        if not output_ready:
            raise OSError("fresh output unavailable")
        raw = (json.dumps(encode(record), sort_keys=True, indent=2) + "\n").encode()
        if len(raw) > CAP:
            raise ValueError("result exceeds 4 MiB")
        path = output / "RESULT.json"
        with path.open("xb") as handle:
            if handle.write(raw) != len(raw):
                raise OSError("partial result write")
            handle.flush()
            os.fsync(handle.fileno())
        if read_regular(path) != raw:
            raise OSError("full result readback failed")
        seal = pin(raw)
    except BaseException as error:
        record["final_errors"].append(failure("final", error))
    summary = {"passed": record["passed"] and seal is not None, "checks": len(record["checks"]), "result": seal}
    for key in ("errors", "integrity_errors", "final_errors"):
        summary[key] = [{k: v for k, v in e.items() if k != "traceback"} for e in record[key]][:8]
    try:
        print(json.dumps(summary, sort_keys=True), flush=True)
    except BaseException:
        return 2
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
