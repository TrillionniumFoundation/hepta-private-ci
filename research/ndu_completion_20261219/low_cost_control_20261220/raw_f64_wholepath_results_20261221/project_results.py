"""Publish saved wholepath metadata; stdlib only, no inference or trace replay."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

CONFIGS = ("static_T", "legacy_F64_softmax", "F64_direct_logits", "guarded_NumPy", "guarded_HIA_fused")
SEEDS = (1103, 2207, 3301)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def identity(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def matrix(totals):
    return {a: {b: dict(wall_change_percent=100 * (totals[a]["wall_ns"] / totals[b]["wall_ns"] - 1),
        cpu_change_percent=100 * (totals[a]["cpu_ns"] / totals[b]["cpu_ns"] - 1),
        baseline_over_candidate_wall=totals[b]["wall_ns"] / totals[a]["wall_ns"])
        for b in CONFIGS if a != b} for a in CONFIGS}


def run(args):
    root, output = Path(args.metadata), Path(args.output)
    check(identity(root / "MANIFEST.json")["sha256"] == args.metadata_sha256, "Sealed input metadata")
    table = read(root / "MANIFEST.json")["files"]
    check({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
          == set(table) | {"MANIFEST.json"}, "Exact metadata members")
    for name, expected in table.items():
        relative = Path(name)
        check(not relative.is_absolute() and ".." not in relative.parts, "Relative member")
        check(not (root / relative).is_symlink() and identity(root / relative) == expected, name)
    outer, driver = read(root / "run/RESULT.json"), read(root / "run/inner/RESULT.json")
    terminal_raw = read(root / "execution/TOOL_TERMINAL.json")
    terminal = json.loads(next(x["text"] for x in terminal_raw["content"] if x["type"] == "text"))
    check(terminal_raw.get("isError") is not True and terminal["state"] == "succeeded"
          and terminal["exit_code"] == 0 and terminal["output_complete"] and terminal["output_durable"]
          and terminal["terminal_publication_confirmed"], "Original durable H terminal")
    frozen = read(root / "publication/SOURCE_FREEZE.json")["identities"]
    check(len(frozen) == 509 and outer["identity_before"] == outer["identity_after"]
          == driver["identity_before"] == driver["identity_after"] == frozen, "Four full identity maps")
    check(outer["passed"] and outer["actual_popen_wait_return"] == 0 and driver["passed"]
          and outer["exit_code"] == driver["exit_code"] == 0, "Saved actual successful run")
    check(driver["actual_counts"] == dict(completed_workers=75, completed_groups=15, formal_paths=286725,
          warmup_paths=2400, returned_paths=289125, trace_rows=578250), "Full fixed counts")
    rows, groups = [], []
    totals = {name: dict(wall_ns=0, cpu_ns=0, macs=0) for name in CONFIGS}
    routes, modes, calls = ({name: {} for name in CONFIGS} for _ in range(3))
    for item in driver["workers"]:
        obs, name = item["observations"], item["config"]
        check(name == CONFIGS[(item["position"] + item["round"] + SEEDS.index(item["seed"])) % 5], "Latin order")
        check(item["owned_exit_code"] == 0 and item["owned_output_complete"], "Actual worker closure")
        sums = dict(wall_ns=obs["formal_window_wall_ns"]["sum"], cpu_ns=obs["formal_window_cpu_ns"]["sum"],
                    macs=obs["actual_formal_macs"])
        check(obs["formal_window_wall_ns"]["count"] == obs["formal_window_cpu_ns"]["count"] == 3823, "All windows")
        for key, value in sums.items():
            totals[name][key] += value
        for source, destination in (("natural_routes", routes), ("natural_decision_modes", modes),
                                     ("actual_formal_calls", calls)):
            for key, value in obs[source].items():
                destination[name][key] = destination[name].get(key, 0) + value
        rows.append(dict(round=item["round"], seed=item["seed"], position=item["position"], config=name,
            formal_paths=3823, warmup_paths=32, formal_sums=sums, observations=obs,
            stage_driver_load_before=item["load_before"], stage_driver_load_after=item["load_after"],
            verified_common_cgroup_limits=driver["observed_environment_contract"]["cgroup_limits"],
            owned_manifest=item["owned_manifest"], owned_exit_code=0, owned_output_complete=True))
    check(len(rows) == 75 and totals == driver["formal_totals"], "All worker totals")
    for saved in driver["groups"]:
        stem = f"inner/comparisons/round_{saved['round']}_seed_{saved['seed']}"
        path = root / "run" / stem / "RESULT.json"
        check(identity(path) == saved["result"], "Original group identity")
        group = read(path)
        matching = [r for r in rows if (r["round"], r["seed"]) == (saved["round"], saved["seed"])]
        check(group["passed"] and group["exit_code"] == 0 and len(matching) == 5
              and {r["config"]: r["formal_sums"] for r in matching} == group["formal_sums"], "All group sums")
        groups.append(dict(round=saved["round"], seed=saved["seed"], original_result=identity(path),
            original_manifest=saved["manifest"], counts=group["counts"], formal_sums=group["formal_sums"],
            all_ordered_comparisons=matrix(group["formal_sums"]), primary_aggregate_ratios=group["primary_aggregate_ratios"],
            secondary_behavior_differences=group["secondary_behavior_differences"],
            worker_process_peak_rss_kib={r["config"]: r["observations"]["process_scope_peak_rss_kib"] for r in matching},
            verified_common_cgroup_limits=driver["observed_environment_contract"]["cgroup_limits"], passed=True))
    check(len(groups) == 15, "All groups retained")
    summary = dict(schema="hepta.raw96.wholepath.public-results.v1",
        publication=driver["source_publication"], source_freeze_sha256=driver["source_freeze_sha256"],
        actual_counts=driver["actual_counts"], comparison_counts=driver["comparison_counts"],
        primary_mismatches=driver["comparison_counts"].get("primary_mismatches", 0),
        repeatability_mismatches=driver["comparison_counts"].get("repeatability_mismatches", 0),
        formal_totals=totals, all_ordered_comparisons=matrix(totals),
        primary_pooled_ratios=driver["primary_pooled_ratios"], formal_routes=routes,
        formal_decision_modes=modes, actual_formal_calls=calls,
        environment_contract=driver["observed_environment_contract"],
        whole_outer_seconds=outer["elapsed_seconds"], whole_driver_seconds=driver["elapsed_seconds"],
        actual_popen_wait_return=outer["actual_popen_wait_return"], descendant_cleanup=outer["descendant_cleanup"],
        actual_h_terminal={key: terminal[key] for key in
            ("state", "exit_code", "output_complete", "output_durable", "terminal_publication_confirmed", "timed_out")},
        all_observed_groups_retained=True, independent_new_samples=False, unique_input_rows=3823,
        formal_request_identities=57345, round_repetitions=5, parameter_updates=0, targets_read=False,
        uninstrumented_production_latency_claimed=False,
        natural_fallback_observed=any(key != "integer_strict" for key in modes["guarded_HIA_fused"]),
        source_summary_projection_only=True, full_trace_reparsed_by_this_projector=False,
        scope=["All path windows include checks, full hex records and Python dictionaries.",
               "Nested backend/fallback clocks are already included in path clocks.",
               "RSS is the child process high-water value including imports/setup/all paths, in Linux KiB.",
               "Stage load snapshots come from the parent driver; common cgroup limits were checked against both worker environments.",
               "Latency, MAC and native-call totals here explicitly cover formal paths; 2400 warmups are separate real paths.",
               "The reused 3823 inputs and five rounds are not independent new samples; no bootstrap or CI.",
               "No global absence of unrelated concurrent work is proved."])
    output.mkdir(parents=True, exist_ok=False)
    for name, value in (("RESULTS.json", summary), ("WORKERS_75.json", rows), ("GROUPS_15.json", groups)):
        write(output / name, value)
    with (output / "WORKERS_75.csv").open("x", newline="", encoding="utf-8") as stream:
        fields = ("round", "seed", "position", "config", "wall_ns", "cpu_ns", "macs", "peak_rss_kib", "native_calls")
        writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader()
        for row in rows:
            writer.writerow({**{key: row[key] for key in fields[:4]}, **row["formal_sums"],
                "peak_rss_kib": row["observations"]["process_scope_peak_rss_kib"],
                "native_calls": row["observations"]["actual_formal_calls"].get("native_calls", 0)})
    for source, target in (("run/MANIFEST.json", "RAW_MANIFEST.original.json"),
                           ("run/inner/MANIFEST.json", "DRIVER_MANIFEST.original.json")):
        with (output / target).open("xb") as stream:
            stream.write((root / source).read_bytes())
    write(output / "PROVENANCE.json", dict(schema="hepta.raw96.wholepath.projection-provenance.v1",
        projector=identity(Path(__file__)), metadata_manifest=identity(root / "MANIFEST.json"),
        original_outer_result=identity(root / "run/RESULT.json"),
        original_driver_result=identity(root / "run/inner/RESULT.json"),
        scientific_execution=False, native_calls=False, model_imports=False, trace_replay=False,
        private_runtime_nonce_and_absolute_locations_omitted=True))
    files = {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()}
    write(output / "MANIFEST.json", dict(schema="hepta.raw96.wholepath.public-projection.v1", files=files))
    print(json.dumps(dict(passed=True, workers=len(rows), groups=len(groups), files=len(files),
                         manifest=identity(output / "MANIFEST.json")), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata", required=True)
    parser.add_argument("--metadata-sha256", required=True)
    parser.add_argument("--output", required=True)
    run(parser.parse_args())
