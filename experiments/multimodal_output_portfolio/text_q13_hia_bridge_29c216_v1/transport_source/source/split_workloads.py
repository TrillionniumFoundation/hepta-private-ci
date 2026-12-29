"""Fixed post-qualification transport: two 376-case originals -> four 188.

Source-only delivery. This program never imports the qualifier or Core,
quantizes a number, evaluates a case, or invokes HIA/model/codec/network.
Run only after the root admits the complete original qualification result.
"""
from pathlib import Path
import base64
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import traceback

QUALIFICATION_MF = {"bytes": 20020, "sha256": "b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871"}
PLAN_SCHEMA = "ndu.text-q13-hia.fixed-workload-transport-binding.v1"
WORKLOAD_SCHEMA = "hepta.hia.agent.workload.v1"
PARTS = ((0, 188), (188, 376))
FILE_CAP = 2 * 1024 * 1024
TOTAL_CAP = 16 * 1024 * 1024
UTF8_LIMIT = 65536


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject(value):
    raise ValueError("non-integer or nonstandard JSON workload token: " + value)


def loads(raw, *, workload=False):
    kwargs = {"object_pairs_hook": unique, "parse_constant": reject}
    if workload:
        kwargs["parse_float"] = reject
    return json.loads(raw, **kwargs)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_regular(path):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > FILE_CAP:
        raise ValueError("bounded regular source file required")
    raw = path.read_bytes()
    if len(raw) != info.st_size:
        raise ValueError("source length changed during read")
    return raw


class Output:
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.root.mkdir(exist_ok=False)
        sync_dir(self.root.parent)
        self.members = []
        self.total = 0

    def write(self, name, raw):
        if type(raw) is not bytes or "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("one plain output filename and complete bytes")
        if len(raw) > FILE_CAP or self.total + len(raw) > TOTAL_CAP or len(self.members) >= 64:
            raise ValueError("fixed transport output budget")
        path = self.root / name
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        sync_dir(self.root)
        if path.read_bytes() != raw:
            raise IOError("complete transport file readback differs")
        item = {"path": name, **pin(raw)}
        self.members.append(item)
        self.total += len(raw)
        return item

    def json(self, name, value):
        return self.write(name, encode(value))


