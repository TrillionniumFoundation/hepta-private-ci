#!/usr/bin/env python3
"""Existing provider execution metadata only. Never export logs or task text.

Controlled capacity runs are measured executions, not natural RSI task data.
This file is separate from every frozen HCSN model, runner and dataset.
"""
import collections
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def seconds(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() if value else None


def main(destination):
    root = Path("/home/alex/.local/state/hepta-actions-capacity")
    rels = [
        "runner500-20261018-crosspool/api-jobs-39097682108.json",
        "runner500-20261018-crosspool/api-jobs-39097684819.json",
        "runner500-20261018-run39135901235/jobs-first-page.json",
        "runner500-20261018-run39135901235/jobs-followup.json",
        "runner500-20261018-run39135901235/jobs-run-39135802830-followup.json",
        "runner500-20261018-run39135901235/jobs-run-39135901235-followup.json",
        "full-500-20261017/A250.json", "full-500-20261017/B250.json",
    ]
    groups, sources = collections.defaultdict(list), []
    for i, rel in enumerate(rels):
        path = root / rel
        data = path.read_bytes()
        obj = json.loads(data)
        sources.append({"source_id": i, "path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "raw_rows": len(obj["jobs"]), "snapshot_observed_at": obj.get("observed_at")})
        for job in obj["jobs"]:
            row = {k: job.get(k) for k in ["id", "run_id", "run_attempt", "status", "conclusion", "created_at", "started_at", "completed_at", "labels", "head_sha"]}
            row["source_id"] = i
            groups[(row["run_id"], row["run_attempt"], row["id"])].append(row)
    records = []
    for identity, snapshots in sorted(groups.items()):
        row = max(snapshots, key=lambda x: (x["status"] == "completed", seconds(x["completed_at"]) or -1, x["source_id"]))
        created, started, ended = [seconds(row[k]) for k in ["created_at", "started_at", "completed_at"]]
        executed = row["status"] == "completed" and row["conclusion"] not in (None, "skipped")
        valid = executed and all(x is not None for x in [created, started, ended]) and created <= started <= ended
        records.append({
            "source_kind": "observed_github_capacity_benchmark_execution",
            "task_inputs_scope": "controlled_capacity_test_not_natural_user_task",
            "source_event_id": digest(["github-job", *identity]),
            "source_group_id": digest(["github-run", row["run_id"], row["run_attempt"]]),
            "duplicate_snapshots_in_group": len(snapshots),
            "source_file_ids": sorted({x["source_id"] for x in snapshots}),
            "event_time": row["created_at"], "label_event_time": row["completed_at"],
            "label_snapshot_observed_time": None,
            "input": {"event_kind": "workflow_job_created", "requested_runner_labels": row["labels"]},
            "labels": {"provider_status": row["status"], "provider_conclusion": row["conclusion"], "queue_seconds": started - created if valid else None, "execution_seconds": ended - started if valid else None},
            "label_masks": {"queue_seconds": valid, "execution_seconds": valid, "task_utility": False, "counterfactual_routing": False},
            "family_alignment": ["PRED", "VERIFY"], "role_alignment": ["Predictor", "Evaluator"],
            "scope_note": "Provider execution receipt; skipped/pending is not failed execution or zero reward",
            "_run": (row["run_id"], row["run_attempt"]), "_created": created, "_head_sha": row["head_sha"],
        })
    runs = sorted({r["_run"] for r in records}, key=lambda k: min(r["_created"] for r in records if r["_run"] == k))
    assert len(runs) == 6, "Review split before changing the source set"
    assignment = {run: ("train" if i < 4 else "development" if i == 4 else "retrospective_test") for i, run in enumerate(runs)}
    code_groups = collections.defaultdict(set)
    intervals = {}
    for run in runs:
        rows = [r for r in records if r["_run"] == run]
        intervals[digest(["github-run", *run])] = {"split": assignment[run], "created_min": min(r["event_time"] for r in rows), "terminal_max": max((r["label_event_time"] for r in rows if r["label_event_time"]), default=None)}
    for row in records:
        row["split"] = assignment[row.pop("_run")]
        code_groups[row.pop("_head_sha")].add(row["split"])
        row.pop("_created")
    # Purge a label if its completion was not yet available when a later split
    # begins. Pending/skipped records remain masked and are never zero rewards.
    starts = {s: min(seconds(r["event_time"]) for r in records if r["split"] == s) for s in ["development", "retrospective_test"]}
    for row in records:
        boundary = starts.get("development" if row["split"] == "train" else "retrospective_test" if row["split"] == "development" else "none")
        if boundary is not None and row["label_masks"]["execution_seconds"] and seconds(row["label_event_time"]) >= boundary:
            row["split"] = "purged_future_label_interval"
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / "hepta_actions_capacity_metadata_v1.jsonl"
    content = "".join(json.dumps(r, sort_keys=True, allow_nan=False) + "\n" for r in records).encode()
    if target.exists() and target.read_bytes() != content:
        raise RuntimeError("Existing output has different bytes")
    target.write_bytes(content)
    manifest = {
        "schema_version": 1, "source_host": "pocket4", "sources": sources,
        "dataset_path": str(target), "dataset_bytes": len(content), "dataset_sha256": hashlib.sha256(content).hexdigest(),
        "exporter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "raw_rows": sum(x["raw_rows"] for x in sources), "unique_job_run_attempt_groups": len(groups),
        "duplicate_snapshot_rows": sum(len(x) - 1 for x in groups.values()),
        "run_groups": len(runs), "chronological_run_group_split": [4, 1, 1], "run_intervals": intervals,
        "cross_split_job_or_run_overlap": 0,
        "shared_source_code_hash_groups_across_splits": sum(len(s) > 1 for s in code_groups.values()),
        "split_counts": dict(collections.Counter(r["split"] for r in records)),
        "active_latency_labels_by_split": {s: sum(r["split"] == s and r["label_masks"]["execution_seconds"] for r in records) for s in ["train", "development", "retrospective_test", "purged_future_label_interval"]},
        "provider_status_counts": dict(collections.Counter(r["labels"]["provider_status"] for r in records)),
        "provider_conclusion_counts": dict(collections.Counter(str(r["labels"]["provider_conclusion"]) for r in records)),
        "task_utility_labels": 0, "counterfactual_policy_labels": 0,
        "history_scope": "retrospective existing capacity-test execution; not prospective holdout",
        "private_contents_exported": False, "frozen_hcsn_campaign_modified": False,
        "excluded_fields": ["job names", "workflow names", "step content", "logs", "arguments", "response bodies", "runner account/name", "raw job/run identifiers"],
        "scope_limitations": ["Controlled capacity workloads, not natural user tasks", "Most snapshot acquisition timestamps absent; terminal-event time differs from source-observation time", "Only six runs; repeated workflow code across splits is reported", "Only cost/elapsed-time labels, not utility or optimal routing", "Existing status snapshots lack complete observation-action-outcome context"],
    }
    mpath = destination / "hepta_actions_capacity_metadata_v1.manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"manifest_path": str(mpath), **manifest}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
