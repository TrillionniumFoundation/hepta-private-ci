"""Exact saved-law allocation analysis; no new atoms, RNG, model or training."""
import argparse
from fractions import Fraction as Q
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCES = ("compare_stratified.py", "PROTOCOL_ZH.md", "INPUT_BINDINGS.json")
PROFILES = ("affine", "quadratic", "cubic", "reciprocal", "entropic")
PARAMETERS = ("1/4", "1/2", "3/4")
BUDGETS, COSTS = (64, 128, 256, 512, 1024), (1, 2, 4, 8, 16)
ROOTS = ("original_run", "original_execution", "original_source", "cost_run", "cost_source", "receipts")
PLAN = {"budgets": list(BUDGETS), "costs": list(COSTS), "profiles": list(PROFILES),
        "parameters": list(PARAMETERS), "rows": 75, "saved_counts": {"cases": 154, "atoms": 1840, "checks": 835},
        "level_atoms_used": 1815, "fine_atoms_reused": 1215, "dp_states_including_bases": 76035,
        "transition_limit": 8000000, "state_json_bytes_limit": 134217728,
        "inner_deadline_seconds": 600, "required_free_bytes": 268435456,
        "random_draws": 0, "new_atoms": 0, "model_calls": 0}


def require(value, label):
    if not value:
        raise ValueError(label)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_json(path):
    return json.loads(path.read_bytes())


def wire(value):
    if isinstance(value, Q):
        return str(value)
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def save_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(wire(value), indent=2, sort_keys=True, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def safe_member(root, name):
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts, "Relative member")
    path = root / relative
    require(path.is_file() and all(not p.is_symlink() for p in (path, *path.parents) if p == root or root in p.parents),
            "Regular, non-symlink member: " + str(path))
    return path


def closed_manifest(root, observed, prefix):
    manifest = read_json(root / "MANIFEST.json")
    if "files" in manifest:
        require(manifest["output_complete"] is True, "Closed input manifest")
        manifest = manifest["files"]
    paths = list(root.rglob("*"))
    require(not root.is_symlink() and all(not p.is_symlink() for p in paths), "No input links")
    require({str(p.relative_to(root)) for p in paths if p.is_file()} == set(manifest) | {"MANIFEST.json"},
            "Complete input file inventory: " + prefix)
    for name, fixed in manifest.items():
        observed[prefix + "/" + name] = identity(safe_member(root, name))
        require(observed[prefix + "/" + name] == fixed, "Input member: " + prefix + "/" + name)


def inspect(args):
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16)
            and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and not sys.flags.optimize, "Fixed CPython 3.12.16, -I -S -B")
    require({p.name for p in HERE.iterdir()} == set(SOURCES) | {"SOURCE_FREEZE.json"}
            and all(p.is_file() and not p.is_symlink() for p in HERE.iterdir()), "Exact source directory")
    freeze = read_json(HERE / "SOURCE_FREEZE.json")
    observed = {"source/" + n: identity(HERE / n) for n in (*SOURCES, "SOURCE_FREEZE.json")}
    require(observed["source/SOURCE_FREEZE.json"]["sha256"] == args.freeze_sha256
            and freeze["schema"] == "hepta.mlmc-stratified.freeze.v1"
            and freeze["sources"] == {n: observed["source/" + n] for n in SOURCES}, "Source freeze")
    pins = read_json(HERE / "INPUT_BINDINGS.json")
    require(pins["schema"] == "hepta.mlmc-stratified.inputs.v1" and pins["plan"] == PLAN
            and set(pins["roots"]) == set(ROOTS), "Fixed input plan")
    for key in ROOTS:
        for name, fixed in pins["roots"][key].items():
            observed[key + "/" + name] = identity(safe_member(getattr(args, key), name))
            require(observed[key + "/" + name] == fixed, "Pinned input: " + key + "/" + name)
    runtime = read_json(args.original_source / "SOURCE_FREEZE.json")["runtime"]
    executable = Path(sys.executable).resolve()
    require(str(executable) == runtime["python"]["resolved"], "Runtime executable path")
    observed["runtime/python"] = identity(executable)
    require(observed["runtime/python"] == {k: runtime["python"][k] for k in ("bytes", "sha256")}, "Python bytes")
    runtime_files = runtime["stdlib_files"] | pins["additional_stdlib_files"]
    require(len(runtime["stdlib_files"]) == 60 and len(runtime_files) == 65, "Declared stdlib scope")
    for name, fixed in runtime_files.items():
        observed["runtime/" + name] = identity(safe_member(Path(runtime["stdlib_root"]), name))
        require(observed["runtime/" + name] == fixed, "Stdlib identity: " + name)
    for key in ("original_run", "cost_run"):
        closed_manifest(getattr(args, key), observed, key)
    closed_manifest(args.original_run / "qualification", observed, "original_inner")
    cost = read_json(args.cost_run / "RESULT.json")
    require(cost["child_output"] == pins["cost_child"], "Fixed saved comparison directory")
    closed_manifest(args.cost_run / pins["cost_child"], observed, "cost_inner")
    prerequisites(args, pins, runtime)
    receipt = read_json(args.publication_receipt)
    observed["publication_receipt"] = identity(args.publication_receipt)
    require(receipt["schema"] == "hepta.mlmc-stratified.publication.v1" and receipt["publication"] == args.publication
            and receipt["remote_content_and_git_blobs_verified"] is True and receipt["science"] == freeze["sources"]
            and receipt["scientific_freeze"] == observed["source/SOURCE_FREEZE.json"], "Actual publication receipt")
    checked = {r["path"]: r for r in receipt["readback_checks"]}
    for name in (*SOURCES, "SOURCE_FREEZE.json"):
        row = checked["research/ndu_completion_20261219/stratified_mlmc_hard_budget_20261221/" + name]
        require(row["status"] == "fulfilled" and row["content_equal"] is True and row["git_blob_equal"] is True,
                "Actual published content and Git blob readback")
    require(receipt["actual_ls_remote"]["exit_code"] == 0
            and receipt["actual_ls_remote"]["head"] == args.publication, "Actual remote ref")
    return observed, pins


