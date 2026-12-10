"""One frozen HCSN V3 batch-one and dyadic aggregation qualification."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import copy
import inspect
import resource
import struct
import subprocess
import sys
import time

from canonical_dyadic import ExactPool, RULE, ZERO, add_row, solve
from replay_repaired_backend import (canonical, decode_tensor, digest, frozen_base,
                                     ieee, modules, read, verify_sources, write)


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def active_head(env, frozen):
    torch = env["torch"]
    with torch.random.fork_rng(devices=[]):
        head = torch.nn.Linear(7, 1, dtype=torch.float64)
    with torch.no_grad():
        for key, p in head.named_parameters():
            p.copy_(env["tensor_restore"](frozen["parameters"]["readout"][key], p.shape))
    return head.requires_grad_(False)


def observer(env, frozen, fixture, epoch, case, ep, directory):
    torch = env["torch"]
    with torch.random.fork_rng(devices=[]):
        flow = env["BatchedFlow"](env["FlowConfig"](**frozen["backend"]["config"]))
    with torch.no_grad():
        for key, p in flow.named_parameters():
            p.copy_(env["tensor_restore"](frozen["parameters"]["flow"][key], p.shape))
    if list(flow.feature_names) != epoch["feature_names"]:
        raise ValueError("feature namespace")
    request = copy.deepcopy(fixture["update_request"])
    request["proposal_id"] = request["scope"]["run_id"] = f"unit-v3-observer-{case}-{ep}"
    request["dataset_digest"], request["dataset_bytes"] = epoch["dataset_sha256"], epoch["dataset_bytes"]
    request["budget"]["maximum_dataset_bytes"] = 65536
    request["budget"]["maximum_steps"] = 2
    request["source_frontier"] = digest(canonical([epoch["digest"], epoch["source_rows"][ep]]))
    binding = dict(fixture["binding"])
    binding.update(request_digest=env["request_digest"](request),
                   base_checkpoint_digest=digest(canonical(frozen["parameters"])),
                   code_digest=epoch["source_manifest_sha256"], dataset_digest=request["dataset_digest"],
                   runtime_digest=digest(canonical(env["runtime"])),
                   learning_rule_digest=digest(env["RULE"]))
    ledger = env["CostLedger"](directory / "observation-cost.jsonl",
                               env["Budget"](wall_seconds=300), binding["request_digest"])
    ridge = struct.unpack(">d", bytes.fromhex(epoch["ridge_bits_hex"]))[0]
    model = env["StreamingRidge"](flow, active_head(env, frozen), batch=1, ridge=ridge,
                                   binding=binding, ledger=ledger)
    write(directory / "OBSERVER.json", {"request": request, "binding": binding,
          "role": "v2 batch-one observer only; no exact statistics in this checkpoint"})
    return model


def measured_observe(model, inputs, dt, targets, boundary):
    # The line numbers refer only to pinned v2 backend 7bbaf5d4....
    # Timestamped intervals include tracing overhead. No numerical function is patched.
    code = inspect.unwrap(type(model).observe).__code__
    marks = {}
    def observe_line(frame, event, arg):
        if event == "line" and frame.f_lineno in (234, 235, 236, 247):
            marks.setdefault(frame.f_lineno, time.perf_counter_ns())
        return observe_line
    def trace(frame, event, arg):
        if event == "call" and frame.f_code is code:
            return observe_line
        return None
    if sys.gettrace() is not None:
        raise RuntimeError("tracing already in use")
    start = time.perf_counter_ns()
    try:
        sys.settrace(trace)
        result = model.observe(inputs, dt=dt, targets=targets, boundary=boundary)
    finally:
        sys.settrace(None)
    elapsed = time.perf_counter_ns() - start
    def interval(i, j):
        return marks[j] - marks[i] if i in marks and j in marks else None
    return result, {"observe_inclusive_ns": elapsed, "flow_step_ns": interval(234, 235),
                    "active_forward_ns": interval(235, 236),
                    "v2_outer_accumulate_and_check_ns": interval(236, 247),
                    "line_marks": marks}


def snapshot(model, path):
    started = time.perf_counter_ns()
    data = model.snapshot()
    elapsed = time.perf_counter_ns() - started
    write(path, data)
    return {"snapshot_bytes": len(data), "snapshot_with_validator_ns": elapsed,
            "snapshot_sha256": digest(data), "statistics_validator_calls": 1,
            "nonempty_statistics_cholesky": int(model.examples > 0)}


def run_case(root, name):
    verify_sources(root)
    env = modules(root)
    torch, rec = env["torch"], env["tensor_record"]
    epoch = read(root / "outputs/EPOCH.json")
    if env["runtime"] != epoch["runtime"] or digest(RULE) != epoch["rule_digest"]:
        raise ValueError("runtime or rule mismatch")
    data, config = read(root / "DATA.json"), read(root / "PROTOCOL.json")
    fixture, frozen = frozen_base(root, env)
    dest = root / "outputs" / name
    dest.mkdir(exist_ok=False)
    rows, episodes, totals = [], [], ZERO
    for ep in config["cases"][name]["episode_indices"]:
        directory = dest / f"trace-{ep}"
        directory.mkdir(exist_ok=False)
        model = observer(env, frozen, fixture, epoch, name, ep, directory)
        snapshots = [snapshot(model, directory / "initial.bin")]
        timers = []
        for step, tick in enumerate(data["ticks"]):
            def singleton(key):
                return decode_tensor(tick[key], torch)[ep:ep + 1].clone()
            inputs, targets, boundary = map(singleton, ("inputs", "targets", "boundary"))
            dt = struct.unpack(">d", bytes.fromhex(tick["dt_bits_hex"]))[0]
            (pred, features), stamps = measured_observe(model, inputs, dt, targets, boundary)
            record = {"row_id": data["row_ids"][ep][step], "episode_id": data["episode_ids"][ep],
                      "step": step, "inputs_bits_hex": ieee(inputs[0], rec),
                      "boundary_bits_hex": ieee(boundary[0], rec), "dt_bits_hex": tick["dt_bits_hex"],
                      "features_bits_hex": ieee(features[0], rec),
                      "targets_bits_hex": ieee(targets[0], rec),
                      "active_prediction_bits_hex": ieee(pred[0], rec)}
            t0 = time.perf_counter_ns()
            totals = add_row(totals, record)
            stamps["dyadic_add_row_ns"] = time.perf_counter_ns() - t0
            rows.append(record)
            timers.append(stamps)
            snapshots.append(snapshot(model, directory / f"observe-{step}.bin"))
            write(directory / f"observe-{step}.json", {"row": record, "timings": stamps,
                  "unused_fp64_gram": rec(model.gram), "unused_fp64_cross": rec(model.cross),
                  "density": rec(model.state.density), "boundary": rec(model.state.boundary),
                  "time_micros": model.state.time_micros})
        episodes.append({"episode_index": ep, "timings": timers, "snapshots": snapshots,
                         "observations": model.observations, "examples": model.examples,
                         "solves": model.solves, "cost": model.ledger.snapshot()})
    ids = [row["row_id"] for row in rows]
    result = solve(env, epoch, dest, name, ids, totals, active_head(env, frozen))
    result.update(rows=rows, episodes=episodes, maximum_rss_kib=peak(), runtime=env["runtime"])
    write(dest / "CASE.json", result)
    verify_sources(root)
    print(name, "complete", len(rows), flush=True)


def sorted_rows(rows):
    return sorted(rows, key=lambda row: (row["step"], row["episode_id"]))


def compare(env, reference, other, tolerance):
    torch, rec = env["torch"], env["tensor_record"]
    def compare_pair(a, b):
        delta = (a - b).abs()
        scale = 1.0 + torch.maximum(a.abs(), b.abs())
        return {"exact_bits_equal": rec(a) == rec(b),
                "max_absolute_difference": float(delta.max()),
                "max_scaled_difference": float((delta / scale).max()),
                "within_preregistered_tolerance": bool((delta <= tolerance * scale).all())}

    def tensors(item):
        rows = sorted_rows(item["rows"])
        if [x["row_id"] for x in rows] != [x["row_id"] for x in sorted_rows(reference["rows"])]:
            raise ValueError("different historical source membership")
        def vector(hexes):
            return torch.tensor([struct.unpack(">d", bytes.fromhex(x))[0] for x in hexes], dtype=torch.float64)
        p = item["candidate"]
        return {"features": vector([v for r in rows for v in r["features_bits_hex"]]),
                "gram": env["tensor_restore"](item["gram"], (8, 8)),
                "cross": env["tensor_restore"](item["cross"], (8, 1)),
                "candidate": vector(p["weights_bits_hex"][0] + p["bias_bits_hex"])}

    a, b = tensors(reference), tensors(other)
    pairs = {k: compare_pair(a[k], b[k]) for k in a}
    return {"comparisons": pairs, "all_exact": all(v["exact_bits_equal"] for v in pairs.values()),
            "passed_1e_10": all(v["within_preregistered_tolerance"] for v in pairs.values())}


def count_cost(cases, merged):
    episodes = [ep for case in cases.values() for ep in case["episodes"]]
    snapshots = [s for episode in episodes for s in episode["snapshots"]]
    ticks = [tick for episode in episodes for tick in episode["timings"]]
    proposals = list(cases.values()) + [merged]
    costs = [case["cost"] for case in proposals] + [ep["cost"] for ep in episodes]
    if any(c["pending"] is not None or c["failures"] or c["wall_overrun_seconds"] for c in costs):
        raise ValueError("unsettled or failed cost ledger")
    counters = {k: sum(c[k] for c in costs) for k in
                ("training_examples", "forward_examples", "encoder_events", "backward_examples", "proposals")}
    n = sum(ep["observations"] for ep in episodes)
    if n != 8 or n != len(ticks) or sum(ep["solves"] for ep in episodes) != 0 or counters != {
            "training_examples": 8, "forward_examples": 8, "encoder_events": 8,
            "backward_examples": 0, "proposals": 4}:
        raise ValueError("cost counter mismatch")
    times = {}
    for key in ("observe_inclusive_ns", "flow_step_ns", "active_forward_ns",
                "v2_outer_accumulate_and_check_ns", "dyadic_add_row_ns"):
        times[key] = sum(t[key] for t in ticks) if all(t[key] is not None for t in ticks) else None
    for key in ("validate_statistics_ns", "round_once_ns", "propose_method_ns"):
        times[key] = sum(case[key] for case in proposals)
    times["snapshots_including_statistics_validation_ns"] = sum(s["snapshot_with_validator_ns"] for s in snapshots)
    return {"journal_counters": counters, "v2_observe_calls": n, "v2_flow_step_calls": n,
            "v2_active_prediction_calls": n, "v2_unused_outer_gram_plus_cross_calls": n * 2,
            "v2_unused_outer_element_products": n * 72, "v2_observer_proposal_calls": 0,
            "v2_observer_snapshots": len(snapshots),
            "v2_snapshot_validator_calls": sum(s["statistics_validator_calls"] for s in snapshots),
            "v2_snapshot_nonempty_cholesky_calls": sum(s["nonempty_statistics_cholesky"] for s in snapshots),
            "v2_snapshot_bytes": sum(s["snapshot_bytes"] for s in snapshots),
            "v3_dyadic_rows": len(ticks), "v3_exact_products_and_adds_each": 44 * n,
            "v3_exact_merge_adds_including_zero": 44 * 2, "v3_moment_binary64_conversions": 44 * len(proposals),
            "v3_unmodified_validator_calls_with_cholesky": len(proposals),
            "v3_method_proposals_including_merge": sum(case["proposal_calls"] for case in proposals),
            "v3_merged_method_proposals": merged["proposal_calls"],
            "v3_exact_wire_bytes": {p["name"]: len(canonical(p["exact"])) for p in proposals},
            "timings_summed_across_processes_nested_not_additive": times}


def main(root):
    t0 = time.perf_counter_ns()
    m = verify_sources(root)
    env = modules(root)
    fixture, frozen = frozen_base(root, env)
    data, config = read(root / "DATA.json"), read(root / "PROTOCOL.json")
    out = root / "outputs"
    out.mkdir(exist_ok=False)
    if digest(RULE) != config["rule_digest"] or config["diagnostic_tolerance"] != 1e-10:
        raise ValueError("rule or gate")
    epoch = {"source_manifest_sha256": digest(canonical(m)), "runtime": env["runtime"],
             "frozen_parameters": frozen["parameters"], "flow_config": frozen["backend"]["config"],
             "observation_law": "LegacyStepInitialActiveRisk", "feature_names": config["feature_names"],
             "target_contract": "original-unit-fixture-absolute-scalar-target",
             "loss": "sum_squared_error", "ridge_bits_hex": config["ridge_bits_hex"],
             "penalty": "diag(I_features,0_bias)", "mask": ["readout.bias", "readout.weight"],
             "reset": "fresh-config-initial-state-per-episode", "batch": 1,
             "source_rows": data["row_ids"], "dataset_sha256": digest((root / "DATA.json").read_bytes()),
             "dataset_bytes": (root / "DATA.json").stat().st_size,
             "merge_order": ["episode-0", "episode-1"], "source_authentication_claimed": False,
             "rule_digest": digest(RULE), "observer_rule_digest": digest(env["RULE"]),
             "implementation_profile": "canonical-singleton-exact-moments-v3"}
    epoch["digest"] = digest(canonical(epoch))
    write(out / "EPOCH.json", epoch)
    def launch(name):
        start = time.perf_counter_ns()
        with (out / (name + ".stdout")).open("xb") as stdout, (out / (name + ".stderr")).open("xb") as stderr:
            child = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--root", str(root),
                                     "--case", name], stdout=stdout, stderr=stderr, check=False, timeout=110)
        result = {"name": name, "exit_code": child.returncode, "start_ns": start,
                  "end_ns": time.perf_counter_ns()}
        write(out / (name + ".process.json"), result)
        return result

    baseline = launch("baseline")
    with ThreadPoolExecutor(max_workers=2) as pool:
        children = list(pool.map(launch, epoch["merge_order"]))
    if any(x["exit_code"] for x in [baseline] + children):
        raise RuntimeError("v3 child failed; do not retry")

    cases = {key: read(out / key / "CASE.json") for key in config["cases"]}
    if any(case["epoch_digest"] != epoch["digest"] for case in cases.values()):
        raise ValueError("case epoch")
    baseline_case = cases["baseline"]
    pool = ExactPool(epoch, data)
    t_merge = time.perf_counter_ns()
    for name in epoch["merge_order"]:
        pool.merge(cases[name])
    merge_ns = time.perf_counter_ns() - t_merge
    if pool.seen != {row for ids in data["row_ids"] for row in ids}:
        raise ValueError("incomplete")
    alternative = {k: v for k, v in epoch.items() if k != "digest"}
    alternative["batch"] = 2
    rejections = []
    for reason, attempt in [
        ("duplicate source row", {**cases["episode-0"], "name": "different-delivery"}),
        ("epoch mismatch", {**cases["episode-1"], "epoch_digest": digest(canonical(alternative))}),
    ]:
        before = pool.state_digest()
        try:
            pool.merge(attempt)
        except ValueError as err:
            after = pool.state_digest()
            if str(err) != reason or before != after:
                raise RuntimeError("incorrect rejection") from err
            rejections.append({"reason": reason, "before": before, "after": after,
                               "attempt_name": attempt["name"], "epoch_digest": attempt["epoch_digest"]})
        else:
            raise RuntimeError("invalid shard accepted")
    merged = solve(env, epoch, out, "merged", sorted(pool.seen), pool.exact, active_head(env, frozen))
    merged.update(rows=sorted_rows([r for name in pool.accepted for r in cases[name]["rows"]]),
                  merge_ns=merge_ns, rejections=rejections, accepted=pool.accepted)
    write(out / "MERGED.json", merged)
    proposals = {name: case["candidate"] for name, case in {**cases, "merged": merged}.items()}
    for fname, case in [("FLOAT64_CASES.json", baseline_case), ("FLOAT64_PARTITION_CASES.json", merged)]:
        write(out / fname, {"schema": "hepta-streaming-ridge-fp64-cases-v1", "unit_fixture_only": True,
              "feature_names": epoch["feature_names"], "ridge_bits_hex": epoch["ridge_bits_hex"],
              "rows": sorted_rows(case["rows"]), "proposals": proposals, "new_task_episodes": 0,
              "source_authentication_claimed": False})

    historical = root / "historical_v2"
    old_batch2 = read(historical / "baseline/CASE.json")
    old_batch1 = read(historical / "MERGED.json")
    old_batch1.update(rows=read(historical / "FLOAT64_PARTITION_CASES.json")["rows"])
    cohort = {}
    for key, case in [("v3_baseline_v3_merged", merged), ("v3_baseline_v2_batch2", old_batch2),
                      ("v3_baseline_v2_batch1_merged", old_batch1)]:
        cohort[key] = compare(env, baseline_case, case, config["diagnostic_tolerance"])
    comparison = cohort["v3_baseline_v3_merged"]
    comparison["full_rows_bits_equal"] = sorted_rows(baseline_case["rows"]) == merged["rows"]
    comparison["exact_dyadics_equal"] = baseline_case["exact"] == merged["exact"]
    state_matches = []
    for ep in (0, 1):
        for tick in (0, 1):
            suffix = f"trace-{ep}/observe-{tick}.json"
            a, b = read(out / "baseline" / suffix), read(out / f"episode-{ep}" / suffix)
            keys = ["density", "boundary", "time_micros", "unused_fp64_gram", "unused_fp64_cross"]
            state_matches.append({"episode": ep, "step": tick, "equal": all(a[key] == b[key] for key in keys)})
    passed = all([comparison["passed_1e_10"], comparison["all_exact"], comparison["full_rows_bits_equal"],
                  comparison["exact_dyadics_equal"], all(r["equal"] for r in state_matches)])
    costs = count_cost(cases, merged)
    verify_sources(root)
    overlap = min(child["end_ns"] for child in children) - max(child["start_ns"] for child in children)
    result = {"schema": "hepta.hcsn-batch-one-dyadic-result.v3", "v3_gate_passed": passed,
              "comparisons": cohort, "observer_state_checks": state_matches, "costs": costs,
              "v2_result_unchanged": read(historical / "RESULT.json")["passed"],
              "v2_epoch": read(historical / "EPOCH.json")["digest"], "epoch": epoch["digest"],
              "v2_runtime": read(historical / "EPOCH.json")["runtime"], "runtime": env["runtime"],
              "elapsed_ns": time.perf_counter_ns() - t0, "processes": [baseline] + children,
              "subprocess_envelope_overlap_ns": max(0, overlap), "maximum_parent_rss_kib": peak(),
              "maximum_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
              "new_task_episodes": 0, "new_unique_unit_rows": 0, "replayed_existing_unit_rows": 4,
              "unit_fixture_only": True, "source_authentication_claimed": False,
              "production_adoption_claimed": False, "cross_host_distributed_execution_claimed": False,
              "v3_persistent_owner_state_claimed": False}
    write(out / "RESULT.json", result)
    print("v3", passed, "v2", result["v2_result_unchanged"], flush=True)
    if not passed:
        raise RuntimeError("v3 gate failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--case", choices=["baseline", "episode-0", "episode-1"])
    args = parser.parse_args()
    if args.case:
        run_case(args.root, args.case)
    else:
        main(args.root)
