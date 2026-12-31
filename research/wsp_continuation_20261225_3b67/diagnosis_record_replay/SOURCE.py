"""Bounded post-hoc replay of pinned public Diagnosis-to-Repair records.

No target checkpoint is deserialized and no model, editor, training or edit runs.
Fractions describe released counts or decimal fields, not unavailable raw data.
"""
from __future__ import annotations
import argparse
import collections
import csv
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback

METHODS = ["SOURCE", "ASTRA", "ADAM_SINGLE_ROW__budget",
           "ANALYTICAL_LOCALIZED_DAMPED", "CONSTRAINED_ROW_DAMPED"]
COMPARISONS = [(i, 0) for i in range(1, 5)] + [(1, j) for j in range(2, 5)]
MANIFEST_SHA256 = "a2444070fc9789b4543dbb94231c5ba1331bab11c5a428dc4170bc53e5cf77f4"
COUNTS = collections.Counter()


def identity(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_json(path, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    return identity(path)


def fraction(value):
    q = F(value)
    return {"numerator": q.numerator, "denominator": q.denominator,
            "approximate": float(q)}


def mean(values):
    values = list(values)
    assert values
    return sum(values, F(0)) / len(values)


def read_rows(upstream, relative):
    with (upstream / relative).open(newline="") as stream:
        return list(csv.DictReader(stream))


def verify_manifest(upstream, manifest):
    checked = []
    for entry in manifest["files"]:
        rel = Path(entry["path"])
        assert not rel.is_absolute() and ".." not in rel.parts
        p = upstream / rel
        assert not p.is_symlink()
        b = p.read_bytes()
        actual = {"path": rel.as_posix(), "bytes": len(b),
                  "sha256": hashlib.sha256(b).hexdigest(),
                  "git_blob": hashlib.sha1(b"blob " + str(len(b)).encode()
                                            + b"\x00" + b).hexdigest()}
        assert actual == entry, rel
        checked.append(actual)
    assert len(checked) == manifest["count"] == 82
    assert sum(e["bytes"] for e in checked) == manifest["bytes"] == 13082061
    return checked


def child_limit():
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))


def run_child(name, argv, cwd, output, timeout):
    start = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with (output / (name + ".stdout")).open("xb") as stdout, \
            (output / (name + ".stderr")).open("xb") as stderr:
        try:
            p = subprocess.run(argv, cwd=cwd, env=os.environ.copy(),
                               stdin=subprocess.DEVNULL, stdout=stdout,
                               stderr=stderr, timeout=timeout,
                               preexec_fn=child_limit, check=False)
            status = {"returncode": p.returncode, "timed_out": False}
        except subprocess.TimeoutExpired:
            status = {"returncode": None, "timed_out": True}
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"name": name, "argv": argv, **status,
              "wall_seconds": time.perf_counter() - start,
              "child_user_seconds": after.ru_utime - before.ru_utime,
              "child_system_seconds": after.ru_stime - before.ru_stime,
              "stdout": identity(output / (name + ".stdout")),
              "stderr": identity(output / (name + ".stderr"))}
    write_json(output / (name + ".receipt.json"), result)
    COUNTS["original_entry_points_run"] += 1
    return result


def row_summary(rows, gain="deployed_test_gain_pp", accepted="accepted",
                heldout="heldout"):
    observed = [F(r[gain]) for r in rows if r.get(gain, "") != ""]
    known = [r for r in rows if r.get(heldout, "") in ("True", "False")]
    return {"rows": len(rows), "source_sha256_count": len({r["source_sha256"] for r in rows}),
            "accepted": sum(r[accepted] == "True" for r in rows),
            "heldout_recorded_true": sum(r[heldout] == "True" for r in rows),
            "heldout_recorded_false": sum(r[heldout] == "False" for r in rows),
            "heldout_unknown": len(rows) - len(known),
            "gain_observed_count": len(observed),
            "gain_mean_of_observed_published_decimals": fraction(mean(observed)) if observed else None}