def descriptor(value):
    if type(value) is not dict or set(value) != {"path", "bytes", "sha256"}:
        raise ValueError("exact actual input descriptor; templates are not admitted")
    if (type(value["path"]) is not str or not Path(value["path"]).is_absolute()
            or type(value["bytes"]) is not int or not 0 <= value["bytes"] <= FILE_CAP
            or type(value["sha256"]) is not str or len(value["sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in value["sha256"])):
        raise ValueError("actual path/length/SHA required")
    return value


def read_input(value, name, out, progress):
    value = descriptor(value)
    progress["stage"] = "read " + name
    raw = read_regular(value["path"])
    # Preserve returned bytes, including a wrong identity, before the gate.
    saved = out.write(name, raw)
    comparison = {"source": value, "retained": saved,
                  "identity_equal": pin(raw) == {k: value[k] for k in ("bytes", "sha256")}}
    out.json(name + ".IDENTITY.json", comparison)
    if comparison["identity_equal"] is not True:
        raise ValueError("complete saved input identity differs: " + name)
    return raw


def validate_workload(value):
    if (type(value) is not dict or set(value) != {"schema", "cases", "warmup_iterations", "repetitions"}
            or value["schema"] != WORKLOAD_SCHEMA or type(value["cases"]) is not list
            or len(value["cases"]) != 376 or type(value["warmup_iterations"]) is not int
            or value["warmup_iterations"] != 0 or type(value["repetitions"]) is not int
            or value["repetitions"] != 1):
        raise ValueError("original fixed 376-case workload v1")
    for case in value["cases"]:
        if (type(case) is not dict or set(case) != {"function", "arguments", "expected"}
                or case["function"] != "text_q13" or type(case["arguments"]) is not list
                or len(case["arguments"]) != 6 or type(case["expected"]) is not dict
                or set(case["expected"]) != {"status", "values"}
                or case["expected"]["status"] != "returned"
                or type(case["expected"]["values"]) is not list
                or len(case["expected"]["values"]) != 1):
            raise ValueError("original six-argument one-u64-return case")
        if any(type(x) is not int or not 0 <= x < 1 << 64
               for x in case["arguments"] + case["expected"]["values"]):
            raise ValueError("exact unsigned integer tokens, never float/bool")


def admit_controls(plan, result, receipt, result_raw):
    if (type(plan) is not dict or set(plan) != {"schema", "qualification_source_manifest",
            "qualification_result", "qualification_receipt", "workloads"}
            or plan["schema"] != PLAN_SCHEMA or plan["qualification_source_manifest"] != QUALIFICATION_MF):
        raise ValueError("this exact frozen qualifier and explicit actual binding")
    if (receipt.get("schema") != "ndu.text-q13-hia.once-receipt.v1"
            or receipt.get("passed") is not True or receipt.get("error") is not None
            or receipt.get("science_result") is not True or receipt.get("retry") is not False
            or receipt.get("source_manifest") != QUALIFICATION_MF):
        raise ValueError("complete successful original qualification receipt required")
    normal = receipt["normal"]
    if (normal["exit_code"] != 0 or normal["timed_out"] is not False
            or normal["stream_exceeded"] is not False or normal["stderr"]["bytes"] != 0
            or normal["stdout"]["bytes"] > 1 << 20):
        raise ValueError("original complete local process outcome")
    preservation = receipt["preservation"]
    if preservation.get("all_member_sha_eof_crc_checked") is not True:
        raise ValueError("original complete archive readback is required")
    members = preservation["members"]
    inventory = {item["path"]: {k: item[k] for k in ("bytes", "sha256")} for item in members}
    if (len(inventory) != len(members) or preservation["member_count"] != len(members)
            or inventory.get("science/RESULT.json") != pin(result_raw)):
        raise ValueError("original archived result identity")
    if (result.get("schema") != "ndu.text-q13-hia.qualification-result.v1"
            or result.get("status") != "PASSED" or result.get("passed") is not True
            or result.get("error") is not None or result.get("classes_completed") != 752
            or result.get("groups_completed") != 8 or result["source_before"]["source_manifest"] != QUALIFICATION_MF):
        raise ValueError("all fixed original classes and margins must have completed")
    counts = result["counts"]
    if any(counts[k] != v for k, v in {"requests": 763, "returns": 763, "failed_calls": 0, "failed_checks": 0}.items()):
        raise ValueError("original success-path counts")
    if type(plan["workloads"]) is not list or len(plan["workloads"]) != 2:
        raise ValueError("exactly two actual original workload pins")
    if type(result["workloads"]) is not list or len(result["workloads"]) != 2:
        raise ValueError("both original workloads retained in result")
    for i in range(2):
        chosen, actual = plan["workloads"][i], result["workloads"][i]
        if type(chosen) is not dict or set(chosen) != {"row", "file"} or chosen["row"] != i or actual["row"] != i:
            raise ValueError("fixed row order")
        selected_pin = descriptor(chosen["file"])
        expected_pin = {k: selected_pin[k] for k in ("bytes", "sha256")}
        if (actual["workload"]["path"] != "WORKLOAD_ROW%d.v1.json" % i
                or {k: actual["workload"][k] for k in ("bytes", "sha256")} != expected_pin
                or inventory.get("science/WORKLOAD_ROW%d.v1.json" % i) != expected_pin):
            raise ValueError("same complete workload in result, archive and transport binding")
    return {"qualifier_manifest": QUALIFICATION_MF, "archive_identity": preservation["archive"],
            "archive_reopened_by_this_adapter": False,
            "root_admits_external_normal_and_archive_separately": True}


def main(binding_path, output_path):
    out = Output(output_path)
    started = time.monotonic()
    progress = {"stage": "started", "parts_completed": []}
    error = None
    source = Path(__file__).resolve()
    source_raw = read_regular(source)
    out.write("split_workloads.source.py", source_raw)
    def stop(*_):
        raise TimeoutError("fixed 30-second transport wall ceiling")
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(30)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    admission = None
    try:
        raw_plan = read_regular(binding_path)
        out.write("BINDING.original.json", raw_plan)
        plan = loads(raw_plan)
        # These are already saved result/receipt files, not a new execution.
        raw_result = read_input(plan["qualification_result"], "QUALIFICATION_RESULT.original.json", out, progress)
        raw_receipt = read_input(plan["qualification_receipt"], "QUALIFICATION_RECEIPT.original.json", out, progress)
        result, receipt = loads(raw_result), loads(raw_receipt)
        admission = admit_controls(plan, result, receipt, raw_result)
        out.json("ADMISSION.json", admission)
        for row in range(2):
            raw = read_input(plan["workloads"][row]["file"], "WORKLOAD_ROW%d.original.json" % row, out, progress)
            original = loads(raw, workload=True)
            validate_workload(original)
            if encode(original) != raw:
                raise ValueError("original qualifier's canonical integer JSON bytes required")
            recovered = []
            for part, (begin, end) in enumerate(PARTS):
                progress["stage"] = "split row%d part%d" % (row, part)
                selected = original["cases"][begin:end]
                target = {"schema": WORKLOAD_SCHEMA, "cases": selected,
                          "warmup_iterations": 0, "repetitions": 1}
                encoded = encode(target)
                stem = "WORKLOAD_ROW%d_PART%d.v1" % (row, part)
                retained = out.write(stem + ".json", encoded)
                restored = loads(read_regular(out.root / retained["path"]), workload=True)
                # All u64 values are copied/compared. None is evaluated.
                equality = (restored == target and restored["cases"] == selected
                            and all(encode(a) == encode(b) for a, b in zip(restored["cases"], selected, strict=True)))
                transport = base64.b64encode(encoded)
                b64pin = out.write(stem + ".base64.txt", transport)
                checks = {"case_count": len(selected) == 188,
                          "UTF8_character_and_byte_cap": len(encoded) == len(encoded.decode("ascii")) <= UTF8_LIMIT,
                          "generic_u64_source_bound": len(encoded) <= 43141,
                          "base64_text_cap": len(transport) <= 57524 < UTF8_LIMIT,
                          "exact_original_case_order_and_values": equality,
                          "base64_exact_roundtrip": base64.b64decode(transport, validate=True) == encoded}
                report = {"row": row, "part": part, "original_indices": [begin, end],
                          "original_file": pin(raw), "workload": retained,
                          "base64_transport": b64pin, "checks": checks}
                out.json(stem + ".CHECKS.json", report)
                progress["parts_completed"].append(report)
                if not all(checks.values()):
                    raise ValueError("fixed split transport gate; no automatic resizing")
                recovered.extend(restored["cases"])
            if recovered != original["cases"]:
                raise ValueError("two fixed parts must reproduce the complete original row")
        if read_regular(source) != source_raw:
            raise ValueError("adapter source changed")
        progress["stage"] = "complete"
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        out.json("FAILED_PREFIX.json", {"error": error, "progress": progress})
    returned = {"schema": "ndu.text-q13-hia.fixed-workload-transport-result.v1",
                "passed": error is None, "error": error, "admission": admission,
                "parts": progress["parts_completed"], "source": pin(source_raw),
                "elapsed_seconds": time.monotonic() - started,
                "new_qualification_samples": 0, "new_integer_reference_evaluations": 0,
                "quantizer_Core_model_codec_HIA_calls": 0,
                "source_workloads_modified": False, "retry": False}
    out.json("RESULT.json", returned)
    out.json("FILE_MANIFEST.json", {"members": list(out.members)})
    signal.alarm(0)
    print(json.dumps({"passed": returned["passed"], "parts": len(returned["parts"]), "new_samples": 0}))
    return 0 if returned["passed"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: split_workloads.py ACTUAL_BINDING.json NEW_OUTPUT_DIR")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
