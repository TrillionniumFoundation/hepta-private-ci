"""V2 future terminal collection; static draft, no science or subprocess calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
import collection_index_v2 as original
import collection_archive_v2 as packing
import summarize_originals_v4 as reporting

BASE = Path("/home/qian-qi")
JOB = "1a2a6aec3fa-d253-18d85"
ROOTS = {
    "study": BASE / "hepta-cell-fcf2-learn-a4-b2-study-20261223-v4",
    "source": BASE / "hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v4",
    "formal": BASE / "hepta-cell-fcf2-learn-a4-b2-formal-preparation-20261223-v4",
    "runtime": BASE / ".local/state/hepta-runtime-mac-worker/jobs" / JOB,
    "transport": BASE / "a4b2v4",
}
MANIFEST = ROOTS["source"] / "SOURCE_MANIFEST_B2_V4.json"
MANIFEST_SHA = "bd02fc7f6d35c0682084cd510229203647a80009599542f649aa245be4db08e7"
OUT = BASE / "hepta-cell-fcf2-b2-v4-terminal-delivery-20261223-v2"
MODULES = {"collect_originals_v4.py", "collection_index_v2.py", "collection_archive_v2.py",
           "summarize_originals_v4.py", "phase_observations_v2.py"}
INNER_SECONDS = 3300
MiB, GiB = 1024**2, 1024**3


def space_plan(census):
    # tar padding + possible PAX name/size headers: <=4096/member for fixed
    # ASCII names <=768 bytes. JSONL totals come from this actual stat census.
    plain = (census["logical_bytes"] + 4096*census["regular_files"]
             + census["frontier_jsonl_bytes"] + census["member_jsonl_bytes_upper"]
             + 256*MiB)
    archive_cap = (plain*101 + 99)//100 + MiB
    original.require(archive_cap <= packing.MAX_ARCHIVE, "fixed engineering archive capacity")
    index_cap = 64*MiB + 4096*census["entries"]
    remaining = (archive_cap + index_cap + census["frontier_jsonl_bytes"]
                 + census["member_jsonl_bytes_upper"] + 256*MiB + 128*MiB + GiB)
    return {"schema": "hepta.research.b2-v4-collection-space-plan.v2", "actual_census": census,
            "archive_upper_bytes": archive_cap, "sqlite_main_cap_bytes": index_cap,
            "sidecar_allowance_bytes": 256*MiB, "sqlite_journal_and_scratch_bytes": 128*MiB,
            "free_disk_safety_margin_bytes": GiB, "required_initial_free_bytes": remaining,
            "originals_deleted_to_make_space": False, "second_archive_or_extraction_created": False,
            "sqlite_main_not_in_archive": True, "SQLite_batches_at_most_128_updates": True}


def free_guard(required, label):
    actual = shutil.disk_usage(OUT.parent).free
    original.require(actual >= required, label + ": insufficient actual free disk; no deletion or retry")
    return {"free_bytes": actual, "required_bytes": required, "sufficient": True}


def e_guard(index):
    release = reporting.release_view(ROOTS["study"], index.read)
    if not release["structural_release_observed"]:
        for key, _, _ in index.regular("study"):
            original.require(not reporting.e_member(key[len("study/"):]),
                "unexpected E output without original release; no content read")
    return release["structural_release_observed"]


def collect(request, request_raw, status_raw):
    h = original.decode(status_raw)
    original.require(h.get("job_id") == JOB and h.get("state") in
        {"succeeded", "failed", "cancelled", "timed_out"}
        and h.get("terminal_publication_confirmed") is True,
        "original authoritative h terminal before any study scan")
    original.require(request["schema"] == "hepta.research.b2-v4-terminal-collection-input.v2"
        and request["original_job_id"] == JOB and request["original_study_directory"] == str(ROOTS["study"])
        and request["output_directory"] == str(OUT) and request["scientific_calls_allowed"] == 0,
        "fixed original collection scope")
    original.require(not OUT.exists() and OUT.parent.is_dir(), "new create-only collection output")
    manifest_raw = original.read_bytes(MANIFEST, 65536)
    original.require(hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA, "original source manifest")
    census = original.census(ROOTS)
    plan = space_plan(census)
    disk_before = free_guard(plan["required_initial_free_bytes"], "complete engineering reservation")
    OUT.mkdir(mode=0o700)
    temp = OUT / "sqlite-temporary"
    temp.mkdir(mode=0o700)
    # Fixed engineering private temp location; no global/system setting changes.
    os.environ["SQLITE_TMPDIR"] = str(temp)
    index = None
    try:
        original.put(OUT/"COLLECTION_INPUT.json", request_raw)
        original.put(OUT/"ORIGINAL_H_TERMINAL.json", status_raw)
        original.put(OUT/"SPACE_PLAN.json", {**plan, "actual_initial_disk": disk_before})
        index = original.Index(OUT, ROOTS, census)
        frontier = index.initial(census)
        e_guard(index)
        sidecars = {"COLLECTION_INPUT.json": OUT/"COLLECTION_INPUT.json",
                    "ORIGINAL_H_TERMINAL.json": OUT/"ORIGINAL_H_TERMINAL.json",
                    "SPACE_PLAN.json": OUT/"SPACE_PLAN.json"}
        for source in request["collector_sources"]:
            path = Path(source["path"])
            original.require(path.parent == HERE and path.name in MODULES, "frozen collector source set")
            original.pinned(source, 65536)
            sidecars[path.name] = path
        def observation():
            try:
                observed = reporting.summary(ROOTS["study"], index, h, OUT)
            except Exception:
                observed = {
                    "schema": "hepta.research.b2-v4-original-result-observation.v2",
                    "status": "OBSERVATION_INCOMPLETE_RAW_ORIGINALS_PRESERVED",
                    "error": traceback.format_exc(), "new_reader_native_calls": 0,
                    "unknowns_not_replaced_with_zero": True}
            raw = original.canonical(observed)
            original.require(len(raw) <= 16*MiB, "bounded original summary projection")
            original.put(OUT/"ORIGINAL_RESULT_OBSERVATION.json", raw)
            files = {"ORIGINAL_RESULT_OBSERVATION.json": OUT/"ORIGINAL_RESULT_OBSERVATION.json"}
            for name in ("SUMMARY_ISSUES.jsonl", "PHASE_COUNT_OBSERVATIONS.jsonl"):
                if (OUT/name).exists():
                    files[name] = OUT/name
            return observed, files
        free_guard(plan["archive_upper_bytes"] + 256*MiB + GiB, "before original archive")
        archive, verified, after, observed = packing.make(OUT, index, census,
            plan["archive_upper_bytes"], frontier, sidecars, original.decode(manifest_raw), observation)
        original.require(original.pinned(request["authoritative_h_terminal"], 65536) == status_raw,
                         "original terminal FilePin unchanged")
        for source in request["collector_sources"]:
            original.pinned(source, 65536)
        index.flush()
        index.db.close()
        index = None
        final = OUT/"RAW_ORIGINALS.tar.gz"
        os.rename(archive["path"], final)
        archive["path"] = str(final)
        result = {
            "schema": "hepta.research.b2-v4-terminal-collection-result.v2",
            "status": "COLLECTED_ORIGINALS", "original_scientific_job": JOB, "archive": archive,
            "archive_verification": verified, "original_regular_files": census["regular_files"],
            "original_entries": census["entries"], "original_regular_bytes": census["logical_bytes"],
            "original_frontier": frontier, "frontier_after_readback": after,
            "original_frontier_unchanged": True, "observation_status": observed["status"],
            "new_reader_native_model_qualification_calls": 0, "external_dataset_files_opened": 0,
            "Git_ref_writes": 0, "original_science_failure_not_relabelled_success": True,
            "post_run_engineering_cost_not_original_scientific_time": True,
            "index_is_reconstructible_from_frontier_and_member_JSONL": True,
            "actual_remaining_free_bytes": shutil.disk_usage(OUT.parent).free}
        original.put(OUT/"COLLECTION_RESULT.json", result)
        print(json.dumps({"status": result["status"], "result": str(OUT/"COLLECTION_RESULT.json")}))
    except BaseException:
        # Terminal reporting never guesses original science status or auto-retries.
        if index is not None:
            try:
                index.db.commit()
                index.db.close()
            except Exception:
                pass
        raw = original.canonical({
            "status": "COLLECTION_FAILED_OR_INCOMPLETE", "error": traceback.format_exc()[-131072:],
            "raw_originals_retained": True, "partial_archive_and_index_retained": True,
            "automatic_retry": False, "science_result_unchanged": True})
        with open(OUT/"COLLECTION_FAILURE.json", "xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        raise


def main():
    original.require(sys.version_info[:2] == (3, 14) and sys.flags.isolated == 1
        and sys.dont_write_bytecode and sys.flags.optimize == 0,
        "frozen isolated unoptimized Python3.14 -I -B")
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    original.deadline = time.monotonic() + INNER_SECONDS
    raw = original.read_bytes(args.request, 65536)
    original.require(hashlib.sha256(raw).hexdigest() == args.request_sha256, "fixed collection request")
    request = original.decode(raw)
    original.require(len(request["collector_sources"]) == len(MODULES)
        and {Path(p["path"]).name for p in request["collector_sources"]} == MODULES,
        "complete frozen collector source set")
    for source in request["collector_sources"]:
        original.pinned(source, 65536)
    status_raw = original.pinned(request["authoritative_h_terminal"], 65536)
    collect(request, raw, status_raw)


if __name__ == "__main__":
    main()