def inventory_analysis(upstream):
    sessions = read_rows(upstream, "submission_analysis/inventory.csv")
    candidates = read_rows(upstream, "submission_analysis/candidate_parameters.csv")
    source_rows = {r["session_id"]: r for r in sessions}
    assert len(source_rows) == len(sessions) == 629
    assert all(r["session_id"] in source_rows for r in candidates)
    assert all(r["source_sha256"] == source_rows[r["session_id"]]["source_sha256"] for r in candidates)
    groups = {}
    for key in ("editor", "model", "architecture", "dataset", "deficiency",
                "prompt_disclosure", "editable_parameters", "status", "study",
                "labeled_repair_available", "validation_feedback_visible"):
        levels = collections.defaultdict(list)
        for row in sessions:
            levels[row[key]].append(row)
        groups[key] = {level: row_summary(rows, accepted="accepted_on_validation",
                                         heldout="accepted_and_positive_test_gain_and_retention")
                       for level, rows in sorted(levels.items())}
    tested = 0
    mismatches = []
    for row in sessions:
        flag = row["accepted_and_positive_test_gain_and_retention"]
        needed = (row["candidate_test_gain_pp"], row["candidate_test_worst_class_recall_loss_pp"])
        if flag not in ("True", "False") or any(v == "" for v in needed):
            continue
        expected = row["accepted_on_validation"] == "True" and F(needed[0]) > 0 and F(needed[1]) <= 2
        tested += 1
        if expected != (flag == "True"):
            mismatches.append({"session_id": row["session_id"], "expected": expected, "recorded": flag})
    changed = [r for r in candidates if r["stage"] == "evaluated" and r["category"] != "no change"]
    final = [r for r in candidates if r["stage"] == "final" and r["terminal_status"] == "valid_repair"]
    counts = {"candidate_rows": len(candidates), "changed_evaluated_rows": len(changed),
              "output_only_changed_evaluated_rows": sum(r["category"].startswith("output") for r in changed),
              "accepted_final_rows": len(final),
              "output_only_accepted_final_rows": sum(r["category"].startswith("output") for r in final),
              "evaluated_rows_marked_repeated_in_session": sum(r["stage"] == "evaluated" and r["repeated_in_session"] == "True" for r in candidates),
              "changed_evaluated_distinct_source_candidate_pairs": len({(r["source_sha256"], r["candidate_sha256"]) for r in changed}),
              "changed_evaluated_by_category": dict(collections.Counter(r["category"] for r in changed)),
              "accepted_final_by_category": dict(collections.Counter(r["category"] for r in final))}
    assert (counts["changed_evaluated_rows"], counts["output_only_changed_evaluated_rows"],
            counts["accepted_final_rows"], counts["output_only_accepted_final_rows"]) == (581, 571, 147, 146)
    matched = [r for r in sessions if "matched216" in r["families"].split("|")]
    assert len(matched) == 216 and len({r["source_sha256"] for r in matched}) == 18
    assert set(collections.Counter(r["source_sha256"] for r in matched).values()) == {12}
    additional = read_rows(upstream, "submission_analysis/additional_baselines.csv")
    public_matched = read_rows(upstream, "submission_analysis/matched_comparison.csv")
    reproduced = []
    under = {r["source_sha256"] for r in matched if r["deficiency"].startswith("Target undersampled")}
    assert len(under) == 12
    all_sources = {r["source_sha256"] for r in matched}
    for archived in public_matched:
        sources = all_sources if archived["sample"] == "all 18" else under
        if archived["method"] in {r["editor"] for r in matched}:
            selected = [r for r in matched if r["editor"] == archived["method"] and r["source_sha256"] in sources]
            actual = row_summary(selected, accepted="accepted_on_validation",
                                 heldout="accepted_and_positive_test_gain_and_retention")
        else:
            selected = [r for r in additional if r["method"] == archived["method"]
                        and r["source_sha256"] in sources and "matched" in r["groups"].split("|")]
            actual = row_summary(selected)
        assert actual["rows"] == int(archived["n"])
        assert actual["source_sha256_count"] == int(archived["sources"])
        assert actual["accepted"] == int(archived["accepted"])
        assert actual["heldout_recorded_true"] == int(archived["heldout"])
        q = actual["gain_mean_of_observed_published_decimals"]
        difference = F(q["numerator"], q["denominator"]) - F(archived["gain"])
        reproduced.append({"sample": archived["sample"], "method": archived["method"], **actual,
                           "archived_gain_difference_pp": fraction(difference),
                           "rounded_record_agreement_1e_minus_6_pp": abs(difference) <= F(1, 10**6)})
    return {"overall": row_summary(sessions, accepted="accepted_on_validation",
                                    heldout="accepted_and_positive_test_gain_and_retention"),
            "groups": groups, "parameters": counts,
            "known_candidate_test_flag_checks": tested, "candidate_test_flag_mismatches": mismatches,
            "matched": {"sessions": len(matched), "sources": len(all_sources),
                        "sessions_per_source": 12, "comparisons": reproduced,
                        "unit": "shared source checkpoint; sessions are not independent trained networks"}}


