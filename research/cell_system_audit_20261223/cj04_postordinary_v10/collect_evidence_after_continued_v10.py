#!/usr/bin/env python3
"""Read-only collection of exact stage bytes; never run Cargo, an oracle or native code."""
from confirmed_continued_ordinary_v10 import confirmed_ordinary

import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import tarfile

from validation_common_v3 import (check, dump, execute, pin, read_json, rel, require, save, snapshot)

MAX_FILE = 64 * 1024**2
MAX_TOTAL = 512 * 1024**2
MAX_FILES = 8192


def collect(folder, request, source, env):
    root, evidence = Path(request["task_root"]), Path(request["evidence"])
    authority = read_json(folder / "ROOT_GO.json")
    mode = authority.get("collection_mode")
    require(mode in ("complete", "partial") and authority.get("all_execution_jobs_terminal") is True,
            "collection requires a separately recorded terminal-execution/collection GO")
    delivery = root / "delivery-v10"
    require(not delivery.exists(), "one create-only collection")
    delivery.mkdir()
    states = {}
    for stage, directory in (("prepare", "prepare"), ("ordinary", "ordinary-v9-full"),
                             ("native", "native"), ("finalize", "finalize")):
        path = evidence / directory / "RESULT.json"
        states[stage] = read_json(path) if path.exists() else None
    if mode == "complete":
        confirmed_ordinary(folder, request)
        require(all(v and v["status"] == "PASS" for v in states.values()), "incomplete original stages")
        require(all(v["composition_manifest"] == request["composition_manifest"]
                    for v in states.values()), "stage composition differs")
        final_root = evidence / "finalize"
        final_manifest = read_json(final_root / "FINAL_SOURCE_MANIFEST.json")
        require(final_manifest["composition_manifest"] == request["composition_manifest"] and
                final_manifest["no_tests_after_fix_fmt"] is True, "final-source identity differs")
        for name, expected in final_manifest["final"].items():
            check(final_root / "FINAL_SOURCE" / rel(name), expected)
            check(Path(request["checkout"]) / rel(name), expected)
        current = snapshot(Path(request["checkout"]), final_manifest["final"])
        previous = read_json(final_root / "FINAL_INVENTORY.json")
        require(current == previous, "post-format source changed")
        dump(folder / "FINAL_COLLECTION_SOURCE_GUARD.json", {
            "entries_sha256": current["entries_sha256"], "files": current["materialized_files"]})
    static = {}
    for name, expected in request["runners"].items():
        check(root / rel(name), expected)
        static[name] = expected
    check(request["static_protocol"]["path"], request["static_protocol"])
    check(Path(request["composition"]) / "SOURCE_MANIFEST.json", request["composition_manifest"])
    for item in request["retained_static_inputs"]:
        check(item["path"], item)
    check(request["published_cancelled_archive"]["path"], request["published_cancelled_archive"])
    for item in request["native_artifacts"].values():
        check(item["path"], item)
    check(request["cli_prerequisite"]["path"], request["cli_prerequisite"])

    originals, omitted = {}, []
    total = 0

    def add(path, name):
        nonlocal total
        path = Path(path)
        name = rel(name)
        require(name not in originals, "duplicate collection member")
        identity = pin(path)
        require(identity["bytes"] <= MAX_FILE, "original exceeds per-file collection bound; retain in place")
        total += identity["bytes"]
        require(total <= MAX_TOTAL and len(originals) < MAX_FILES,
                "original evidence exceeds declared collection bound; retain in place")
        originals[name] = (path, identity)

    def tree(path, prefix):
        path = Path(path)
        if not path.exists():
            return
        require(path.is_dir() and not path.is_symlink(), "unexpected evidence directory")
        for child in sorted(path.rglob("*")):
            relative = child.relative_to(path).as_posix()
            if any(p.startswith(".hepta-lock-") for p in child.relative_to(path).parts):
                omitted.append({"path": str(child), "reason": "h transport write lock, not scientific input"})
                continue
            st = child.lstat()
            if stat.S_ISDIR(st.st_mode):
                require(not child.is_symlink(), "evidence directory symlink")
            elif stat.S_ISREG(st.st_mode):
                add(child, prefix + "/" + relative)
            elif stat.S_ISSOCK(st.st_mode):
                omitted.append({"path": str(child), "reason": "socket metadata only",
                                "mode": st.st_mode, "bytes": st.st_size})
            else:
                raise RuntimeError("unexpected evidence file kind: " + str(child))

    # All previous failures and original raw streams remain in these immutable
    # roots. The current collection intent/GO is retained, but its later RESULT
    # is an outer receipt and cannot recursively be a member of its own archive.
    tree(evidence, "evidence")
    prior_counts = {}
    priors = request["prior_preparation_failures"]
    require([old["revision"] for old in priors] == [3, 4], "fixed two failed preparation attempts")
    for prior in priors:
        revision = prior["revision"]
        old_root = Path(prior["path"])
        require(old_root == root / ("evidence-v" + str(revision)) / "prepare" and
                old_root != evidence / "prepare", "wrong failed preparation root")
        check(prior["inventory"]["path"], prior["inventory"])
        old_inventory = read_json(prior["inventory"]["path"])
        old_result = read_json(old_root / "RESULT.json")
        require(old_result["status"] == "FAIL", "original failure must remain a failure")
        if revision == 3:
            old_command = read_json(old_root / "fetch-published-r1.COMMAND.json")
            require(old_command["exit_code"] == 128 and old_command["completion"] == "confirmed",
                    "original V3 fetch failure")
        else:
            old_command = read_json(old_root / "checkout-parent.COMMAND.json")
            require(old_command["exit_code"] == 0 and old_command["completion"] == "confirmed" and
                    "unexpected dirty path" in old_result["error"],
                    "V4 checkout command returned zero but source snapshot rejected missing blobs")
        prefix = "prior-attempt-v" + str(revision) + "/prepare"
        tree(old_root, prefix)
        archived_old = {name[len(prefix) + 1:]: identity for name, (_, identity) in originals.items()
                        if name.startswith(prefix + "/")}
        require(archived_old == old_inventory["files"],
                "old failure evidence changed or was incompletely collected")
        prior_counts[str(revision)] = len(archived_old)
    # Includes the original failed export checker and its decoded-size correction.
    # The 58 MB overbroad source pack stays pinned on Pocket; it is not a result
    # of the CJ04 scientific program. The exact minimum pack is retained here.
    tree(root / "SOURCE_BLOB_INPUTS_V6", "source-blob-export-v6")
    # Both actual cancellations remain failures, including their task-local
    # runtime records, complete raw streams and later read-only diagnoses.
    for revision in (5, 6):
        tree(root / ("ORDINARY_CANCEL_DIAGNOSIS_V" + str(revision)),
             "cancelled-ordinary-v" + str(revision))
    tree(root / "ORDINARY_FULL_CANCEL_DIAGNOSIS_V7", "cancelled-full-v7")
    # Retain the prior V8 review originals and both versioned postordinary plans.
    tree(root / "POSTORDINARY_V8", "postordinary-static-v8")
    tree(root / "POSTORDINARY_V10", "postordinary-static-v10")
    proposal = root / "FULL_CONTINUATION_V9"
    for path in sorted(proposal.iterdir()):
        if path.is_file() and not path.is_symlink() and path.suffix in {".json", ".md", ".py", ".diff"}:
            if not path.name.startswith(".hepta-lock-"):
                add(path, "full-continuation-v9/" + path.name)
    check(request["retained_full_cancelled_archive"]["path"], request["retained_full_cancelled_archive"])
    phase_root = root / "ORDINARY_PHASED_V7"
    require(phase_root.is_dir() and not phase_root.is_symlink(), "original phase evidence root")
    for path in sorted(phase_root.iterdir()):
        if path.is_file() and not path.is_symlink() and path.suffix in {".json", ".md", ".py", ".diff"}:
            if path.name.startswith(".hepta-lock-"):
                continue
            add(path, "ordinary-phased-v7/" + path.name)
    # New successful stage terminals are selected by this collection GO,
    # checked against their original task-owned runtime request, then retained.
    terminal_jobs = authority.get("terminal_jobs", [])
    if mode == "complete":
        require({x["stage"] for x in terminal_jobs} == {
            "ordinary-v7-worker", "ordinary-v7-agentd", "ordinary-v9-full", "native", "finalize"
        } and len(terminal_jobs) == 5, "complete collection needs all five original terminals")
    seen_jobs = set()
    for selected in terminal_jobs:
        job = selected["job_id"]
        require(isinstance(job, str) and len(job) >= 10 and
                all(c in "0123456789abcdef-" for c in job) and job not in seen_jobs,
                "invalid or reused task runtime identity")
        seen_jobs.add(job)
        jobdir = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs") / job
        records = {}
        for name in ("request.json", "started.json", "exit.json", "exit.witness.json"):
            item = selected["runtime"][name]
            require(item["path"] == str(jobdir / name), "wrong terminal original path")
            check(item["path"], item)
            records[name] = read_json(item["path"])
        stage = selected["stage"]
        require(stage in {"ordinary-v7-worker", "ordinary-v7-agentd", "ordinary-v9-full",
                          "native", "finalize"}, "unreviewed stage label")
        stage_path = evidence / stage / "RESULT.json"
        require(selected["result"]["path"] == str(stage_path), "wrong stage result path")
        check(stage_path, selected["result"])
        stage_result = read_json(stage_path)
        require(stage_result["stage"] == stage and
                stage_result["composition_manifest"] == request["composition_manifest"],
                "runtime stage/result composition differs")
        runtime, started = records["request.json"], records["started.json"]
        if stage.startswith("ordinary-"):
            expected_request = (request["completed_ordinary_request"] if stage == "ordinary-v9-full"
                                else request["ordinary_origin_request"])
            require(runtime["args"] == stage_result["actual_argv"] and
                    started["invocation_id"] == stage_result["invocation_id"] and
                    stage_result["request_sha256"] == expected_request["sha256"],
                    "ordinary runtime was mislabeled")
        else:
            intent = read_json(stage_path.parent / "STAGE_INTENT.json")
            script = {"native": "run_native_after_continued_v10.py",
                      "finalize": "run_finalize_after_continued_v10.py"}[stage]
            expected_args = [str(root / script), "--request", request["postordinary_request_path"],
                             "--request-sha256", stage_result["request_sha256"], "--go",
                             intent["root_go"]["path"], "--go-sha256", intent["root_go"]["sha256"]]
            require(runtime["args"] == expected_args and
                    stage_result["request_sha256"] == pin(folder / "EXECUTION_REQUEST.json")["sha256"],
                    "postordinary runtime/result binding differs")
        terminal, witness = records["exit.json"], records["exit.witness.json"]
        require(runtime["cwd"] == str(root) and runtime["executable"] == "/usr/bin/python3" and
                runtime["args"] and Path(runtime["args"][0]).parent == root and
                all(x["job_id"] == job and x["launch_nonce"] == runtime["launch_nonce"]
                    for x in records.values()) and
                witness["exit_sha256"] == selected["runtime"]["exit.json"]["sha256"] and
                runtime["request_digest"] == selected["runtime_request_digest"],
                "terminal is not this task's original invocation")
        require(terminal["output_complete"] is True and terminal["output_durable"] is True,
                "terminal output is not complete/durable")
        if mode == "complete":
            require(stage_result["status"] == "PASS" and terminal["exit_code"] == 0 and
                    terminal["cancelled"] is False and terminal["timed_out"] is False,
                    "not a completed successful phase")
        tree(jobdir, "successful-stage-runtime/" + selected["stage"] + "/" + job)
    tree(request["native_root"], "native-original")
    tree(Path(request["composition"]), "final-r1-composition")
    for name in sorted(request["runners"]):
        add(root / name, "runners/" + name)
    for path in sorted(root.iterdir()):
        if path.is_file() and not path.is_symlink() and path.suffix in {".json", ".md", ".py", ".diff", ".patch"}:
            if path.name.startswith(".hepta-lock-"):
                omitted.append({"path": str(path), "reason": "h transport write lock"})
                continue
            add(path, "task-root/" + path.name)
    for index, item in enumerate(request["retained_static_inputs"]):
        add(item["path"], "pinned-originals/" + str(index).zfill(2) + "-" + Path(item["path"]).name)
    for kind, item in request["native_artifacts"].items():
        add(item["path"], "native-inputs/" + kind + "-" + Path(item["path"]).name)
    manifest = {"schema": "hepta.cj04-sequence.retained-raw.v10", "collection_mode": mode,
        "parent": source["parent"], "tree": source["tree"],
        "composition_manifest": request["composition_manifest"],
        "members": {name: identity for name, (_, identity) in sorted(originals.items())},
        "files": len(originals), "bytes": total, "metadata_only": omitted,
        "original_cli_not_copied": request["cli_prerequisite"],
        "native_call_count_is_not_inferred_from_packaging": True,
        "collection_result_is_an_outer_receipt": True,
        "prior_confirmed_prepare_failures": priors,
        "large_source_pack_retained_in_place": request["large_source_pack_retained_in_place"]}
    manifest_bytes = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    save(delivery / "ARCHIVE_MANIFEST.json", manifest_bytes)
    archive = delivery / "ORIGINAL_EVIDENCE_V10.tar.gz"
    with archive.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w|", format=tarfile.PAX_FORMAT) as output:
                def put(name, data):
                    entry = tarfile.TarInfo(name)
                    entry.size, entry.mode, entry.mtime = len(data), 0o600, 0
                    output.addfile(entry, io.BytesIO(data))
                put("ARCHIVE_MANIFEST.json", manifest_bytes)
                for name, (path, identity) in sorted(originals.items()):
                    data = path.read_bytes()
                    require(len(data) == identity["bytes"] and
                            hashlib.sha256(data).hexdigest() == identity["sha256"],
                            "original changed during collection")
                    put(name, data)
    # Re-read the finished archive, not just the input list. This is artifact
    # verification only and cannot count as a second numerical qualification.
    with tarfile.open(archive, "r:gz") as packed:
        members = packed.getmembers()
        require(len(members) == len(originals) + 1 and
                len({m.name for m in members}) == len(members), "archive member roster")
        for member in members:
            require(member.isfile(), "non-regular archive member")
            data = packed.extractfile(member).read()
            expected = ({"bytes": len(manifest_bytes), "sha256": hashlib.sha256(manifest_bytes).hexdigest()}
                        if member.name == "ARCHIVE_MANIFEST.json" else originals[member.name][1])
            require(len(data) == expected["bytes"] and
                    hashlib.sha256(data).hexdigest() == expected["sha256"], "archive member differs")
    for path, identity in originals.values():
        check(path, identity)
    parts = []
    with archive.open("rb") as stream:
        offset = 0
        while block := stream.read(512 * 1024):
            path = delivery / ("ORIGINAL_EVIDENCE_V10.part" + str(len(parts)).zfill(3) + ".bin")
            identity = save(path, block)
            parts.append({"path": path.name, "offset": offset, **identity,
                "git_blob": hashlib.sha1(b"blob " + str(len(block)).encode() + b"\0" + block).hexdigest()})
            offset += len(block)
    archive_pin = pin(archive)
    require(offset == archive_pin["bytes"], "part offsets")
    h = hashlib.sha256()
    for part in parts:
        block = (delivery / part["path"]).read_bytes()
        require(len(block) == part["bytes"] and hashlib.sha256(block).hexdigest() == part["sha256"],
                "part differs")
        h.update(block)
    require(h.hexdigest() == archive_pin["sha256"], "part concatenation differs")
    dump(delivery / "PARTS.json", {"archive": archive_pin, "parts": parts,
         "encoding": "unmodified contiguous original gzip bytes", "reconstructed_sha256": h.hexdigest()})
    summary = {"status": "COLLECTED_COMPLETE_PENDING_INDEPENDENT_REVIEW" if mode == "complete" else
               "COLLECTED_PARTIAL_NO_COMPLETION_INFERENCE",
        "archive": {"path": str(archive), **archive_pin},
        "members": len(originals) + 1, "retained_logical_bytes": total,
        "stages": {k: v.get("status") if v else None for k, v in states.items()},
        "composition_manifest": request["composition_manifest"],
        "actual_new_tests_by_collector": 0, "actual_new_native_by_collector": 0,
        "unknown_outcomes_remain_unknown": True,
        "prior_prepare_fetch_exit": 128, "prior_prepare_outer_exit": 1,
        "prior_ordinary_job": request["prior_ordinary"]["job_id"],
        "prior_ordinary_exit": -15, "ordinary_qualification_is_segmented": True,
        "prior_cancelled_ordinary_jobs": [x["job_id"] for x in request["phased_ordinary"]["cancelled_attempts"]] +
            [read_json(request["completed_ordinary_request"]["path"])["full_continuation"]["cancelled_full"]["job_id"]],
        "cancelled_v7_full_result_absent": not (evidence / "ordinary-v7-full/RESULT.json").exists(),
        "third_cancelled_full_charged_by_original_continuous_session": True,
        "all_new_stage_terminals": terminal_jobs,
        "published_v7_cancellation_archive_retained_not_recursively_duplicated": request["published_cancelled_archive"],
        "retained_full_cancellation_proposal_archive_not_recursively_duplicated": request["retained_full_cancelled_archive"],
        "original_ordinary_result_absent": not (evidence / "ordinary/RESULT.json").exists(),
        "prior_failed_preparation_archived_files": prior_counts,
        "prior_v4_checkout_exit": 0, "prior_v4_prepare_outer_exit": 1,
        "final_source_requires_independent_review": True,
        "parts_manifest": pin(delivery / "PARTS.json")}
    dump(delivery / "DELIVERY.json", summary)
    return summary


if __name__ == "__main__":
    execute("collect", collect)
