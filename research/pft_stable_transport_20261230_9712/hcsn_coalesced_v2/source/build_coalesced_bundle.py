"""Prepare a portable once-only Colab source bundle after qualification and root review."""
import argparse
import base64
from pathlib import Path
import re
import sys
import time
import zipfile

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import hcsn_io as io
from run_contract import read_freeze, protocol_contract, qualification_contract

def write_exclusive(path, raw):
    with path.open("xb") as stream:
        io.need(stream.write(raw) == len(raw), "short prepared-artifact write")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--qualification-dir", type=Path, required=True)
    parser.add_argument("--qualification-receipt-sha256", required=True)
    parser.add_argument("--root-review", type=Path, required=True)
    parser.add_argument("--request-id", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    progress = {"schema": "hepta.hcsn.coalesced.bundle-preparation.v2", "status": "started",
        "file_io": {}, "source_unchanged": False, "errors": [], "actual_runs": 0,
        "stub_runs": 0, "real_graph_calls": 0, "runtime_plan_calls": 0, "runtime_execute_calls": 0}
    start, cpu = time.perf_counter(), time.process_time()
    created, freeze = False, None
    try:
        io.need(re.fullmatch("[a-z0-9][a-z0-9_-]{0,95}", args.request_id), "bounded request id")
        args.out.mkdir(parents=False, exist_ok=False); created = True
        freeze, freeze_id = read_freeze(BASE, args.freeze, args.freeze_sha256, progress["file_io"])
        before, members, errors = io.scan(BASE, freeze["files"], progress["file_io"],
                                        "source_before", cache=freeze["files"])
        progress.update(source_before=before, source_before_errors=errors)
        io.need(not errors and len(before) == len(freeze["files"]), "unchanged complete prepared source")
        protocol_contract(io.parse_json(members["PROTOCOL_V2.json"]))
        freeze_raw = io.read_bound(BASE, "SOURCE_FREEZE_V2.json", freeze_id,
                                   progress["file_io"], "freeze_archive_copy")
        receipt_raw = io.read_raw(args.qualification_dir/"CACHE_OPERATOR_RECEIPT.json", 2097152,
                                  progress["file_io"], "qualification_receipt")
        io.need(io.identity(receipt_raw)["sha256"] == args.qualification_receipt_sha256,
                "explicitly selected qualification receipt")
        receipt = io.parse_json(receipt_raw)
        controls_raw = io.read_raw(args.qualification_dir/"CACHE_CONTROLS.json", io.FILE_CAP,
                                   progress["file_io"], "qualification_controls")
        controls = io.parse_json(controls_raw)
        io.need(receipt["artifacts"]["CACHE_CONTROLS.json"] == io.identity(controls_raw),
                "qualified control-result identity")
        qualification_contract(controls, receipt, args.freeze_sha256)
        review_raw = io.read_raw(args.root_review, 65536, progress["file_io"], "root_review")
        io.need(bool(review_raw.strip()), "explicit nonempty root review")
        evidence = {"admission/CACHE_OPERATOR_RECEIPT.json": receipt_raw,
                    "admission/CACHE_CONTROLS.json": controls_raw,
                    "admission/ROOT_ACTUAL_REVIEW.md": review_raw}
        authorization = {"schema": "hepta.hcsn.coalesced.authorization.v2",
            "request_id": args.request_id, "source_freeze_sha256": args.freeze_sha256,
            "root_review": {"admission/ROOT_ACTUAL_REVIEW.md": io.identity(review_raw)},
            "qualification": {key: io.identity(raw) for key, raw in evidence.items()
                              if key != "admission/ROOT_ACTUAL_REVIEW.md"},
            "actual_runs_authorized": 1, "method": "root-reviewed-single-dispatch"}
        authorization_raw = io.pretty(authorization)
        members.update(evidence)
        members["SOURCE_FREEZE_V2.json"] = freeze_raw
        members["admission/ACTUAL_AUTHORIZATION_V2.json"] = authorization_raw
        io.need(len(members) <= 64 and sum(map(len, members.values())) <= 8388608,
                "portable archive member and total-byte caps")
        archive_path = args.out/"HCSN_FROZEN_SOURCE.zip"
        with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=9) as archive:
            for name, raw in sorted(members.items()):
                io.relative(name)
                io.need(len(raw) <= io.FILE_CAP, "archive member cap")
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100400 << 16
                archive.writestr(info, raw, compresslevel=9)
        archive_raw = io.read_raw(archive_path, 2097152, progress["file_io"], "prepared_archive")
        template = members["bounded_coalesced_bundle.py.in"].decode("utf-8")
        substitutions = {
            "__ARCHIVE_B64__": base64.b64encode(archive_raw).decode(),
            "__ARCHIVE_SHA256__": io.identity(archive_raw)["sha256"],
            "__FREEZE_SHA256__": args.freeze_sha256,
            "__AUTHORIZATION_SHA256__": io.identity(authorization_raw)["sha256"],
            "__REQUEST_ID__": args.request_id}
        for marker, value in substitutions.items():
            io.need(template.count(marker) == 1, "unique bundle placeholder")
            template = template.replace(marker, value)
        runtime_raw = template.encode()
        progress["runtime_source"] = io.identity(runtime_raw)
        progress["runtime_source_hard_cap_bytes"] = 262144
        io.need(len(runtime_raw) <= 262144, "normal Colab executable source hard cap")
        write_exclusive(args.out/"hcsn_coalesced_colab_once.py", runtime_raw)
        write_exclusive(args.out/"ACTUAL_AUTHORIZATION_V2.json", authorization_raw)
        progress.update(request_id=args.request_id, source_freeze=freeze_id,
            archive=io.identity(archive_raw), runtime_source=io.identity(runtime_raw),
            authorization=io.identity(authorization_raw),
            archive_members={key: io.identity(raw) for key, raw in sorted(members.items())},
            intended_normal_entry="python -I -B hcsn_coalesced_colab_once.py",
            future_artifacts=[
                "pft971240_hcsn_coalesced_cells_v2/result/HCSN_PUBLIC_RESULTS.json",
                "pft971240_hcsn_coalesced_cells_v2/result/CORE_TRAJECTORY.json",
                "pft971240_hcsn_coalesced_cells_v2/result/OBSERVER_TRACE.json",
                "pft971240_hcsn_coalesced_cells_v2/result/CACHE_TRACE.json",
                "pft971240_hcsn_coalesced_cells_v2/result/HCSN_JOURNAL.jsonl",
                "pft971240_hcsn_coalesced_cells_v2/result/HCSN_COST.json",
                "pft971240_hcsn_coalesced_cells_v2/result/BUNDLE_EXECUTION.json",
                "pft971240_hcsn_coalesced_cells_v2/CHILD_STDOUT.txt",
                "pft971240_hcsn_coalesced_cells_v2/CHILD_STDERR.txt"])
    except BaseException as error:
        progress["errors"].append({"stage": "prepare", "error_type": type(error).__name__, "error": str(error)})
    finally:
        if freeze is not None:
            after, unused, errors = io.scan(BASE, freeze["files"], progress["file_io"], "source_after")
            progress.update(source_after=after, source_after_errors=errors)
            for name, error in errors.items():
                progress["errors"].append({"stage": "source_after", "name": name, **error})
            try:
                raw = io.read_bound(BASE, "SOURCE_FREEZE_V2.json", freeze_id,
                                    progress["file_io"], "freeze_after")
                progress["source_freeze_after"] = io.identity(raw)
            except BaseException as error:
                progress["errors"].append({"stage": "freeze_after", "error_type": type(error).__name__,
                                           "error": str(error)})
            progress["source_unchanged"] = bool(not errors and progress.get("source_before") == after and
                progress.get("source_freeze_after") == freeze_id)
        progress["status"] = "prepared_not_executed" if progress["source_unchanged"] and not progress["errors"] else "failed"
        progress["cost_before_receipt"] = {"cpu_seconds": time.process_time()-cpu,
                                          "wall_seconds": time.perf_counter()-start}
        try:
            io.need(created, "fresh output root needed")
            io.write_json(args.out, "BUNDLE_PREPARATION.json", progress)
        except BaseException as error:
            progress["status"] = "failed"
            progress["receipt_error"] = {"error_type": type(error).__name__, "error": str(error)}
        print(io.canonical(progress).decode(), flush=True)
    return 0 if progress["status"] == "prepared_not_executed" else 1

if __name__ == "__main__":
    raise SystemExit(main())