def exact_prediction_analysis(upstream):
    import numpy as np
    plan = json.loads((upstream / "review_followup/manifest.json").read_text())
    archived = read_rows(upstream, "submission_analysis/original_comparison.csv")
    archive = {(r["id"], r["method"]): r for r in archived}
    assert len(archive) == len(archived)
    recalls, cases, groups, datasets = {}, {}, {}, {}
    comparisons = []
    for ds in ("MNIST", "Fashion-MNIST"):
        selected = [c for c in plan["cases"] if c["dataset"] == ds]
        with np.load(upstream / "submission_analysis" / ("paired_predictions_" + ds + ".npz"), allow_pickle=False) as saved:
            assert saved["case_ids"].tolist() == [c["id"] for c in selected]
            assert saved["methods"].tolist() == METHODS
            labels = saved["labels"]
            matrix = saved["correct"]
        assert matrix.dtype == np.bool_ and matrix.shape == (10000, 5 * len(selected))
        assert labels.shape == (10000,) and np.issubdtype(labels.dtype, np.integer)
        assert sorted(np.unique(labels).tolist()) == list(range(10))
        matrix = matrix.reshape(10000, len(selected), 5)
        ns = [int(np.count_nonzero(labels == k)) for k in range(10)]
        assert sum(ns) == 10000 and min(ns) > 0
        sums = [np.count_nonzero(matrix[labels == k], axis=0) for k in range(10)]
        datasets[ds] = {"examples": 10000, "class_counts": ns,
                        "correct_shape": list(matrix.shape), "case_ids": [c["id"] for c in selected]}
        for ci, case in enumerate(selected):
            cid = case["id"]
            rec = [[F(int(sums[k][ci, mi]), ns[k]) for k in range(10)] for mi in range(5)]
            recalls[cid] = rec
            entries = []
            for mi, method in enumerate(METHODS):
                old = archive[(cid, method)]
                assert old["source_sha256"] == case["source_sha256"]
                delta = [100 * (rec[mi][k] - rec[0][k]) for k in range(10)]
                gain, worst, target = mean(delta), -min(delta), delta[case["target"]]
                accepted = old["accepted"] == "True"
                heldout = accepted and gain > 0 and worst <= 2
                differences = {"gain_pp": gain - F(old["deployed_test_acc_gain_pp"]),
                               "worst_class_loss_pp": worst - F(old["deployed_test_worst_loss_pp"]),
                               "target_recall_gain_pp": target - F(old["deployed_test_recall_gain_pp"])}
                comparisons.append({"case": cid, "method": method,
                                    "differences": {k: fraction(v) for k, v in differences.items()},
                                    "all_point_fields_within_1e_minus_9_pp": all(abs(v) <= F(1, 10**9) for v in differences.values()),
                                    "success_flag_comparable": old["positive_and_retained_on_test"] in ("True", "False"),
                                    "success_flag_agrees": (heldout == (old["positive_and_retained_on_test"] == "True"))
                                    if old["positive_and_retained_on_test"] in ("True", "False") else None})
                entries.append({"method": method, "accepted_record": accepted, "heldout_success_recomputed": heldout,
                                "balanced_accuracy": fraction(mean(rec[mi])), "gain_pp": fraction(gain),
                                "worst_class_loss_pp_unclipped": fraction(worst),
                                "target_recall_gain_pp": fraction(target),
                                "recall_counts": [int(sums[k][ci, mi]) for k in range(10)],
                                "recall_deltas_pp": [fraction(v) for v in delta]})
            cases[cid] = {"dataset": ds, "seed": case["seed"], "target": case["target"],
                          "source_sha256": case["source_sha256"], "methods": entries}
            groups[cid] = [cid]
        groups[ds + " pooled"] = [c["id"] for c in selected]
        for target in sorted({c["target"] for c in selected}):
            groups[ds + " target " + str(target)] = [c["id"] for c in selected if c["target"] == target]
    groups["all nine"] = list(cases)
    exact_stats, stats = {}, []
    for group, ids in groups.items():
        for i, j in COMPARISONS:
            delta = [[100 * (recalls[c][i][k] - recalls[c][j][k]) for k in range(10)] for c in ids]
            values = {"balanced_accuracy_difference_pp": mean(mean(row) for row in delta)}
            if group != "all nine" and j == 0:
                values["mean_worst_class_loss_pp"] = mean(-min(row) for row in delta)
                for k in range(10):
                    values[f"recall_{k}_difference_pp"] = mean(row[k] for row in delta)
            for metric, value in values.items():
                key = (group, METHODS[i], METHODS[j], metric)
                exact_stats[key] = value
                stats.append({"group": group, "method": METHODS[i], "reference": METHODS[j],
                              "metric": metric, "n_checkpoints": len(ids), "value": fraction(value)})
    bootstrap = read_rows(upstream, "submission_analysis/paired_bootstrap.csv")
    assert len(bootstrap) == len(exact_stats) == 721
    checks = []
    for row in bootstrap:
        key = tuple(row[k] for k in ("group", "method", "reference", "metric"))
        difference = exact_stats[key] - F(row["estimate"])
        checks.append({"key": list(key), "difference": fraction(difference),
                       "within_1e_minus_9_pp": abs(difference) <= F(1, 10**9)})
    COUNTS["released_boolean_examples_read"] += 20000
    COUNTS["released_checkpoint_method_columns"] += 45
    return {"numpy": np.__version__, "datasets": datasets, "cases": cases,
            "exact_stats": stats, "original_csv_point_checks": comparisons,
            "archived_bootstrap_estimate_checks": checks,
            "all_original_point_fields_agree": all(r["all_point_fields_within_1e_minus_9_pp"] for r in comparisons),
            "all_comparable_success_flags_agree": all(r["success_flag_agrees"] for r in comparisons if r["success_flag_comparable"]),
            "all_721_archived_estimates_agree": all(r["within_1e_minus_9_pp"] for r in checks),
            "uncertainty_scope": "bootstrap conditional on these checkpoints and shared test images; not new-seed, editor-run, or independent-dataset uncertainty"}


