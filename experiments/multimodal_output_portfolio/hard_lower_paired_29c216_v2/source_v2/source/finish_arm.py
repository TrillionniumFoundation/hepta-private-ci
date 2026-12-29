"""Separate inert all-return readback and complete archive, never model replay."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hl_contract as C
from hl_io import Writer, read, stream_pin, pin_bytes, json_bytes, public, source_map, archive_tree, durable_directory, sync_directory
from hl_admission import configure


class Journal:
    def __init__(self, path):
        self.path = Path(path); self.file = self.path.open("xb")
        self.file.flush(); os.fsync(self.file.fileno()); sync_directory(self.path.parent)
        self.bytes = self.rows = 0; self.digest = hashlib.sha256()
    def put(self, value):
        raw = json_bytes(value)
        if self.bytes + len(raw) > 24 << 20:
            raise ValueError("Readback journal finite24MiB bound")
        self.file.write(raw); self.file.flush(); os.fsync(self.file.fileno())
        self.digest.update(raw); self.bytes += len(raw); self.rows += 1
    def close(self):
        self.file.close()
        pin = stream_pin(self.path, 24 << 20)
        if pin != {"bytes": self.bytes, "sha256": self.digest.hexdigest()}:
            raise ValueError("Full readback journal EOF")
        return {"name": self.path.name, **pin, "rows": self.rows}


def fields(view):
    root = view.manifest["root"]
    if type(root) is not dict or set(root) != {"ref"}: return {}
    node = view.node(root["ref"])
    if node["kind"] != "dict": return {}
    result = {}
    for key, value in node["items"]:
        name = view.materialize(key, max_nodes=4096)
        if type(name) is not str: return {}
        if name in result: raise ValueError("Duplicate complete-return field")
        result[name] = value
    return result


def success_counts(counts, arm):
    phases = ("inputs", "checkpoint") + C.RELEASE_PHASES[arm]
    checks = {phase: counts["recorder_by_phase"].get(phase) == {
        "request": C.EXPECTED_RECORDER_CALLS[phase], "return": C.EXPECTED_RECORDER_CALLS[phase]}
        for phase in phases}
    checks["native"] = counts["native_commands"] == counts["native_returns"] == C.EXPECTED_NATIVE[arm]
    checks["lower"] = counts["lower_inner"] == {"request": C.EXPECTED_LOWER_CALLS[arm],
                                               "return": C.EXPECTED_LOWER_CALLS[arm], "failure": 0}
    checks["terminals"] = counts["terminal_returns"] == C.EXPECTED_TERMINALS[arm]
    checks["sealed_hard_payloads"] = counts["sealed_payloads"] == C.EXPECTED_PAYLOADS[arm]
    checks["seals"] = counts["seal_phases"] == list(C.RELEASE_PHASES[arm])
    operations = {k: v for k, v in counts["native_operations"].items() if k != "native_stderr"}
    checks["native_session"] = (operations == {"native_worker_start": 2, "native_numeric": 84,
        "native_c0_scalar": 64, "native_c0_reverse": 16, "native_worker_terminal": 1}
        if arm == "joint" else operations == {})
    checks["current_target_export_loads"] = counts["export_raw_returns"] == 3
    checks["current_target_cache_returns"] = counts["cache_returns"] == 2
    checks["current_target_cache_requests"] = len(counts["cache_requests"]) == 2
    return checks


def whole_return_readback(math_root, arm, run_identity, journal, *, successful_math):
    # mm4_typed imports only its registry/NumPy/word reader. Never call
    # admitted_classes(), restore_live(), Encoder or any numerical operator.
    from hl_retention import RetainedView, LOWER_CALL
    evidence = Path(math_root) / "evidence"
    raw, index_pin = read(evidence / "INDEX.json")
    index = json.loads(raw)
    if (index["schema"] != "ndu.mm4.hard-lower.complete-retention.v1"
            or index["arm"] != arm or index["run_identity"] != run_identity
            or type(index["entries"]) is not list or len(index["entries"]) > C.MAX_ENTRIES):
        raise ValueError("Exact bounded immutable retention index")
    view_store = RetainedView(evidence, index["blobs"])
    registered = {"INDEX.json"}; raw_bytes = 0
    for digest, pin in sorted(index["blobs"].items()):
        if digest != pin["sha256"]: raise ValueError("Raw content identity key")
        blob = view_store.raw(pin); raw_bytes += len(blob)
        journal.put({"kind": "whole_blob_return", "sha256": digest, "bytes": len(blob),
                     "compressed": pin["compressed"]})
        del blob
        registered.add("blobs/" + digest + ".zlib")
    if raw_bytes > C.RAW_UNIQUE_CAP: raise ValueError("Whole raw-byte resource ceiling")
    counts = {"recorder_by_phase": {}, "lower_inner": {"request": 0, "return": 0, "failure": 0},
        "terminal_returns": 0, "native_commands": dict.fromkeys(("HELLO", "LINEARIZE", "VJP", "QUIT"), 0),
        "native_returns": dict.fromkeys(("HELLO", "LINEARIZE", "VJP", "QUIT"), 0),
        "native_operations": {}, "sealed_payloads": 0, "seal_phases": [], "export_raw_returns": 0,
        "cache_returns": 0, "cache_requests": [], "logical_captures": 0}
    emitted, closures = {}, {}
    for number, entry in enumerate(index["entries"], 1):
        if entry["sequence"] != number or entry["name"] != "%06d.json" % number:
            raise ValueError("Complete capture sequence without gaps")
        saved, graph = view_store.graph(entry)
        try:
            if saved["run_identity"] != run_identity: raise ValueError("One actual run graph")
            answer = graph.validate()
            journal.put({"kind": "complete_graph_return", "entry": entry, "returned": answer})
            if answer.get("passed") is not True: raise ValueError("All typed graph fields/words/aliases")
            names = fields(graph); label, phase = entry["label"], entry["phase"]
            if label.endswith(":request") or label.endswith(":return"):
                suffix = label.rsplit(":", 1)[-1]
                counts["recorder_by_phase"].setdefault(phase, {"request": 0, "return": 0})[suffix] += 1
            if LOWER_CALL.fullmatch(label): counts["lower_inner"][label.rsplit(".", 1)[-1]] += 1
            if "modal_returns" in names and "terminal_definition_identity" in names:
                counts["terminal_returns"] += 1
            if label == "native_original":
                value = graph.materialize(); operation = value["operation"]
                counts["native_operations"][operation] = counts["native_operations"].get(operation, 0) + 1
                if operation == "native_numeric":
                    table = counts["native_commands"] if value["phase"] == "request" else counts["native_returns"]
                    table[value["command"]] += 1
            elif label == "modal.complete_hard_output_return":
                value = graph.materialize(); payloads = value["emitted"]["payloads"]
                if type(payloads) is not tuple or len(payloads) != 4 or any(type(x) is not bytes for x in payloads):
                    raise ValueError("Four complete actual emitted payload originals")
                emitted[number] = {"entry": entry, "phase": phase,
                    "frame_identity": value["frame_identity"], "output_identity": value["output_identity"],
                    "observation_identity": value["emitted"]["observation_identity"],
                    "payloads": tuple(pin_bytes(x) for x in payloads)}
            elif label in ("modal.complete_cohort_generation_seal", "mm4.direct.complete_cohort_generation_seal"):
                closures[number] = {"entry": entry, "value": graph.materialize()}
            elif label == "paired.targets.cache_request":
                value = graph.materialize(); receipt = value["request"]["generation_receipt"]
                if (receipt.get("run_identity") != run_identity or receipt.get("phase_id") != phase
                        or receipt.get("durable") is not True or receipt["sequence"] >= number):
                    raise ValueError("Current closed payload table precedes target-export consumption")
                counts["cache_requests"].append({"sequence": number, "phase": phase,
                    "seal_sequence": receipt["sequence"], "payload_readback": receipt["payload_readback"]})
            elif label == "Direct.export.raw_return":
                value = graph.materialize()
                if (not counts["cache_requests"] or entry["sequence"] <= counts["cache_requests"][0]["sequence"]
                        or phase != C.RELEASE_PHASES[arm][0]
                        or pin_bytes(value["bytes"]) != {k: value["pin"][k] for k in ("bytes", "sha256")}):
                    raise ValueError("Every complete historical export read is after this arm's first seal")
                counts["export_raw_returns"] += 1
            elif label == "paired.targets.complete_cache_return": counts["cache_returns"] += 1
        except BaseException as exc:
            journal.put({"kind": "graph_failed_prefix", "entry": entry,
                         "error": {"type": type(exc).__name__, "message": str(exc)}})
            raise
        finally: graph.close()
        registered.add("entries/" + entry["name"]); counts["logical_captures"] += 1

    for seal in index["counts"]["generation_seals"]:
        pin = seal["record"]; recorded, _ = read(evidence / pin["name"], C.FILE_CAP,
                                                {k: pin[k] for k in ("bytes", "sha256")})
        report = json.loads(recorded); sequence = seal["seal_sequence"]
        closed = closures[sequence]; value, entry = closed["value"], closed["entry"]
        expected_bundles, expected_payloads = (48, 192) if arm == "joint" else (32, 128)
        if (seal["phase_id"] != entry["phase"] or report["phase_id"] != entry["phase"]
                or report["run_identity"] != run_identity or report["verified"] is not True
                or value["target_reader_called"] is not False
                or (value["bundles"], value["payloads"]) != (expected_bundles, expected_payloads)):
            raise ValueError("Same complete actual phase seal")
        payload_inventory = []; complete = []
        for row in value["rows"]:
            md = row["metadata"]
            for receipt, (key, frame) in zip(md["complete_return_receipts"], md["frame_identities"], strict=True):
                saved = emitted[receipt["sequence"]]
                if (receipt["sequence"] >= sequence or receipt["sha256"] != saved["entry"]["sha256"]
                        or receipt["phase_id"] != entry["phase"] or receipt["run_identity"] != run_identity
                        or receipt["durable"] is not True or saved["phase"] != entry["phase"]
                        or saved["frame_identity"] != frame or saved["observation_identity"] != md["packet_identity"]):
                    raise ValueError("Every actual emitted return links to the same sealed frame")
                p = tuple({"key": key, "mode": m, **v} for m, v in enumerate(saved["payloads"]))
                if p != tuple(x for x in md["payloads"] if x["key"] == key):
                    raise ValueError("Complete actual payload SHA and metadata mapping")
                payload_inventory.extend({"row_identity": row["row_identity"], **x} for x in p)
                complete.append(saved["entry"])
        journal.put({"kind": "whole_seal_return", "record": pin, "entry": entry,
                     "bundles": len(complete), "payload_inventory": payload_inventory})
        if (len(complete) != expected_bundles or len(payload_inventory) != expected_payloads
                or public(payload_inventory) != report["payload_inventory"]
                or [x["entry"] for x in report["complete_returns"]] != complete):
            raise ValueError("All192 or128 bytes retained and independently read back")
        for req in (x for x in counts["cache_requests"] if x["seal_sequence"] == sequence):
            if req["payload_readback"]["record"] != pin or req["phase"] != entry["phase"]:
                raise ValueError("Target callback used this exact completed payload readback")
        registered.add(pin["name"])
        counts["sealed_payloads"] += len(payload_inventory); counts["seal_phases"].append(entry["phase"])

    for item in index["comparisons"]:
        raw, _ = read(evidence / item["name"], C.FILE_CAP, {k: item[k] for k in ("bytes", "sha256")})
        report = json.loads(raw)
        journal.put({"kind": "original_word_comparison_return", "record": item, "returned": report})
        if successful_math and report["passed"] is not True: raise ValueError("Completed math requires all original comparisons")
        registered.add(item["name"])
    actual = {p.relative_to(evidence).as_posix() for p in evidence.rglob("*") if p.is_file()}
    if actual != registered: raise ValueError("No unindexed or omitted actual evidence files")
    for name in ("logical_captures", "recorder_by_phase", "lower_inner", "terminal_returns",
                 "native_commands", "native_returns", "native_operations"):
        if public(counts[name]) != index["counts"][name]: raise ValueError("Independently recounted " + name)
    if raw_bytes != index["counts"]["raw_unique_bytes"]: raise ValueError("Complete unique raw byte count")
    checks = success_counts(counts, arm)
    journal.put({"kind": "complete_independent_counts", "counts": counts, "checks": checks,
                 "successful_path_required": successful_math})
    if successful_math and not all(checks.values()): raise ValueError("Fixed actual successful matrix")
    return {"index": index_pin, "counts": counts, "checks": checks,
        "all_typed_graphs_validated": True, "all_payload_seals_validated": True,
        "source_candidate_imports": 0, "new_codec_score_model_native_target_calls": 0}


def main(a):
    start = time.monotonic(); output = Path(a.output); durable_directory(output)
    writer = Writer(output); journal = Journal(output / "READBACK_JOURNAL.jsonl")
    resource.setrlimit(resource.RLIMIT_CPU, C.READBACK_CPU)
    resource.setrlimit(resource.RLIMIT_AS, (C.CHILD_AS, C.CHILD_AS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (C.ARM_ARCHIVE_CAP, C.ARM_ARCHIVE_CAP))
    def alarm(_s, _f): raise TimeoutError("Fixed700s readback+archive; no retry")
    signal.signal(signal.SIGALRM, alarm); signal.alarm(C.READBACK_WALL)
    primary = None; errors = []; whole = None; archive = None; math_passed = False; process = None
    try:
        source_before = source_map(a.root, a.source_sha)
        writer.save("SOURCE_BEFORE.json", source_before)
        control_raw, control_pin = read(a.child_control)
        if control_pin["sha256"] != a.child_control_sha: raise ValueError("Exact actual child control")
        control = json.loads(control_raw); writer.raw("MATH_CHILD_CONTROL.original.json", control_raw)
        if (control["arm"] != a.arm or control["kind"] != "math" or control["source_manifest_sha256"] != a.source_sha
                or control["run_identity"] != a.run_identity or Path(control["output_root"]) != Path(a.math_root)):
            raise ValueError("Same actual arm child, source and run")
        process_raw, _ = read(Path(a.math_root) / "PROCESS.json")
        process = json.loads(process_raw)
        math_passed = (process.get("math_passed") is True and control["passed"] is True
            and control["complete_streams"] is True and control["returncode"] == 0
            and not control["timed_out"] and not control["errors"])
        if (process["arm"] != a.arm or process["source_manifest_sha256"] != a.source_sha
                or process["run_identity"] != a.run_identity): raise ValueError("Math process identity")
        configure(a.root)
        whole = whole_return_readback(a.math_root, a.arm, a.run_identity, journal, successful_math=math_passed)
        for name in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json"):
            source = json.loads(read(Path(a.math_root) / name)[0])
            if source != source_before: raise ValueError("Every complete source original stayed unchanged")
        if math_passed:
            result = json.loads(read(Path(a.math_root) / "RESULT.json")[0])
            if (result.get("passed") is not True or result["arm"] != a.arm
                    or result["source_manifest_sha256"] != a.source_sha or result["run_identity"] != a.run_identity):
                raise ValueError("Complete retained original math result")
    except BaseException as exc:
        primary = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        try: journal.put({"kind": "readback_failed_prefix", "error": primary})
        except BaseException as keep: errors.append({"stage": "journal_failure", "error": repr(keep)})
    # Preserve a failed or incomplete prefix too. Returned preservation failure
    # can never become success; the outer also retains this reader's raw logs.
    try:
        archive = archive_tree(a.math_root, output / (a.arm + ".original.zip"))
        writer.save("ARCHIVE_READBACK.json", archive)
    except BaseException as exc:
        errors.append({"stage": "complete_archive", "type": type(exc).__name__, "message": str(exc),
                       "traceback": traceback.format_exc()})
    try: journal_pin = journal.close()
    except BaseException as exc:
        journal_pin = None; errors.append({"stage": "journal_close", "error": repr(exc)})
    selected = {}
    try:
        # Full inventory is in ARCHIVE_READBACK; this small map is the explicit
        # downstream definition-export ABI, not a partial inventory claim.
        for name in ("RESULT.json", "PROCESS.json", "FROZEN_LOWER_EXPORT.json", "BEFORE_WORDS.json",
                     "TERMINAL_DEFINITION.json", "NEW11_BEFORE.npz", "NEW11_AFTER.npz"):
            path = Path(a.math_root) / name
            if path.exists(): selected[name] = stream_pin(path, C.FILE_CAP)
        writer.save("SOURCE_AFTER.json", source_map(a.root, a.source_sha))
    except BaseException as exc: errors.append({"stage": "final_originals", "error": repr(exc)})
    passed = (math_passed and primary is None and not errors and whole is not None
              and archive is not None and archive["full_member_SHA_EOF_CRC_readback"] is True)
    result = {"schema": "ndu.mm4.hard-lower.arm-readback.v1", "passed": passed, "arm": a.arm,
        "source_manifest_sha256": a.source_sha, "run_identity": a.run_identity,
        "math_passed": math_passed, "original_math_primary_error": None if process is None else process["primary_error"],
        "readback_error": primary, "cleanup_errors": errors, "whole_readback": whole,
        "all_typed_graphs_validated": whole is not None and whole["all_typed_graphs_validated"],
        "files": selected, "journal": journal_pin,
        "archive": None if archive is None else archive["archive"],
        "full_inventory": "ARCHIVE_READBACK.json", "whole_archive_readback": archive is not None,
        "original_failed_math_never_relabelled": True, "wall_seconds": time.monotonic() - start,
        "resources": list(resource.getrusage(resource.RUSAGE_SELF)),
        "new_scientific_or_target_source_calls": 0, "no_retry": True}
    writer.save("READBACK_RESULT.json", result); signal.alarm(0)
    print(json.dumps({"arm": a.arm, "passed": passed, "output": str(output),
                      "readback_error": primary, "cleanup_errors": errors}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "source-sha", "math-root", "arm", "run-identity", "output", "child-control", "child-control-sha"):
        parser.add_argument("--" + name, required=True)
    arguments = parser.parse_args()
    if arguments.arm not in C.ARMS: raise ValueError("Fixed paired arm")
    raise SystemExit(main(arguments))
