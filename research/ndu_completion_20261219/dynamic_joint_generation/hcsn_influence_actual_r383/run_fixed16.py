"""Frozen 16-case qualification of influence bounds; no neural execution."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
from fractions import Fraction as Q

ROOT = Path(__file__).resolve().parent
CB = (ROOT / "INPUT_CONTRACT.json").read_bytes()
if len(sys.argv) != 2 or hashlib.sha256(CB).hexdigest() != sys.argv[1]:
    raise RuntimeError("input-contract digest")
CONTRACT = json.loads(CB)
resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
START = time.monotonic()
IO_ERRORS = []
report = {"schema": "hepta.hcsn.influence.fixed16.actual.v1", "status": "STARTED",
          "cases": [], "calls_attempted": 0, "checks_attempted": 0, "checks_passed": 0,
          "tail_rows_started": 0, "tail_rows_completed": 0, "rms_words_completed": 0,
          "sources_before": {}, "sources_after": {}, "after_errors": [], "first_error": None,
          "new_model_calls": 0, "new_provider_calls": 0, "new_H_calls": 0,
          "private_parameter_words_read": 0, "new_checkpoint_admitted": False,
          "output_bytes_written": 0, "io_secondary_errors": IO_ERRORS}

def pin(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def wire(x):
    if type(x) is Q:
        return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
    if isinstance(x, dict):
        return {k: wire(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [wire(v) for v in x]
    if x is None or type(x) in (str, int, bool):
        return x
    raise TypeError("unsupported evidence value " + type(x).__name__)

def decode(x):
    if isinstance(x, dict):
        if set(x) == {"numerator", "denominator"}:
            q = Q(int(x["numerator"]), int(x["denominator"]))
            if wire(q) != x:
                raise ValueError("noncanonical frozen rational")
            return q
        return {k: decode(v) for k, v in x.items()}
    if isinstance(x, list):
        return [decode(v) for v in x]
    return x

def check(value, label):
    report["checks_attempted"] += 1
    if not value:
        raise AssertionError(label)
    report["checks_passed"] += 1

def close_fd(fd, primary, label):
    try:
        os.close(fd)
    except BaseException as error:
        if primary is None:
            raise
        IO_ERRORS.append({"phase": label, "type": type(error).__name__, "message": str(error)})
        try:
            primary.add_note(label + ": " + repr(error))
        except BaseException:
            pass

def durable(name, data, final=False):
    body = (json.dumps(wire(data), sort_keys=True, separators=(",", ":")) + "\n").encode()
    maximum = 1048576 if final else 4194304
    ceiling = 25165824 if final else 24117248
    if len(body) > maximum or report["output_bytes_written"] + len(body) > ceiling:
        raise RuntimeError("frozen artifact byte ceiling")
    fd = os.open(ROOT/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    primary = None
    try:
        view = memoryview(body)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError("nonpositive artifact write")
            view = view[n:]
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        close_fd(fd, primary, "file_close")
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        close_fd(fd, primary, "directory_close")
    if (ROOT/name).read_bytes() != body:
        raise RuntimeError("artifact readback mismatch")
    report["output_bytes_written"] += len(body)
    return {"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}

def radii(spec):
    out = {}
    for kind, count in (("image", 784), ("speech", 4096)):
        row = spec[kind]
        if "weight_l1_all" in row:
            end = row["bias_abs_prefix"]["end_exclusive"]
            check(end == row["bias_abs_suffix"]["begin"] == 33, "fixed masked suffix boundary")
            weights = [row["weight_l1_all"]] * count
            biases = [row["bias_abs_prefix"]["value"]] * end + [row["bias_abs_suffix"]["value"]] * (count-end)
        else:
            base = row.get("default", row)
            check(base["rows"] == "ALL", "complete row declaration")
            weights, biases = [base["weight_l1"]] * count, [base["bias_abs"]] * count
            if "override_row_0" in row:
                weights[0] = row["override_row_0"]["weight_l1"]
                biases[0] = row["override_row_0"]["bias_abs"]
        out[kind] = {"weight_l1": tuple(weights), "bias_abs": tuple(biases)}
    return out

def observed(expected, value, journal):
    api = journal["operation"]
    if api == "TERMINAL_AFFINE_BOX":
        mapping = {"status": journal["status"], "rows_started": journal["rows_started"],
                   "rows_completed": journal["rows_completed"],
                   "current_row": list(journal["current_row"]) if journal["current_row"] else None}
        if value is not None:
            mapping.update(branch_bridge_added=value["branch_bridge_added"],
                           complete_center_tensors=value["complete_center_tensors"],
                           changed_tensors=list(value["potentially_changed_tensors"]),
                           unchanged_tensor_count=len(value["exactly_fixed_tensors"]),
                           runtime_family_admitted=journal["runtime_family_admitted"],
                           floating_point_bridge_established=journal["floating_point_bridge_established"],
                           image_output_linf=value["modalities"]["image"]["output_linf"],
                           speech_output_linf=value["modalities"]["speech"]["output_linf"],
                           image_masked_mse=value["modalities"]["image"]["masked_mse_error"],
                           speech_masked_mse=value["modalities"]["speech"]["masked_mse_error"],
                           terminal_error=value["original_preferred_terminal_error"])
        elif "row_0_status" in expected:
            mapping["row_0_status"] = journal["rows"]["image"][0]["status"]
    else:
        mapping = dict(value or {})
        mapping["status"] = journal["status"]
        if "words_completed" in journal:
            mapping["words_completed"] = journal["words_completed"]
    for key, wanted in expected.items():
        if key in ("important", "type", "message"):
            continue
        check(key in mapping and wire(mapping[key]) == wire(wanted), "fixed expected " + key)

primary = None
active = None
try:
    for name, expected in CONTRACT["files"].items():
        report["sources_before"][name] = pin(ROOT/name)
        check(report["sources_before"][name] == expected, "source before " + name)
    report["interpreter_before"] = pin(Path(sys.executable).resolve())
    check(report["interpreter_before"] == CONTRACT["interpreter"], "interpreter")
    durable("START.json", {"status": "STARTED", "sources": report["sources_before"],
                           "contract_sha256": sys.argv[1], "calls": 16})
    spec = decode(json.loads((ROOT/"FIXED_SPEC.json").read_bytes()))
    check(spec["calls"] == {"total": 16, "normal": 11, "refused": 5,
                           "terminal": 6, "rms": 5, "near_pair": 5}, "fixed counts")
    cases = spec["cases"]
    check([c["id"] for c in cases] == ["D%02d" % i for i in range(1, 7)] +
          ["G%02d" % i for i in range(1, 6)] + ["C%02d" % i for i in range(1, 6)], "fixed case order")
    binding = (ROOT/"ORIGINAL_CONTEXT_BINDING.json").read_bytes()
    sys.path.insert(0, str(ROOT))
    import hcsn_influence_bounds as candidate
    for case in cases:
        journal = {}
        active = {"id": case["id"], "api": case["api"], "status": "STARTED",
                  "journal": journal, "result": None, "error": None}
        report["active_case"] = active
        expected = case["expected"]
        arguments = None
        if case["api"] == "terminal_affine_box":
            raw = binding
            if "binding_mutation" in case:
                mutation = case["binding_mutation"]
                check(mutation == {"operation": "xor_byte", "offset": 0, "value": 1,
                                   "preserve_size": True}, "fixed wrong-binding mutation")
                raw = bytes([binding[0] ^ 1]) + binding[1:]
            rows = radii(case["row_inputs"])
            arguments = (raw, rows, case["valid_speech_length"], journal)
        elif case["api"] == "rms32_word_box":
            anchor = bytes.fromhex(case["anchor"]["little_endian_word_hex"]) * case["anchor"]["repeat"]
            check(len(anchor) == case["anchor"]["total_bytes"] == 256, "synthetic anchor")
            arguments = (anchor, case["radius"], case["lower_rms"], case["lipschitz"],
                         case["normalized_bound"], journal)
        elif case["api"] == "near_branch_pair_bound":
            arguments = (tuple(case["hit_interval"]), tuple(case["duration_interval"]),
                         case["delta_ready"], case["delta_hit"], case["delta_duration"], journal)
        else:
            raise ValueError("unknown frozen API")
        report["calls_attempted"] += 1
        try:
            active["result"] = getattr(candidate, case["api"])(*arguments)
        except candidate.InfluenceRefusal as error:
            active["error"] = {"type": type(error).__name__, "message": str(error)}
            check(expected["status"] == "FAILED_OR_REFUSED", "unexpected refusal")
            check(active["error"] == {"type": expected["type"], "message": expected["message"]},
                  "exact declared refusal")
            check(journal["first_error"] == active["error"], "retained refusal")
            active["status"] = "EXPECTED_REFUSAL"
        else:
            check(expected["status"] == "COMPLETE", "expected refusal accepted")
            active["status"] = "COMPLETE"
        observed(expected, active["result"], journal)
        check(journal["model_calls"] == journal["risk_calls"] == journal["H_calls"] ==
              journal["sqrt_calls"] == journal["private_parameter_words_read"] == 0,
              "no hidden scientific calls")
        report["tail_rows_started"] += journal.get("rows_started", 0)
        report["tail_rows_completed"] += journal.get("rows_completed", 0)
        report["rms_words_completed"] += journal.get("words_completed", 0)
        if case["api"] == "terminal_affine_box" and active["status"] == "COMPLETE":
            for kind in ("image", "speech"):
                for index, row in enumerate(journal["rows"][kind]):
                    check(row["index"] == index and row["status"] == "COMPLETE", "complete ordered row")
                    check(row["weight_l1"] == rows[kind]["weight_l1"][index] and
                          row["bias_abs"] == rows[kind]["bias_abs"][index], "declared row budgets")
                    valid = kind == "image" or index < case["valid_speech_length"]
                    check(row["included_in_original_quality"] == valid, "original quality mask")
            if case["id"] == "D04":
                check(all(row["output_error"] == Q(1,16) and
                          not row["included_in_original_quality"]
                          for row in journal["rows"]["speech"][33:]), "nonzero suffix retained")
        artifact = durable("CASE_" + case["id"] + ".json", active)
        report["cases"].append({"id": case["id"], "status": active["status"], "artifact": artifact,
                                "error": active["error"], "result": active["result"]})
        report.pop("active_case")
        active = None
    check(report["calls_attempted"] == 16 and len(report["cases"]) == 16, "exact calls")
    check(sum(c["status"] == "COMPLETE" for c in report["cases"]) == 11, "11 complete")
    check(sum(c["status"] == "EXPECTED_REFUSAL" for c in report["cases"]) == 5, "5 refusals")
    check(report["tail_rows_started"] == 19521 and report["tail_rows_completed"] == 19520, "actual tail prefixes")
    check(report["rms_words_completed"] == 160, "actual synthetic words")
    check("torch" not in sys.modules, "no Torch import")
    report["status"] = "PASS"
except BaseException as error:
    primary = error
    report["status"] = "FAILED"
    report["first_error"] = {"type": type(error).__name__, "message": str(error)}
finally:
    for name, expected in CONTRACT["files"].items():
        try:
            report["sources_after"][name] = pin(ROOT/name)
            if report["sources_after"][name] != expected:
                raise RuntimeError("source changed")
        except BaseException as error:
            report["after_errors"].append({"path": name, "type": type(error).__name__, "message": str(error)})
    try:
        report["interpreter_after"] = pin(Path(sys.executable).resolve())
        report["contract_after"] = pin(ROOT/"INPUT_CONTRACT.json")
        if report["interpreter_after"] != CONTRACT["interpreter"] or report["contract_after"]["sha256"] != sys.argv[1]:
            raise RuntimeError("interpreter or contract changed")
    except BaseException as error:
        report["after_errors"].append({"path": "interpreter/contract", "type": type(error).__name__, "message": str(error)})
    if report["after_errors"]:
        report["status"] = "FAILED"
        if report["first_error"] is None:
            report["first_error"] = report["after_errors"][0]
    if active is not None:
        try:
            retained = durable("UNEXPECTED_PARTIAL_CASE.json", active)
            report["active_case"] = {"id": active["id"], "artifact": retained}
        except BaseException as error:
            report["partial_retention_error"] = {"type": type(error).__name__, "message": str(error)}
            if primary is None:
                primary = error
            report["active_case"] = {"id": active["id"], "status": "RETENTION_FAILED"}
    report["elapsed_microseconds"] = int((time.monotonic()-START)*1000000)
    receipt = None
    try:
        receipt = durable("RESULT.json", report, final=True)
    except BaseException as error:
        report["status"] = "FAILED"
        report["final_retention_error"] = {"type": type(error).__name__, "message": str(error)}
        if primary is None:
            primary = error
            if report["first_error"] is None:
                report["first_error"] = report["final_retention_error"]
    summary = {"status": report["status"], "calls": report["calls_attempted"],
               "checks_passed": report["checks_passed"], "checks_attempted": report["checks_attempted"],
               "tail_rows_completed": report["tail_rows_completed"],
               "rms_words_completed": report["rms_words_completed"], "result": receipt,
               "first_error": report["first_error"], "final_retention_error": report.get("final_retention_error")}
    try:
        print(json.dumps(summary, sort_keys=True), flush=True)
    except BaseException as error:
        if primary is None:
            primary = error
        try:
            os.write(2, (json.dumps(summary, sort_keys=True) + "\n").encode())
        except BaseException:
            pass
if primary is not None:
    raise primary
if report["status"] != "PASS":
    raise SystemExit(1)
