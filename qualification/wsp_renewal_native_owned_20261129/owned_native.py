"""One existing supervised group; final native qualification uses 180/240."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import sys
import time

START = time.monotonic()

CAP = 32 << 20

def read(path, expected=None, cap=CAP):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("source symlink")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or (expected is not None and hashlib.sha256(raw).hexdigest() != expected):
        raise ValueError("complete source identity")
    return raw

def qualify(process, result):
    cost = process.get("scientific_cpu_seconds")
    wall = process.get("scientific_wall_seconds")
    finite = lambda x: type(x) in (int, float) and math.isfinite(x) and x >= 0
    owner_ok = (process.get("terminal") == "SUCCEEDED"
        and process.get("child_exit_code") == 0 and process.get("child_signal") is None
        and process.get("child_reaped") is True and process.get("cleanup_certain") is True
        and process.get("process_group_terminated") is True
        and process.get("scientific_cost_complete") is True
        and finite(cost) and cost <= 180 and finite(wall) and wall <= 240)
    complete = (type(result) is dict and result.get("complete") is True
        and result.get("cleanup_certain") is True
        and result.get("native_child_launch_attempts") == 5
        and type(result.get("records")) is list and len(result["records"]) == 5)
    diagnostic = owner_ok and complete
    return diagnostic, diagnostic and result.get("all_pass") is True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument("request_sha256")
    parser.add_argument("owner_protocol_sha256")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol = json.loads(read(root / "OWNER_PROTOCOL.json", args.owner_protocol_sha256, 65536))
    if protocol["status"] != "FROZEN_FOR_ONE_NATIVE_DIAGNOSTIC":
        raise ValueError("owner adapter review/seal incomplete")
    for name, expected in protocol["local_sources"].items():
        read(root / name, expected)
    request_raw = read(args.request, args.request_sha256, 65536)
    request = json.loads(request_raw)
    required = {"schema", "owned_root", "process", "entry", "program", "profile",
                "numeric_helper", "numeric_reader_sha256", "data", "native", "protocol_sha256"}
    if set(request) != required or request["schema"] != "hepta-native-parity-owned-request-v1":
        raise ValueError("fixed native request schema")
    for key in ("process", "entry", "program", "profile", "numeric_helper", "native"):
        if set(request[key]) != {"path", "sha256"} or request[key]["sha256"] != protocol["pins"][key]:
            raise ValueError("fixed input pin " + key)
        read(request[key]["path"], request[key]["sha256"])
    if request["protocol_sha256"] != protocol["native_protocol_sha256"]:
        raise ValueError("native protocol")
    if request["numeric_reader_sha256"] != protocol["numeric_reader_sha256"]:
        raise ValueError("numeric reader")
    profile = json.loads(read(request["profile"]["path"], request["profile"]["sha256"]))
    if Path("/proc/sys/kernel/random/boot_id").read_text().strip() != profile["boot_id"]:
        raise ValueError("qualified boot changed")
    executable = Path(sys.executable).resolve(strict=True)
    read(executable, profile["numeric_capsule"]["python_executable_sha256"])
    spec = importlib.util.spec_from_file_location("_native_owned_process", request["process"]["path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    provenance = dict(schema="hepta-native-parity-launch-binding-v1",
        request_sha256=args.request_sha256, owner_protocol_sha256=args.owner_protocol_sha256,
        native_protocol_sha256=request["protocol_sha256"], native_elf_sha256=request["native"]["sha256"],
        profile_sha256=request["profile"]["sha256"], entry_source_sha256=request["entry"]["sha256"],
        supervised_envelope="Unmodified qualified 480/540 owner, with a 240-wall call and child CPU lowered to 180/185",
        native_semantic_identity=protocol["semantic_identity"])
    launch, process = module.supervise([str(executable), "-B", request["entry"]["path"],
        args.request, args.request_sha256, args.owner_protocol_sha256], request["owned_root"], provenance,
        environment=dict(os.environ), run_wall=240, cleanup_wall=30)
    result, result_pin, error, summary_pin, archive_check = None, None, None, None, None
    def whole_budget():
        own = resource.getrusage(resource.RUSAGE_SELF)
        child = process.get("scientific_cpu_seconds")
        total = None if child is None else own.ru_utime+own.ru_stime+child
        wall = time.monotonic()-START
        if total is None or total > 180 or wall > 240:
            raise TimeoutError("complete owner and scientific budget")
        return {"cpu_seconds": total, "wall_seconds": wall,
            "scope": "Cumulative owner CPU plus complete scientific waited CPU; wall begins after owner stdlib imports."}
    try:
        raw = read(Path(request["owned_root"]) / "attempt/RESULT.json")
        result = json.loads(raw)
        result_pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        archive_path = root/"native_artifacts.py"
        read(archive_path, protocol["local_sources"]["native_artifacts.py"])
        archive_spec = importlib.util.spec_from_file_location("_native_archive_owner", archive_path)
        archive = importlib.util.module_from_spec(archive_spec)
        archive_spec.loader.exec_module(archive)
        summary_raw = read(Path(request["owned_root"])/"SUMMARY.json")
        summary = json.loads(summary_raw)
        summary_pin = {"bytes": len(summary_raw), "sha256": hashlib.sha256(summary_raw).hexdigest()}
        if summary["native_protocol_sha256"] != request["protocol_sha256"] or summary["artifacts"]["RESULT.json"] != result_pin:
            raise ValueError("delivery/native result identity")
        archive_check = archive.verify(request["owned_root"], summary, whole_budget)
        if result["protocol_sha256"] != request["protocol_sha256"] or result["semantic_identity"] != protocol["semantic_identity"]:
            raise ValueError("scientific result identity")
    except Exception as exc:
        error = type(exc).__name__ + ": " + str(exc)
        result = None
    diagnostic, parity = qualify(process, result)
    whole_cost = None
    try:
        whole_cost = whole_budget()
    except Exception as exc:
        error = error or type(exc).__name__ + ": " + str(exc)
        diagnostic = parity = False
    if archive_check is None or error is not None:
        diagnostic = parity = False
    usage = resource.getrusage(resource.RUSAGE_SELF)
    final = dict(schema="hepta-native-parity-owned-final-v1",
        request_sha256=args.request_sha256, owner_protocol_sha256=args.owner_protocol_sha256,
        native_protocol_sha256=request["protocol_sha256"], native_elf_sha256=request["native"]["sha256"],
        original_process_result=process, result=result_pin, result_read_error=error,
        summary=summary_pin, archive_crosscheck=archive_check, whole_cost=whole_cost,
        native_owner_qualified=diagnostic, numeric_parity_qualified=parity,
        qualification_requires="Same immutable original h owner terminal exit0 plus this receipt and complete archive; the in-file boolean alone is insufficient",
        actual_owner_cpu_cumulative=usage.ru_utime + usage.ru_stime,
        no_automatic_retry=True, no_original_study_changes=True,
        fresh_quality_claim=False, production_promotions=0)
    module.write(Path(request["owned_root"]) / "NATIVE_OWNER_FINAL.json", final)
    if diagnostic:
        whole_budget()
    print(json.dumps({"native_owner_qualified": diagnostic,
        "numeric_parity_qualified": parity, "result": result_pin}, sort_keys=True))
    return 0 if diagnostic else 1

if __name__ == "__main__":
    raise SystemExit(main())
