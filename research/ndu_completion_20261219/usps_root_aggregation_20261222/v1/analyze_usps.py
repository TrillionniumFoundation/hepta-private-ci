"""All 2007 fixed USPS contexts: aggregate saved CE intervals, without re-running any model."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

ROWS, SEEDS, ROLES = 2007, (7103, 8207, 9301), ("baseline", "candidate")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_regular_source")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "single_link_source")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")),
         "stable_regular_source")
    return dict(bytes=after.st_size, sha256=digest.hexdigest())


def load_module(name, path, expected):
    need(identity(path) == expected and name not in sys.modules, "fixed_reference_before_import")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def analyze(common, m, binding, output):
    need(binding["schema"] == "hepta.usps.root-mixture-binding.v1" and binding["rows"] == ROWS
         and binding["seeds"] == list(SEEDS) and binding["eta"] == 5, "fixed_2007_profile")
    actual = binding["producer_actual"]
    need(actual["H_job_id"] == "1a2a491e5af-d253-1595b" and actual["H_exit_code"] == 0
         and actual["child_exit_code"] == 0 and all(actual[k] is True for k in
             ("passed", "output_complete", "output_durable", "terminal_publication_confirmed")),
         "actual_original_producer_completion")
    base, deadline = Path(binding["outer_root"]), time.monotonic() + 180
    names = {"RESULT.json", "science/RESULT.json", "science/DRIVER_RESULT.json", "science/INPUT_ORDER.json"}
    for seed in SEEDS:
        names.update("science/" + str(seed) + "/" + name for name in
                     ("SUMMARY.json", "ROLE_OBSERVATIONS.json", "CE_INTERVALS.jsonl.gz"))
    need(len(names) == 13 and set(binding["files"]) == names, "exact_closed_input_set")

    def snapshot():
        result = {}
        for name in sorted(names):
            need(time.monotonic() < deadline, "bounded_aggregation")
            result[name] = identity(base / name)
            need(result[name] == binding["files"][name], "fixed_result_bytes:" + name)
        return result

    before = snapshot()
    outer, science, driver = (common.read(base / name) for name in
                              ("RESULT.json", "science/RESULT.json", "science/DRIVER_RESULT.json"))
    need(outer["passed"] is True and outer["output_complete"] is True
         and outer["actual_child_exit"] == 0 and outer["timed_out"] is False
         and science["passed"] is True and driver["passed"] is True, "closed_scientific_result")
    ids = common.read(base / "science/INPUT_ORDER.json")["ids"]
    need(ids == list(range(3000000, 3000000 + ROWS)), "all_2007_original_test_ids")
    summaries, expanded, context_files = {}, {}, []
    for seed in SEEDS:
        name = "science/" + str(seed) + "/CE_INTERVALS.jsonl.gz"
        values, gains, contexts, total_bytes = {role: [] for role in ROLES}, [], [], 0
        with gzip.open(base / name, "rb") as stream:
            for index in range(ROWS):
                need(time.monotonic() < deadline, "bounded_aggregation")
                raw = stream.readline(4097)
                total_bytes += len(raw)
                need(raw.endswith(b"\n") and len(raw) <= 4096 and total_bytes <= 16 * 1024 * 1024,
                     "bounded_complete_ce_stream")
                row = json.loads(raw)
                need(row["seed"] == seed and row["input_index"] == index and row["identifier"] == ids[index]
                     and row["risk_parameter"] == 5, "fixed_conditional_interval_identity")
                pair = {role: common.stored(m, row[role + "_CE"]) for role in ROLES}
                gain = pair["candidate"] - pair["baseline"]
                need(row["conditional_CE_gain"] == gain.record(), "unchanged_original_pair")
                gains.append(gain)
                for role in ROLES:
                    values[role].append(pair[role])
                contexts.append(dict(seed=seed, index=index, identifier=ids[index],
                                     **{role: value.record() for role, value in pair.items()}))
            need(stream.read(1) == b"", "exact_2007_rows")
        expanded[name] = total_bytes
        summary, roles = (common.read(base / "science" / str(seed) / name) for name in
                          ("SUMMARY.json", "ROLE_OBSERVATIONS.json"))
        conditional = m.total(gains).over(ROWS)
        need(summary["rows"] == ROWS and summary["input_ids"] == ids
             and summary["mean_conditional_CE_gain"] == conditional.record(), "original_conditional_gate_unchanged")
        need(roles["original_identity"] == roles["current_identity"] and roles["fit_calls"] == 0,
             "fixed_candidate_and_original_restoration")
        roots = {role: common.root(m, values[role]) for role in ROLES}
        root_gain = roots["candidate"] - roots["baseline"]
        envelope = m.Interval(min(value.lo for value in gains), max(value.hi for value in gains))
        tightened = m.Interval(max(root_gain.lo, envelope.lo), min(root_gain.hi, envelope.hi))
        means = {role: m.total(values[role]).over(ROWS) for role in ROLES}
        need(all(roots[role].lo <= means[role].hi for role in ROLES), "jensen_compatibility")
        accepted = summary["accepted_for_fixed_usps_domain"]
        need(type(accepted) is bool, "preserved_primary_acceptance")
        summaries[str(seed)] = dict(rows=ROWS, root_CE={k: v.record() for k, v in roots.items()},
            mean_conditional_CE={k: v.record() for k, v in means.items()},
            mean_conditional_gain=conditional.record(), raw_root_gain=root_gain.record(),
            pointwise_gain_envelope=envelope.record(), tightened_root_gain=tightened.record(),
            root_strict_increase=tightened.lo > 0, root_strict_decrease=tightened.hi < 0,
            original_three_gate_acceptance=accepted, original_acceptance_checks=summary["independent_acceptance_checks"],
            original_gates_and_root_strict_increase=accepted and tightened.lo > 0,
            original_negative_counts=summary["negative_counts"], candidate_full_identity=roles["candidate_identity"],
            original_full_identity=roles["original_identity"], production_adopted=False)
        context_name = "CONTEXT_CE_" + str(seed) + ".json"
        common.save(output / context_name, contexts)
        context_files.append(context_name)
    after = snapshot()
    need(before == after and m.COUNTS["exp_interval_calls"] == 12042
         and m.COUNTS["CE_interval_calls"] == 6, "complete_6021_pair_aggregation")
    return dict(summaries=summaries, input_before=before, input_after=after,
                contexts=6021, context_files=context_files, stream_uncompressed_bytes=expanded,
                counts=dict(m.COUNTS), model_calls=0, fits=0, qplus_compilations=0,
                new_leaf_scores=0, original_conditional_acceptance_unchanged=True,
                context_law="uniform over all 2007 fixed USPS test rows before input revelation",
                population_improvement_proven=False)


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "binding", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("source-manifest-sha256", "binding-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = dict(schema="hepta.usps.root-mixture-result.v1", passed=False, errors=[])
    args.output.mkdir(exist_ok=False)
    common, source_before = None, {}
    try:
        need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.flags.optimize == 0, "isolated_standard_library_only")
        manifest_path = args.root / "SOURCE_MANIFEST.json"
        manifest_pin = identity(manifest_path)
        need(manifest_pin["sha256"] == args.source_manifest_sha256, "frozen_source_manifest")
        manifest = json.loads(manifest_path.read_bytes())
        need(set(manifest["files"]) == {"analyze_usps.py", "references/aggregate.py",
             "references/interval_math.py", "PROTOCOL_ZH.md"}, "complete_source_set")
        for name, expected in manifest["files"].items():
            source_before[name] = identity(args.root / name)
            need(source_before[name] == expected, "frozen_source:" + name)
        common = load_module("usps_root_common", args.root / "references/aggregate.py",
                             manifest["files"]["references/aggregate.py"])
        m = common.reference(args.root / "references/interval_math.py")
        binding_pin = identity(args.binding)
        need(binding_pin["sha256"] == args.binding_sha256, "frozen_producer_binding")
        result["analysis"] = analyze(common, m, common.read(args.binding), args.output)
        need(identity(args.binding) == binding_pin and identity(manifest_path) == manifest_pin
             and all(identity(args.root / name) == pin for name, pin in source_before.items()),
             "all_source_and_binding_bytes_unchanged")
        result.update(passed=True, source_manifest=manifest_pin, source_files=source_before, binding=binding_pin)
    except BaseException:
        result["errors"].append(traceback.format_exc())
    result.update(wall_before_seal_ns=time.perf_counter_ns() - started,
                  cpu_before_seal_ns=time.process_time_ns() - cpu,
                  scope="Saved actual CE5 intervals only; no new model, selection, training or population guarantee.")
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 2 * 1024 * 1024, "bounded_final_result")
    with (args.output / "RESULT.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    inventory = {path.name: identity(path) for path in sorted(args.output.iterdir())}
    with (args.output / "MANIFEST.json").open("x") as stream:
        json.dump(inventory, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(dict(passed=result["passed"], errors=result["errors"])), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
