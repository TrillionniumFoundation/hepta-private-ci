"""Bind a saved-only recheck to the immutable failed job, complete output and both publications."""
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def publication(boot, package, freeze_sha, receipt_path, receipt_sha):
    boot.need(boot.identity(package / "SOURCE_FREEZE.json")["sha256"] == freeze_sha,
              "new_checker_freeze_sha")
    freeze = read(package / "SOURCE_FREEZE.json")
    actual = boot.inventory(package)
    boot.need(freeze["schema"] == "hepta.saved-refold.source-freeze.v1"
              and freeze["root"] == str(package)
              and actual == freeze["files"] | {"SOURCE_FREEZE.json": boot.identity(package / "SOURCE_FREEZE.json")},
              "new_checker_complete_source")
    boot.need(boot.identity(receipt_path)["sha256"] == receipt_sha, "new_checker_publication_receipt")
    receipt = read(receipt_path)
    commit = receipt["commit"]
    boot.need(receipt["schema"] == "hepta.saved-refold.publication.v1"
              and len(commit) == 40 and all(c in "0123456789abcdef" for c in commit)
              and receipt["files"] == actual and receipt["source_freeze_sha256"] == freeze_sha
              and receipt["all_content_and_blob_equal"] is True
              and receipt["actual_ref"]["exit_code"] == 0
              and receipt["actual_ref"]["observed_commit"] == commit, "actual_new_checker_publication")
    return actual, dict(commit=commit, receipt=boot.identity(receipt_path))


def terminal(boot, path, sha, wanted, parent, inventory):
    boot.need(boot.identity(path)["sha256"] == sha and path.stat().st_size <= 2 << 20,
              "complete_original_terminal_receipt_identity")
    receipt = read(path)
    boot.need(receipt["schema"] == "hepta.saved-refold.original-terminal.v1", "original_terminal_schema")
    request, start, status, logs = [receipt[k] for k in ("request", "start", "status", "read")]
    job = start["job"]
    boot.need(request["host"] == job["host"] == "rog"
              and request["idempotency_key"] == job["idempotency_key"] == wanted["idempotency_key"]
              and job["id"] == status["job_id"] == logs["job_id"] == wanted["job_id"]
              and job["request_digest"] == wanted["request_digest"]
              and status["state"] == "failed" and status["exit_code"] == wanted["exit_code"] == 1
              and status["automatic_retry"] is status["cancelled"] is status["timed_out"] is False
              and all(status[k] is True for k in
                      ("output_complete", "output_durable", "terminal_publication_confirmed")),
              "actual_original_failed_H_identity")
    for stream, size in (("stdout", wanted["stdout_bytes"]), ("stderr", wanted["stderr_bytes"])):
        row = logs[stream]
        boot.need(row["offset"] == 0 and row["size"] == row["next_offset"] == size and row["eof"] is True
                  and len(row["text"].encode()) == size
                  and bytes.fromhex(row["bytes_hex"]) == row["text"].encode()
                  and status["log_bytes"][stream] == dict(seen=size, stored=size)
                  and status["log_errors"][stream] is None and status["log_truncated"][stream] is False
                  and status["log_synced"][stream] is True, "complete_original_H_stream:" + stream)
    summary = json.loads(logs["stdout"]["text"])
    boot.need(summary["passed"] is False and summary["actual_child_exit"] == 0
              and summary["timed_out"] is False and summary["output_complete"] is True
              and summary["first_error"] == parent["first_error"]
              and summary["proposal_acceptance"] is None and summary["actual_registered_work"] is None
              and summary["closed_artifacts"]["files"] == len(inventory)
              and summary["closed_artifacts"]["bytes"] == sum(v["bytes"] for v in inventory.values()),
              "original_H_stdout_binds_failed_parent_and_complete_inventory")
    return dict(identity=boot.identity(path), job_id=wanted["job_id"], exit_code=1,
                original_run_passed=False, closed_artifacts=summary["closed_artifacts"])


def original(boot, plan, terminal_path, terminal_sha):
    fixed = plan["original"]
    root, output = Path(fixed["root"]), Path(fixed["output"])
    source, source_identity = boot.frozen(root, fixed["freeze_sha256"], fixed["publication"],
                                          Path(fixed["receipt"]), fixed["receipt_sha256"])
    boot.need(boot.identity(output / "MANIFEST.json") == fixed["outer_manifest"],
              "original_outer_manifest_identity")
    inventory = boot.inventory(output)
    boot.need(inventory == read(output / "MANIFEST.json") | {"MANIFEST.json": fixed["outer_manifest"]}
              and len(inventory) == fixed["outer_files"]
              and sum(v["bytes"] for v in inventory.values()) == fixed["outer_bytes"]
              and max(v["bytes"] for v in inventory.values()) <= 1 << 27,
              "complete_original_outer_bytes")
    for entry in fixed["identities"].values():
        boot.need(boot.identity(Path(entry["path"])) == {k: entry[k] for k in ("bytes", "sha256")},
                  "fixed_original_result_identity")
    boot.need(boot.identity(output / "CHILD_REQUEST.json") == fixed["child_request"],
              "fixed_original_child_request")
    parent, child, driver = [read(output / relative) for relative in
                            ("RESULT.json", "science/RESULT.json", "science/DRIVER_RESULT.json")]
    boot.need(parent["passed"] is False and parent["actual_child_exit"] == 0
              and parent["timed_out"] is False and parent["output_complete"] is True
              and parent["automatic_retry"] is False and not parent["io_errors"]
              and parent["identity_before"] is not None and parent["identity_before"] == parent["identity_after"]
              and len(parent["errors"]) == 1 and parent["first_error"] == parent["errors"][0]
              and parent["errors"][0].endswith("ValueError: full_actual_saved_work_refold\n")
              and parent["descendant_cleanup"]["complete"] is True
              and parent["descendant_cleanup"]["final_waitid"] == "ECHILD"
              and parent["descendant_cleanup"]["observed"] == [], "only_original_aggregate_rejection")
    bound_terminal = terminal(boot, terminal_path, terminal_sha, fixed["h"], parent, inventory)
    science = {name[8:]: value for name, value in inventory.items() if name.startswith("science/")}
    boot.need(set(inventory) == {"science/" + name for name in science} | {
              "CHILD_REQUEST.json", "events.jsonl", "stdout.bin", "stderr.bin", "RESULT.json", "MANIFEST.json"},
              "closed_outer_inventory")
    costs = dict(collector_closed_artifacts=bound_terminal["closed_artifacts"],
        collector_before_final_artifacts={k: parent[k] for k in
            ("before_final_artifacts_wall_ns", "before_final_artifacts_cpu_ns")},
        science_before_final_result={k: child[k] for k in ("elapsed_before_result_ns", "cpu_before_result_ns")},
        driver_before_final_artifacts={k: driver[k] for k in
            ("before_final_artifacts_wall_ns", "before_final_artifacts_cpu_ns")},
        trials=[{k: trial[k] for k in ("seed", "k", "wall_before_trial_result_ns", "cpu_before_trial_result_ns")}
                for trial in child["trials"]])
    return dict(root=root, output=output, source=source, source_identity=source_identity,
        inventory=inventory, science= science, parent=parent, child=child, driver=driver,
        terminal=bound_terminal, costs=costs)