def csv_replay_comparison(actual, expected, keys):
    with actual.open(newline="") as stream:
        got_rows = list(csv.DictReader(stream))
    with expected.open(newline="") as stream:
        old_rows = list(csv.DictReader(stream))
    got = {tuple(r[k] for k in keys): r for r in got_rows}
    old = {tuple(r[k] for k in keys): r for r in old_rows}
    assert len(got) == len(got_rows) and len(old) == len(old_rows)
    structural, numeric, max_diff = [], [], F(0)
    if set(got) != set(old):
        structural.append({"missing_keys": [list(k) for k in sorted(set(old) - set(got))],
                           "extra_keys": [list(k) for k in sorted(set(got) - set(old))]})
    for key in sorted(set(got) & set(old)):
        if set(got[key]) != set(old[key]):
            structural.append({"key": list(key), "different_columns": True})
            continue
        for column in old[key]:
            a, b = got[key][column], old[key][column]
            if a == b:
                continue
            try:
                if column == "paired_gains_pp":
                    aa, bb = json.loads(a), json.loads(b)
                    if len(aa) != len(bb):
                        raise ValueError("different arrays")
                    differences = [abs(F(str(x)) - F(str(y))) for x, y in zip(aa, bb)]
                else:
                    differences = [abs(F(a) - F(b))]
                for d in differences:
                    max_diff = max(max_diff, d)
                    if d > F(1, 10**9):
                        numeric.append({"key": list(key), "column": column, "absolute_difference": fraction(d)})
            except (ValueError, TypeError, ZeroDivisionError):
                structural.append({"key": list(key), "column": column, "actual": a, "expected": b})
    return {"actual": identity(actual), "expected": identity(expected),
            "byte_identical": actual.read_bytes() == expected.read_bytes(),
            "actual_rows": len(got_rows), "expected_rows": len(old_rows),
            "max_numeric_absolute_difference": fraction(max_diff),
            "structural_mismatches": structural, "numeric_mismatches_above_1e_minus_9": numeric,
            "all_fields_agree_within_fixed_tolerance": not structural and not numeric}


