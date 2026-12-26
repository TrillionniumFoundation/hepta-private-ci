"""One original full885 v3 qualification readback; no model or optimizer calls."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile
from fractions import Fraction

START = time.monotonic()
CPU_START = time.process_time()
ARGS = json.load(sys.stdin)
ROOT = Path(ARGS["output"]).absolute()
QUAL = Path(ARGS["qualification_root"]).resolve(strict=True)
SOURCE = Path(ARGS["source"]).resolve(strict=True)
if ROOT == QUAL or ROOT.is_relative_to(QUAL) or QUAL.is_relative_to(ROOT):
    raise ValueError("Readback output must not overlap originals")
ROOT.mkdir(exist_ok=False)
ERRORS = []
RESULT = None
CALLS = []
JOB = os.environ.get("HEPTA_RUNTIME_JOB_ID")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while part := stream.read(1 << 20):
            h.update(part)
    return h.hexdigest()

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def save(name, raw):
    p = ROOT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("xb", buffering=0) as out:
        view = memoryview(raw)
        while view:
            n = out.write(view)
            if type(n) is not int or n <= 0 or n > len(view):
                raise OSError("Non-progressing readback write")
            view = view[n:]
        os.fsync(out.fileno())
    if p.read_bytes() != raw:
        raise OSError("Readback artifact bytes differ")
    return {"path": name, "bytes": len(raw), "sha256": sha(raw)}

def json_save(name, value):
    return save(name, encoded(value))

def journal(tag, data):
    CALLS.append({"sequence": len(CALLS) + 1, "tag": tag, "data": data})
    json_save("journal/" + str(len(CALLS)).zfill(4) + ".json", CALLS[-1])

def guard_time():
    if time.monotonic() - START >= 100:
        raise TimeoutError("Readback cooperative deadline before next phase")

def fraction_pair(value):
    f = Fraction(value)
    return [f.numerator, f.denominator]

def files_manifest(root):
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("Symlink in readback output")
        if p.is_file():
            files[p.relative_to(root).as_posix()] = {"bytes": p.stat().st_size, "sha256": file_sha(p)}
    return files

try:
    save("READER.py", ARGS["reader_source"].encode())
    json_save("REQUEST.json", {k: v for k, v in ARGS.items() if k != "reader_source"})
    json_save("ORIGINAL_NORMAL_H_STATUS.json", ARGS["actual_normal_h_status"])
    if (ARGS["actual_normal_h_status"]["job_id"] != "1a2b0d143fc-d253-2c8fe"
            or ARGS["actual_normal_h_status"]["exit_code"] != 0
            or ARGS["actual_normal_h_status"]["state"] != "succeeded"
            or not ARGS["actual_normal_h_status"]["output_complete"]
            or not ARGS["actual_normal_h_status"]["output_durable"]):
        raise ValueError("Expected observed original qualification terminal is absent")
    source_raw = (SOURCE / "SOURCE_MANIFEST.json").read_bytes()
    if sha(source_raw) != ARGS["source_manifest_sha256"]:
        raise ValueError("Actual readback imports require exact frozen source")
    sm = json.loads(source_raw)
    for name, item in sm["files"].items():
        p = SOURCE / name
        if (p.is_symlink() or not p.resolve(strict=True).is_relative_to(SOURCE)
                or p.stat().st_size != item["bytes"] or file_sha(p) != item["sha256"]):
            raise ValueError("Source member differs before readback import: " + name)
    if sha((SOURCE / "execution/EXECUTOR_MANIFEST.json").read_bytes()) != ARGS["executor_manifest_sha256"]:
        raise ValueError("Executor identity differs")
    save("SOURCE_MANIFEST.original.json", source_raw)
    outer_raw = (QUAL / "FILE_MANIFEST.json").read_bytes()
    if sha(outer_raw) != ARGS["qualification_manifest_sha256"]:
        raise ValueError("Original qualification manifest differs from normal file_info")
    save("QUALIFICATION_OUTER_MANIFEST.original.json", outer_raw)
    raw_receipt = Path(ARGS["qualification_receipt"]).read_bytes()
    if sha(raw_receipt) != ARGS["qualification_receipt_sha256"]:
        raise ValueError("Actual original outer receipt differs")
    save("QUALIFICATION_RECEIPT.original.json", raw_receipt)
    sys.path.insert(0, str(SOURCE))
    from fg_success_gate import verify_outer
    expected = {k: ARGS[k] for k in ("qualification_manifest_sha256", "source_manifest_sha256",
                "executor_manifest_sha256", "environment_sha256", "commit")}
    guard_time()
    journal("before_original_success_gate", expected)
    before = time.monotonic()
    original_manifest, original_result = verify_outer(
        QUAL, expected, ARGS["qualification_receipt"], ARGS["qualification_receipt_sha256"],
        ARGS["qualification_archive"])
    gate_seconds = time.monotonic() - before
    journal("original_success_gate_return", {"passed": True, "wall_seconds": gate_seconds,
            "manifest_members": len(original_manifest["files"]), "summary": original_result})
    for name in ("ADMISSION.json", "EXECUTION.json", "CHILD_ADMISSION.json",
                 "science/RESULT.json", "science/PROCESS.json", "science/JOURNAL_CLOSE.json",
                 "science/FILE_MANIFEST.json", "RETENTION_QUALIFICATION.json", "science/COHORT/INDEX.json"):
        save("original_small/" + name, (QUAL / name).read_bytes())
    science = QUAL / "science"
    fd = []
    events = sorted((science / "events").glob("*.json"))
    for p in events:
        raw = p.read_bytes()
        event = json.loads(raw)
        if event["tag"] == "fd_return":
            save("fd_original_events/" + p.name, raw)
            fd.append((p.name, sha(raw), event["data"]))
    json_save("FD_INPUT_SCALARS.json", [{"file": n, "original_sha256": h, "data": row} for n, h, row in fd])
    blocks = ("encoder_w", "encoder_b", "body", "adapter", "driver_raw",
              "actor_w", "actor_b", "head_w", "head_b")
    expected_matrix = {(b, o, h.hex()) for b in blocks for o in ("ndu", "external") for h in (2e-5, 7e-6)}
    actual_matrix = [(r["block"], r["objective"], float(r["h"]).hex()) for _, _, r in fd]
    rows = []
    for filename, original_sha, row in fd:
        a, n, saved = row["analytic"], row["numeric"], row["scaled_error"]
        if any(type(x) not in (int, float) or not math.isfinite(x) for x in (a, n, saved, row["h"])):
            raise ValueError("Nonfinite retained FD scalar")
        a, n, saved = float(a), float(n), float(saved)
        recomputed = abs(a - n) / max(1.0, abs(a), abs(n))
        exact_ratio = abs(Fraction(a) - Fraction(n)) / max(Fraction(1), abs(Fraction(a)), abs(Fraction(n)))
        out = {"file": filename, "original_sha256": original_sha, "saved": row,
               "analytic_hex": a.hex(), "numeric_hex": n.hex(), "saved_scaled_error_hex": saved.hex(),
               "recomputed_scaled_error": recomputed, "recomputed_scaled_error_hex": recomputed.hex(),
               "same_f64_error_word": recomputed.hex() == saved.hex(),
               "frozen_threshold": 2e-7, "frozen_threshold_hex": float(2e-7).hex(),
               "within_frozen_threshold": recomputed <= 2e-7,
               "exact_real_ratio_of_saved_f64_values": fraction_pair(exact_ratio),
               "exact_ratio_within_f64_threshold": exact_ratio <= Fraction(float(2e-7))}
        json_save("fd_readback_rows/" + filename, out)
        rows.append(out)
        if not out["same_f64_error_word"] or not out["within_frozen_threshold"]:
            raise AssertionError("Saved FD error or frozen threshold differs")
    if len(fd) != 36 or len(set(actual_matrix)) != 36 or set(actual_matrix) != expected_matrix:
        raise AssertionError("Incomplete original 9 by 2 by 2 FD matrix")
    json_save("FD_RECONCILIATION.json", {"passed": True, "comparisons": rows,
            "max_recomputed_scaled_error": max(x["recomputed_scaled_error"] for x in rows),
            "numeric_forward_not_recomputed": True})
    # Only the published typed reader is imported; class snapshots are never instantiated.
    from fg_return_reader import read_capture
    captures = []
    for p in science.glob("*/RETURN.json"):
        raw = p.read_bytes()
        m = json.loads(raw)
        captures.append((m["capture_sequence"], p.parent.name, m, raw))
    captures.sort()
    forwards = [x for x in captures if x[1].startswith("call") and x[1].endswith("_forward")]
    gradients = [x for x in captures if x[1].startswith("call") and
                 (x[1].endswith("_ndu_reverse") or x[1].endswith("_external_reverse"))]
    final = [x for x in captures if x[1] == "RESULT"]
    if len(forwards) != 43 or len(gradients) != 3 or len(final) != 1 or final[0][0] != captures[-1][0]:
        raise ValueError("Original complete capture selection differs")
    chosen = [forwards[0]] + gradients + final
    json_save("RETURN_SELECTION.json", {"all_complete_captures": len(captures),
            "forward_count": len(forwards), "gradient_count": len(gradients),
            "selected": [{"sequence": s, "name": n, "return_sha256": sha(raw)}
                         for s, n, m, raw in chosen]})
    readbacks = []
    for sequence, name, metadata, raw in chosen:
        guard_time()
        journal("before_published_reader", {"name": name, "capture_sequence": sequence,
                "return_sha256": sha(raw), "graph": metadata["graph"]})
        before, before_cpu = time.monotonic(), time.process_time()
        decoded = read_capture(science, name)
        elapsed, cpu = time.monotonic() - before, time.process_time() - before_cpu
        save("returns/" + name + "/RETURN.original.json", raw)
        save("returns/" + name + "/RETURNED.original.json", (science / name / "RETURNED.json").read_bytes())
        json_save("returns/" + name + "/VALUE_TYPED.json", decoded["value"])
        arrays = [{"content_key": key, "bytes": len(value), "sha256": sha(value)}
                  for key, value in sorted(decoded["array_bytes"].items())]
        json_save("returns/" + name + "/ARRAY_IDENTITIES.json", arrays)
        row = {"name": name, "capture_sequence": sequence, "return_sha256": sha(raw),
               "graph": metadata["graph"], "own_pack": metadata["pack"],
               "previous_return_sha256": metadata["previous_return_sha256"],
               "reachable_unique_array_payloads_read": len(arrays),
               "reachable_array_payload_bytes_read": sum(x["bytes"] for x in arrays),
               "reader_wall_seconds": elapsed, "reader_process_cpu_seconds": cpu,
               "class_instantiations": 0, "model_calls": 0,
               "array_values_remain_in_original_packs": True}
        journal("published_reader_return", row)
        readbacks.append(row)
        del decoded
    imported_candidate = {}
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename and Path(filename).resolve().is_relative_to(SOURCE):
            imported_candidate[name] = str(Path(filename).resolve())
    if set(imported_candidate) != {"fg_success_gate", "fg_stage_io", "fg_return_reader", "fg_return_pack"}:
        raise AssertionError("Unexpected scientific module imported by readback")
    RESULT = {"schema": "hepta.full885.v3.first-qualification-readonly-readback.v1", "passed": True,
              "qualification_actual_job": ARGS["actual_normal_h_status"]["job_id"],
              "qualification_manifest_sha256": ARGS["qualification_manifest_sha256"],
              "qualification_receipt_sha256": ARGS["qualification_receipt_sha256"],
              "source_manifest_sha256": ARGS["source_manifest_sha256"],
              "executor_manifest_sha256": ARGS["executor_manifest_sha256"], "commit": ARGS["commit"],
              "original_success_gate_passed": True, "original_success_gate_wall_seconds": gate_seconds,
              "original_full_graphs": original_result["full_graphs"], "original_fd": len(fd),
              "original_gradient_returns": len(gradients), "original_storage_cases": 10,
              "all36_saved_f64_errors_exactly_reproduced": all(x["same_f64_error_word"] for x in rows),
              "all36_frozen_thresholds_passed": all(x["within_frozen_threshold"] for x in rows),
              "max_recomputed_scaled_error": max(x["recomputed_scaled_error"] for x in rows),
              "original_fd_events_preserved": 36, "complete_return_readbacks": readbacks,
              "candidate_modules_imported": imported_candidate,
              "new_model_calls": 0, "new_forward_calls": 0, "new_reverse_calls": 0,
              "new_FD_graphs": 0, "training_started": False,
              "scope": "Saved scalars and typed return bytes only; this is not new derivative execution or performance evidence."}
    json_save("RESULT.json", RESULT)
    journal("readback_passed", {"returns": len(readbacks), "fd": len(fd)})
except BaseException as error:
    ERRORS.append({"phase": "readback", "error": repr(error), "traceback": traceback.format_exc()})
    try:
        json_save("FAILURE.json", ERRORS[-1])
    except BaseException as nested:
        ERRORS.append({"phase": "failure_retention", "error": repr(nested)})
finally:
    if os.environ.get("HEPTA_RUNTIME_JOB_ID") != JOB:
        ERRORS.append({"phase": "owner", "error": "Readback job identity changed"})
    try:
        json_save("PROCESS.json", {"passed": RESULT is not None and not ERRORS, "errors": list(ERRORS),
                  "wall_seconds": time.monotonic() - START, "process_cpu_seconds": time.process_time() - CPU_START,
                  "rusage": list(resource.getrusage(resource.RUSAGE_SELF)), "captured_runtime_job": JOB,
                  "current_runtime_job": os.environ.get("HEPTA_RUNTIME_JOB_ID")})
    except BaseException as error:
        ERRORS.append({"phase": "process_retention", "error": repr(error)})
    try:
        json_save("FILE_MANIFEST.json", {"files": files_manifest(ROOT), "errors": list(ERRORS)})
    except BaseException as error:
        ERRORS.append({"phase": "manifest", "error": repr(error)})
    archive = ROOT.with_name(ROOT.name + ".original.zip")
    info = None
    try:
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as out:
            for p in sorted(ROOT.rglob("*")):
                if p.is_file():
                    out.write(p, p.relative_to(ROOT).as_posix())
        with zipfile.ZipFile(archive) as inp:
            if inp.testzip() is not None:
                raise ValueError("Readback archive CRC differs")
        info = {"path": str(archive), "bytes": archive.stat().st_size, "sha256": file_sha(archive)}
    except BaseException as error:
        ERRORS.append({"phase": "archive", "error": repr(error)})
    receipt = {"passed": RESULT is not None and not ERRORS, "errors": ERRORS, "archive": info,
               "output": str(ROOT), "originals_modified": False, "model_calls": 0, "training_started": False}
    try:
        path = ROOT.with_name(ROOT.name + ".RECEIPT.json")
        with path.open("xb", buffering=0) as out:
            raw = encoded(receipt)
            view = memoryview(raw)
            while view:
                n = out.write(view)
                if not n:
                    raise OSError("Receipt short write")
                view = view[n:]
            os.fsync(out.fileno())
        if path.read_bytes() != raw:
            raise OSError("Receipt readback differs")
    except BaseException as error:
        ERRORS.append({"phase": "receipt", "error": repr(error)})
    print(json.dumps({"passed": RESULT is not None and not ERRORS, "errors": ERRORS, "archive": info,
          "output": str(ROOT), "fd": None if RESULT is None else RESULT["original_fd"],
          "readbacks": None if RESULT is None else len(RESULT["complete_return_readbacks"])}), flush=True)
raise SystemExit(0 if RESULT is not None and not ERRORS else 1)
