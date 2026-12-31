"""Review a frozen task-edit archive without running trajectories or fitting."""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import zipfile


ARCHIVE_SHA256 = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
PROTOCOL_COMMIT = "cd00163976b05174ff207b935dad3917942df479"
SPLIT_ROWS = {"train": 384, "calibration": 384, "heldout": 1536}
SCENARIOS = ("static_iid", "markov_iid", "forced_iid", "static_long_shift",
             "markov_high_hazard", "double_switch")


def prediction(score):
    return 1 if score > 0 else -1


def review(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("The original frozen result archive is required")
    with zipfile.ZipFile(path) as archive:
        result = json.loads(archive.read("results/RESULTS.json"))
        wrapper = json.loads(archive.read("CLOUD_WRAPPER_RECEIPT.json"))
        manifest = {name: {"bytes": len(archive.read(name)),
                          "sha256": hashlib.sha256(archive.read(name)).hexdigest()}
                    for name in archive.namelist()}
        records = {}
        for split in SPLIT_ROWS:
            content = gzip.decompress(archive.read("results/" + split.upper() + "_EPISODES.jsonl.gz"))
            records[split] = [json.loads(line) for line in content.splitlines()]
    if result["protocol_commit"] != PROTOCOL_COMMIT:
        raise ValueError("Protocol identity changed")
    checks = {"archive_identity": True,
              "wrapper_and_science_source_digests_agree":
                  wrapper["source_sha256"] == result["source_sha256"],
              "row_counts": all(len(records[k]) == n for k, n in SPLIT_ROWS.items())}
    ids = {split: {r["row_id"] for r in rows} for split, rows in records.items()}
    checks["distinct_rows_and_splits"] = (all(len(ids[k]) == len(v) for k, v in records.items())
        and not (ids["train"] & ids["calibration"] or ids["train"] & ids["heldout"]
                 or ids["calibration"] & ids["heldout"]))
    pair_counts, pairs_valid = {}, True
    opposite = str.maketrans("+-", "-+")
    for split, rows in records.items():
        pairs = defaultdict(list)
        for row in rows:
            pairs[(row["scenario"], row["seed"])].append(row)
        pair_counts[split] = len(pairs)
        for pair in pairs.values():
            pair = sorted(pair, key=lambda r: r["mirror"])
            pairs_valid &= (len(pair) == 2 and [r["mirror"] for r in pair] == [-1, 1])
            if len(pair) == 2:
                a, b = pair
                pairs_valid &= (a["label"] == -b["label"]
                    and a["observations"].translate(opposite) == b["observations"]
                    and a["latent_evaluation_path"].translate(opposite) == b["latent_evaluation_path"]
                    and a["distractor_f64le_sha256"] == b["distractor_f64le_sha256"])
    checks["complete_opposite_mirror_pairs"] = bool(pairs_valid)
    grouped = {s: [r for r in records["heldout"] if r["scenario"] == s] for s in SCENARIOS}
    rows_consistent, summary = True, {}
    for scenario, rows in grouped.items():
        published = result["heldout"][scenario]
        methods = sorted(rows[0]["scores"])
        if any(sorted(row["scores"]) != methods for row in rows):
            raise ValueError("Incomplete per-row method scores")
        correct = {name: [prediction(row["scores"][name]) == row["label"] for row in rows]
                   for name in methods}
        pairs = defaultdict(list)
        for index, row in enumerate(rows):
            pairs[row["seed"]].append(index)
        summary[scenario] = {}
        for name in methods:
            baseline = (("ewma_selected" if name.startswith("ewma_") else "hcsn_selected")
                        if "_erase_" in name else
                        ("ewma_fast" if name.startswith("ewma_") else "hcsn_fast"))
            c, b = correct[name], correct[baseline]
            pair_acc = [sum(c[i] for i in pairs[s]) / 2 for s in sorted(pairs)]
            pair_delta = [sum(int(c[i]) - int(b[i]) for i in pairs[s]) / 2 for s in sorted(pairs)]
            q = published[name]
            computed = dict(correct=sum(c), accuracy=sum(c) / len(rows),
                losses=sum(old and not new for old, new in zip(b, c)),
                repairs=sum(new and not old for old, new in zip(b, c)),
                mean_paired_accuracy_change=sum(pair_delta) / len(pairs))
            rows_consistent &= all(q[key] == value for key, value in computed.items())
            rows_consistent &= q["paired_accuracy"] == pair_acc and q["paired_accuracy_change"] == pair_delta
            rows_consistent &= q["comparison_baseline"] == baseline
            radius = math.sqrt(2 * math.log(40) / len(pairs))
            interval = [max(-1., computed["mean_paired_accuracy_change"] - radius),
                        min(1., computed["mean_paired_accuracy_change"] + radius)]
            rows_consistent &= interval == q["distribution_free_95_hoeffding_interval"]
            summary[scenario][name] = dict(**computed, episodes=len(rows),
                independent_pairs=len(pairs), baseline=baseline,
                descriptive_pair_bootstrap_95_interval=q["descriptive_pair_bootstrap_95_interval"],
                distribution_free_95_hoeffding_interval=interval)
    checks["all_heldout_scores_and_pair_arrays_match_published_metrics"] = bool(rows_consistent)
    checks["selected_is_saved_prior_for_every_heldout_row"] = all(
        result["selection"][rep]["selected"] == "prior"
        and row["scores"][rep + "_selected"] == row["scores"][rep + "_prior"]
        for rep in ("hcsn", "ewma") for row in records["heldout"])
    checks["stored_both_erasure_scores_are_zero"] = all(
        row["scores"][rep + "_erase_both"] == 0.
        for rep in ("hcsn", "ewma") for row in records["heldout"])
    checks["reported_core_calls_match_record_counts"] = all(
        result["core_calls"][key] == sum(row["core_calls"] for row in records[split])
        for split, key in (("train", "training"), ("calibration", "calibration"),
                           ("heldout", "heldout_and_erasures")))
    calibration_baselines = {}
    for scenario in SCENARIOS[:3]:
        rows = [r for r in records["calibration"] if r["scenario"] == scenario]
        calibration_baselines[scenario] = {
            name: sum(prediction(r["scores"][name]) == r["label"] for r in rows) / len(rows)
            for name in sorted(rows[0]["scores"])}
    output = dict(schema="hepta.hcsn.task-edit-archived-data-review.v1",
        archive_sha256=ARCHIVE_SHA256, archive_bytes=len(raw), protocol_commit=PROTOCOL_COMMIT,
        execution_id=result["execution_id"], provider=result["provider"],
        scientific_started_at_utc=result["started_at_utc"],
        scientific_seconds=result["runtime_seconds"], wrapper_seconds=wrapper["elapsed_seconds"],
        versions=result["versions"], core_calls=result["core_calls"],
        original_mechanical_checks=result["checks"], archive_review_checks=checks,
        archive_review_pass=all(checks.values()),
        split_episode_counts={k: len(v) for k, v in records.items()},
        split_independent_pair_counts=pair_counts, source_sha256=result["source_sha256"],
        artifacts=manifest, selection={k: result["selection"][k] for k in ("hcsn", "ewma")},
        task_admission=result["task_admission"], calibration_baselines=calibration_baselines,
        fitting=result["fitting"], exact_protection_geometry=result["exact_protection_geometry"],
        heldout=summary,
        review_scope="Post-run audit of the one stored run; no trajectory replay, fit, selection or retuning. Bootstrap intervals are copied from the frozen result; pair arrays and Hoeffding intervals are recomputed.")
    if not output["archive_review_pass"]:
        raise AssertionError(json.dumps(checks))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path,
                        default=Path(__file__).resolve().parent / "results" / "TASK_EDIT_RESULTS.zip")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    text = json.dumps(review(args.archive), indent=2, allow_nan=False) + "\n"
    if args.output is None:
        print(text, end="")
    else:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(text)