def transfer_analysis(upstream):
    rows = read_rows(upstream, "submission_analysis/transfer.csv")
    assert len(rows) == 225
    grouped = collections.defaultdict(list)
    for row in rows:
        grouped[(row["method"], row["selection"])].append(row)
    summaries = []
    for (method, selection), part in sorted(grouped.items()):
        summary = row_summary(part)
        assert summary["rows"] == summary["source_sha256_count"] == 15
        targets = collections.defaultdict(list)
        for r in part:
            targets[(r["dataset"], r["target"])].append(r)
        summary.update({"method": method, "selection": selection,
                        "mean_recorded_generation_seconds": fraction(mean(F(r["generation_seconds"]) for r in part)),
                        "max_recorded_class_loss_pp": fraction(max(F(r["deployed_worst_loss_pp"]) for r in part)),
                        "by_target": [{"dataset": ds, "target": target, **row_summary(rr)}
                                      for (ds, target), rr in sorted(targets.items())]})
        summaries.append(summary)
    validation = {(r["method"], r["source_sha256"]): r for r in rows if r["selection"] == "validation"}
    assert len(validation) == 105
    methods = sorted({key[0] for key in validation})
    sources = sorted({key[1] for key in validation})
    assert len(methods) == 7 and len(sources) == 15
    pairs = []
    for method in methods:
        if method == "adam_single_row":
            continue
        delta = []
        for source in sources:
            a, b = validation[(method, source)], validation[("adam_single_row", source)]
            assert (a["id"], a["dataset"], a["seed"], a["target"]) == (b["id"], b["dataset"], b["seed"], b["target"])
            d = F(a["deployed_test_gain_pp"]) - F(b["deployed_test_gain_pp"])
            delta.append((a, d))
        clusters = collections.defaultdict(list)
        for a, d in delta:
            clusters[(a["dataset"], a["seed"])].append(d)
        pairs.append({"method": method, "reference": "adam_single_row", "n_sources": 15,
                      "mean_paired_gain_difference_pp": fraction(mean(d for _, d in delta)),
                      "wins_above_1e_minus_6_pp": sum(d > F(1, 10**6) for _, d in delta),
                      "losses_below_minus_1e_minus_6_pp": sum(d < -F(1, 10**6) for _, d in delta),
                      "ties_within_1e_minus_6_pp": sum(abs(d) <= F(1, 10**6) for _, d in delta),
                      "paired_rows": [{"case": a["id"], "difference_pp": fraction(d)} for a, d in delta],
                      "dataset_seed_cluster_means": [{"dataset": ds, "seed": seed, "n_targets": len(vals),
                                                       "mean_difference_pp": fraction(mean(vals))}
                                                      for (ds, seed), vals in sorted(clusters.items())]})
    return {"scope": "published transfer outcomes only; no fresh checkpoints trained in this replay",
            "rows": len(rows), "sources": len(sources),
            "seeds": sorted({r["seed"] for r in rows}), "summaries": summaries,
            "validation_paired_comparisons": pairs, "inferential_test": None,
            "dependence_note": "15 source cases share dataset/seed initialization groups; descriptive paired differences are not 15 independent replications"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    before_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {allowed[0]})
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (150, 155))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024**2, 32 * 1024**2))
    signal.alarm(180)
    args.output.mkdir(parents=True, exist_ok=False)
    result = {"schema": "hepta.diagnosis-record-replay.v1", "complete": False,
              "runtime": {"python": sys.version, "executable": sys.executable,
                          "platform": platform.platform(), "cpu_affinity": list(os.sched_getaffinity(0))},
              "posthoc": True, "model_runs": 0, "checkpoint_deserializations": 0,
              "new_edits": 0, "backward_steps": 0, "new_editor_sessions": 0,
              "new_holdout_observations": 0}
    try:
        assert identity(args.manifest)["sha256"] == MANIFEST_SHA256
        freeze = json.loads(args.freeze.read_text())
        assert identity(Path(__file__)) == freeze["source"]
        assert identity(args.protocol) == freeze["protocol"]
        assert identity(args.manifest) == freeze["manifest"]
        manifest = json.loads(args.manifest.read_text())
        result["input_manifest"] = identity(args.manifest)
        before = verify_manifest(args.upstream, manifest)
        assert not (args.upstream / "outputs/uncertainty").exists()
        original_counts = run_child("original_reproduce", [sys.executable, "-I", "-S",
                                     str(args.upstream / "scripts/reproduce.py"), "--out",
                                     str(args.output / "original_tables")], args.upstream, args.output, 45)
        result["original_reproduce"] = original_counts
        assert original_counts["returncode"] == 0 and not original_counts["timed_out"]
        result["original_totals"] = json.loads((args.output / "original_tables/totals.json").read_text())
        bootstrap_code = "import sys,runpy;sys.path.insert(0,sys.argv[1]);runpy.run_module('submission_analysis.uncertainty',run_name='__main__')"
        bootstrap = run_child("original_bootstrap", [sys.executable, "-I", "-c", bootstrap_code,
                             str(args.upstream)], args.upstream, args.output, 90)
        result["original_bootstrap"] = bootstrap
        if bootstrap["returncode"] == 0 and not bootstrap["timed_out"]:
            result["bootstrap_csv_comparison"] = csv_replay_comparison(
                args.upstream / "outputs/uncertainty/paired_bootstrap.csv",
                args.upstream / "submission_analysis/paired_bootstrap.csv",
                ("group", "method", "reference", "metric"))
            result["seed_csv_comparison"] = csv_replay_comparison(
                args.upstream / "outputs/uncertainty/paired_seed_statistics.csv",
                args.upstream / "submission_analysis/paired_seed_statistics.csv",
                ("dataset", "target", "method", "reference"))
        inventory = inventory_analysis(args.upstream)
        points = exact_prediction_analysis(args.upstream)
        transfer = transfer_analysis(args.upstream)
        result["inventory"] = inventory
        result["prediction_point_analysis_file"] = write_json(args.output / "EXACT_PREDICTION_POINTS.json", points)
        result["transfer"] = transfer
        result["input_identity_after_unchanged"] = verify_manifest(args.upstream, manifest) == before
        result["complete"] = True
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        after_children = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["operation_counts"] = dict(COUNTS)
        result["wall_seconds_before_result_write"] = time.perf_counter() - start
        result["coordinator_cpu_seconds_before_result_write"] = time.process_time() - cpu
        result["child_cpu_seconds"] = (after_children.ru_utime + after_children.ru_stime
                                        - before_children.ru_utime - before_children.ru_stime)
        result["max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["child_max_rss_kib"] = after_children.ru_maxrss
        result["source"] = identity(Path(__file__))
        result["protocol"] = identity(args.protocol)
        result["freeze"] = identity(args.freeze)
        receipt = write_json(args.output / "RESULT.json", result)
        print(json.dumps({"complete": result["complete"], "result": receipt,
                          "wall_seconds": time.perf_counter() - start,
                          "coordinator_cpu_seconds": time.process_time() - cpu,
                          "child_cpu_seconds": result["child_cpu_seconds"],
                          "operation_counts": dict(COUNTS), "error": result.get("error")}, allow_nan=False))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