def prerequisites(args, pins, runtime):
    original = read_json(args.original_run / "RESULT.json")
    wait = read_json(args.original_run / "CHILD_WAIT.json")
    receipt = read_json(args.original_execution / "ACTUAL_OUTER_BINDING.json")
    tool = read_json(args.original_execution / "EXEC_INITIAL.json")
    require(receipt["publication"] == pins["original_publication"] and receipt["tool_actual_exit_code"] == 0
            and tool["exit_code"] == 0 and tool["chunk_id"] == receipt["tool_chunk_id"], "Original actual tool exit")
    for item in (original, wait):
        require(item["actual_child_exit"] == 0 and item["actual_processes_started"] == 1
                and item["owned_child_wait_complete"] is True and item["timed_out"] is False
                and item["failures"] == [], "Original actual child wait")
    require(original["passed"] is True and original["identity_before"] == original["identity_after"], "Original closure")
    q = read_json(args.original_run / "qualification/RESULT.json")
    parent = read_json(args.original_source / "SOURCE_FREEZE.json")
    require(q["passed"] is True and q["observed_counts"] == PLAN["saved_counts"]
            and q["publication"] == pins["original_publication"]
            and q["source_freeze_sha256"] == pins["original_freeze_sha256"]
            and q["identity_before"] == q["identity_after"] == parent["sources"], "Original science provenance")
    outer = read_json(args.cost_run / "RESULT.json")
    inner = read_json(args.cost_run / pins["cost_child"] / "RESULT.json")
    actual = read_json(args.receipts / "mlmc_saved_cost_actual_execution_20261221.json")
    prior = read_json(args.receipts / "mlmc_saved_cost_publication_20261221.json")
    terminal = actual["tool_result"]
    observed_stdout = json.loads(terminal["output"])
    require(actual["underlying_exit_code"] == terminal["exit_code"] == 0 and terminal["chunk_id"] == "ea9259"
            and observed_stdout["nonce"] == outer["nonce"] and observed_stdout["passed"] is True
            and observed_stdout["actual_child_exit"] == 0, "Saved-cost real external wait receipt")
    require(outer["passed"] is True and outer["actual_child_exit"] == 0 and outer["actual_processes_started"] == 1
            and outer["timed_out"] is False and outer["failures"] == outer["io_failures"] == []
            and outer["final_children"] == {"complete": True, "final_waitid": "ECHILD", "live_polls": 0, "observed": []}
            and outer["kernel_exit_observation"]["si_status"] == 0
            and outer["identity_before"] == outer["identity_after"], "Saved-cost owned closure")
    require(inner["passed"] is True and inner["completed_rows"] == 15 and inner["errors"] == []
            and inner["publication"] == outer["publication"] == prior["publication"] == pins["cost_publication"]
            and inner["source_freeze_sha256"] == pins["cost_freeze_sha256"]
            and inner["identity_before"] == inner["identity_after"], "Saved-cost science closure")
    require(prior["remote_content_and_git_blobs_verified"] is True
            and prior["science"] == read_json(args.cost_source / "SOURCE_FREEZE.json")["sources"]
            and prior["scientific_freeze"] == pins["roots"]["cost_source"]["SOURCE_FREEZE.json"]
            and outer["identity_before"]["inputs"]["run/MANIFEST.json"] == pins["roots"]["original_run"]["MANIFEST.json"]
            and outer["identity_before"]["python"] == {k: runtime["python"][k] for k in ("bytes", "sha256")},
            "Saved-cost source and runtime binding")


def laws(args, pins):
    saved = {k: [json.loads(line) for line in (args.original_run / "qualification" / (k + ".jsonl")).read_text().splitlines()]
             for k in ("cases", "atoms", "checks")}
    require({k: len(v) for k, v in saved.items()} == PLAN["saved_counts"], "All original saved records")
    cases = {c["case"]: c for c in saved["cases"]}
    require(len(cases) == 154 and len({(r["case"], r["check"]) for r in saved["checks"]}) == 835
            and all(r["passed"] is True for r in saved["checks"]), "Original unique cases and saved checks")
    by_case = {}
    for atom in saved["atoms"]:
        require(atom["case"] in cases, "Atom belongs to original case")
        by_case.setdefault(atom["case"], []).append(atom)
    prior_rows = [json.loads(line) for line in (args.cost_run / pins["cost_child"] / "comparisons.jsonl").read_text().splitlines()]
    prior = {(r["profile"], r["p"]): r for r in prior_rows}
    expected = {(profile, p) for profile in PROFILES for p in PARAMETERS}
    require(len(prior_rows) == 15 and set(prior) == expected, "All 15 original comparison laws")
    result, consumed = [], 0
    for profile in PROFILES:
        for parameter in PARAMETERS:
            prefix, old = profile + ":" + parameter, prior[profile, parameter]
            levels = []
            for level, cost in enumerate(COSTS):
                case = cases[prefix + ":level:" + str(level)]
                rows = by_case[case["case"]]
                count, width, bound = (2, 1, 1) if level == 0 else ((cost // 2 + 1) ** 2, 2, cost // 2)
                require(len(rows) == count and len({tuple(r["counts"]) for r in rows}) == count
                        and case["kind"] == "level" and case["level"] == level
                        and case["profile"] == profile and case["p"] == parameter, "Saved level identity")
                mass, mean, second = Q(0), Q(0), Q(0)
                for row in rows:
                    probability, delta = Q(row["probability"]), Q(row["delta"])
                    require(probability > 0 and row["samples"] == cost and row["level"] == level
                            and len(row["counts"]) == width and all(type(k) is int and 0 <= k <= bound for k in row["counts"]),
                            "Saved atom support and cost")
                    require(delta == Q(row["fine"]) - (Q(0) if level == 0 else Q(row["coarse"])), "Saved delta identity")
                    mass += probability; mean += probability * delta; second += probability * delta ** 2
                require(mass == 1 and mean == Q(case["delta_mean"]) and second == Q(case["delta_second_moment"])
                        and second >= mean ** 2, "Saved level mass and moments")
                levels.append({"level": level, "cost": cost, "mean": mean, "second": second, "variance": second - mean ** 2})
                consumed += count
            mu = sum((x["mean"] for x in levels), Q(0))
            fine_mean = sum((Q(r["probability"]) * Q(r["fine"]) for r in rows), Q(0))
            fine_second = sum((Q(r["probability"]) * Q(r["fine"]) ** 2 for r in rows), Q(0))
            cap = cases[prefix + ":cap:4"]
            weights = [Q(w) for w in cap["level_probabilities"]]
            require(weights == [(1 - Q(3, 8)) * Q(3, 8) ** l for l in range(5)], "Fixed level law")
            head = sum(weights, Q(0)); expected_calls = sum((w * c for w, c in zip(weights, COSTS)), Q(0))
            zero_second = sum((x["second"] / w for x, w in zip(levels, weights)), Q(0))
            require(mu == fine_mean == Q(cap["mean"]) == Q(old["finite_target_t4"])
                    and zero_second == Q(cap["second_moment"]) and 0 < head == Q(old["head_mass"]) < 1
                    and Q(cap["tail_probability"]) == 1 - head and Q(cap["tail_output"]) == 0
                    and Q(old["finite_target_bias"]) == Q(cap["bias"]) == mu - Q(old["infinite_target_gradient"])
                    and Q(cap["true_gradient"]) == Q(old["infinite_target_gradient"]), "Common finite t4 and bias")
            for name, second, calls in (("direct_fine", fine_second, Q(16)), ("zero_tail_cap", zero_second, expected_calls),
                                        ("conditioned_cap", head * zero_second, expected_calls / head)):
                m = old["methods"][name]
                require(Q(m["mean"]) == mu and Q(m["second_moment"]) == second and Q(m["variance"]) == second - mu ** 2
                        and Q(m["expected_inner_calls"]) == calls and m["maximum_inner_calls"] == 16, "Original method moments: " + name)
            result.append({"profile": profile, "p": parameter, "levels": levels, "saved_comparison": old})
    require(consumed == PLAN["level_atoms_used"], "1815 saved level atoms; remaining 25 are not new inputs")
    return result


def allocate(family, sink, stats, deadline):
    """One complete exact-cost Bellman table through Bmax; integer ties are fixed."""
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    dp = {0: (Q(0), ())}
    def emit(level, cost, item):
        value, allocation = item
        row = {"profile": family["profile"], "p": family["p"], "level": level, "cost": cost,
               "variance": value, "allocation": allocation,
               "predecessor_cost": cost - COSTS[level] * allocation[-1] if allocation else None}
        raw = (json.dumps(wire(row), sort_keys=True, allow_nan=False) + "\n").encode()
        stats["state_json_bytes"] += len(raw); stats["states"] += 1
        require(stats["state_json_bytes"] <= PLAN["state_json_bytes_limit"], "State-log byte limit")
        sink.write(raw)
    emit(-1, 0, dp[0])
    for level, cost in enumerate(COSTS):
        variance = family["levels"][level]["variance"]
        terms = [None] + [variance / n for n in range(1, BUDGETS[-1] // cost + 1)]
        next_dp = {}
        for old_cost, (old_value, allocation) in sorted(dp.items()):
            for n in range(1, (BUDGETS[-1] - old_cost) // cost + 1):
                stats["transitions"] += 1
                require(stats["transitions"] <= PLAN["transition_limit"], "Transition limit")
                if stats["transitions"] % 4096 == 0:
                    require(time.monotonic() <= deadline, "Fixed analysis deadline")
                total, candidate = old_cost + cost * n, (old_value + terms[n], allocation + (n,))
                if total not in next_dp or candidate < next_dp[total]:
                    next_dp[total] = candidate
        dp = next_dp
        require(set(dp) == set(range((1 << (level + 1)) - 1, BUDGETS[-1] + 1)), "Complete reachable cost states")
        for cost_used, item in sorted(dp.items()):
            emit(level, cost_used, item)
    results = []
    for budget in BUDGETS:
        value, cost, allocation = min((v, c, n) for c, (v, n) in dp.items() if c <= budget)
        variances = [x["variance"] for x in family["levels"]]
        require(all(n >= 1 for n in allocation) and sum(c * n for c, n in zip(COSTS, allocation)) == cost <= budget
                and value == sum((v / n for v, n in zip(variances, allocation)), Q(0)), "DP reconstruction")
        require(value <= variances[0] / (budget - 30) + sum(variances[1:], Q(0)), "Explicit feasible fallback allocation")
        if family["profile"] == "affine":
            require(variances[0] > 0 and variances[1:] == [0] * 4 and allocation == (budget - 30, 1, 1, 1, 1)
                    and value == variances[0] / (budget - 30), "Predeclared affine mandatory-cost negative case")
        results.append({"budget": budget, "allocation": allocation, "variance": value, "cost": cost})
    return results, {"wall_ns_including_state_log": time.perf_counter_ns() - wall,
                     "cpu_ns_including_state_log": time.process_time_ns() - cpu}


def report_row(family, allocation):
    budget, old = allocation["budget"], family["saved_comparison"]
    repeats, bias = budget // 16, Q(old["finite_target_bias"])
    methods = {"stratified_oracle": {"variance": allocation["variance"], "allocation": allocation["allocation"],
                                     "deterministic_calls": allocation["cost"], "worst_case_calls": allocation["cost"],
                                     "expected_calls": Q(allocation["cost"]), "repeats": None}}
    for name in ("direct_fine", "zero_tail_cap", "conditioned_cap"):
        prior = old["methods"][name]
        methods[name] = {"variance": Q(prior["variance"]) / repeats, "allocation": None,
                         "deterministic_calls": 16 * repeats if name == "direct_fine" else None,
                         "worst_case_calls": 16 * repeats, "expected_calls": repeats * Q(prior["expected_inner_calls"]),
                         "repeats": repeats}
    direct = methods["direct_fine"]["variance"]
    for method in methods.values():
        delta = method["variance"] - direct
        require(0 <= method["expected_calls"] <= method["worst_case_calls"] <= budget and method["variance"] >= 0, "Hard budget")
        method.update({"finite_target_mean": Q(old["finite_target_t4"]), "variance_minus_direct": delta,
                       "variance_ratio_to_direct": method["variance"] / direct if direct else None,
                       "ratio_defined": direct != 0, "comparison_to_direct": "lower" if delta < 0 else "higher" if delta > 0 else "equal",
                       "expected_unused_budget": budget - method["expected_calls"], "worst_case_unused_budget": budget - method["worst_case_calls"],
                       "mse_to_infinite_target": method["variance"] + bias ** 2})
    if family["profile"] == "affine":
        require(Q(old["methods"]["direct_fine"]["variance"]) == family["levels"][0]["variance"] / 16
                and methods["stratified_oracle"]["variance"] > direct, "Preserve affine negative result")
    return {"profile": family["profile"], "p": family["p"], "budget": budget,
            "finite_target_t4": Q(old["finite_target_t4"]), "finite_target_bias": bias, "methods": methods}


def main():
    parser = argparse.ArgumentParser()
    for key in (*ROOTS, "output", "publication_receipt"):
        parser.add_argument("--" + key.replace("_", "-"), type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True); parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    require(all(output != getattr(args, k).resolve() and getattr(args, k).resolve() not in output.parents for k in ROOTS)
            and HERE != output and HERE not in output.parents, "Output separate from retained inputs")
    free = os.statvfs(output.parent)
    require(free.f_bavail * free.f_frsize >= PLAN["required_free_bytes"], "256 MiB actual output free-space gate")
    output.mkdir(mode=0o700)
    started = time.monotonic(); deadline = started + PLAN["inner_deadline_seconds"]
    before = None; errors = []; rows = []; timings = []; stats = {"states": 0, "transitions": 0, "state_json_bytes": 0}
    try:
        before, pins = inspect(args)
        families = laws(args, pins)
        save_json(output / "LEVEL_MOMENTS.json", families)
        with (output / "DP_STATES.jsonl.gz").open("xb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0) as sink:
                for family in families:
                    require(time.monotonic() <= deadline, "Fixed analysis deadline")
                    allocations, timing = allocate(family, sink, stats, deadline)
                    rows.extend(report_row(family, item) for item in allocations)
                    timings.append({"profile": family["profile"], "p": family["p"], **timing})
            raw.flush(); os.fsync(raw.fileno())
        require(len(rows) == PLAN["rows"] and stats["states"] == PLAN["dp_states_including_bases"], "Complete fixed analysis")
        save_json(output / "COMPARISONS.json", rows)
        summary = {name: {label: sum(r["methods"][name]["comparison_to_direct"] == label for r in rows)
                         for label in ("lower", "equal", "higher")} for name in rows[0]["methods"]}
        save_json(output / "SUMMARY.json", {"all_rows": 75, "comparisons_to_direct": summary, "timings": timings, **stats})
    except BaseException:
        errors.append(traceback.format_exc())
    after = None
    try:
        after, _ = inspect(args)
        require(before == after and time.monotonic() <= deadline, "Final identity and deadline")
    except BaseException:
        errors.append(traceback.format_exc())
    passed = not errors
    save_json(output / "RESULT.json", {"schema": "hepta.mlmc-stratified.result.v1", "passed": passed,
              "intended_exit_code": 0 if passed else 1, "actual_exit_requires_owned_external_receipt": True,
              "publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
              "errors": errors, "completed_rows": len(rows), "identity_before": before, "identity_after": after,
              "wall_seconds_including_io": time.monotonic() - started, "planning_scope": "DP arithmetic plus full state logging; not estimator latency",
              "new_random_draws": 0, "new_atoms": 0, "model_calls": 0, "training_updates": 0, **stats})
    save_json(output / "MANIFEST.json", {"output_complete": passed, "files": {p.name: identity(p) for p in sorted(output.iterdir())}})
    print(json.dumps({"passed": passed, "rows": len(rows), "states": stats["states"], "transitions": stats["transitions"]}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
