"""Bounded saved-data once entry. Never imports a scientific candidate."""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_io import Audit, OUTPUT_CAP, PROFILE, ZIP_SHA, archive, match_pin, normal, pin
from audit_stream import read_stream
from saved_words import same_json_words, sha, strict_json

SOURCE_MF_SHA = "d1af10f8189fbb926662fc2531e655091a427411e1146154ff5cee508c80eaf2"
ENTRY_SHA = "5b5a37a1ca6226700c6b5c0ab7170e4cf80ea7a7fdda5ff7e5d4591f0ed66286"


def sources(a, small, receipt, inputs):
    runtime = strict_json(inputs["runtime_manifest"])
    a.check(sha(inputs["source_manifest"]) == SOURCE_MF_SHA, "Frozen full source manifest")
    a.check(len(runtime["members"]) == 7, "Seven runtime modules")
    before = strict_json(small["SOURCE_BEFORE.json"])
    after = strict_json(small["SOURCE_AFTER.json"])
    a.check(small["SOURCE_BEFORE.json"] == small["SOURCE_AFTER.json"], "Exact before/after originals")
    a.check(same_json_words(before["expected_runtime_manifest"], runtime), "Actual runtime manifest")
    a.check([x["name"] for x in before["members"]] == [x["name"] for x in runtime["members"]], "Source order")
    for observed, expected in zip(before["members"], runtime["members"]):
        a.check(observed["bytes"] == expected["bytes"] and observed["sha256"] == expected["sha256"]
                and match_pin(small["source/" + expected["name"]], expected), "Actual source " + expected["name"])
    a.check(before["entry"]["bytes"] == 136928 and before["entry"]["sha256"] == ENTRY_SHA
            and match_pin(small["source/ENTRY.original.py"], before["entry"])
            and small["source/ENTRY.original.py"] == inputs["entry"], "Original entry")
    for key, member in (("source_before", "SOURCE_BEFORE.json"), ("source_after", "SOURCE_AFTER.json"),
                        ("complete_original_result", "RESULT.json")):
        a.check(match_pin(small[member], receipt[key]), "Receipt to original " + key)
    a.check(match_pin(inputs["public_result"], receipt["public_result"])
            and inputs["public_result"] == small["RESULT.json"], "Both complete public RESULT originals")
    a.check(same_json_words(before, after), "Whole source inventory stable")


def run(a, binding_path, archive_path):
    raw = Path(binding_path).read_bytes()
    binding = strict_json(raw)
    a.write("BINDING.original.json", raw)
    a.check(binding["schema"] == "ndu.portable.saved-data-audit.binding.v1"
            and binding["scope"] == "saved-data-only" and binding["science_execution_authorized"] is False,
            "Readonly once contract")
    inputs, before = {}, {}
    for label, expected in binding["inputs"].items():
        path = Path(expected["path"])
        data = path.read_bytes()
        a.check(match_pin(data, expected), "Immutable input " + label)
        inputs[label], before[label] = data, pin(path)
        a.write("inputs/" + label + ".original", data)
    source_before = {p.name: pin(p) for p in sorted(Path(__file__).parent.glob("*.py"))}
    a.check(set(source_before) == set(binding["reader_sources"]), "Exact reader modules")
    for name, expected in binding["reader_sources"].items():
        a.check(source_before[name]["bytes"] == expected["bytes"]
                and source_before[name]["sha256"] == expected["sha256"], "Frozen reader " + name)
        a.write("source/" + name, Path(source_before[name]["path"]).read_bytes())
    a.json("SOURCE_BEFORE.json", source_before)
    receipt = strict_json(inputs["receipt"])
    a.check(receipt["schema"] == "ndu.portable-controlled-raw-state.execution-receipt.v1"
            and receipt["profile"] == PROFILE and receipt["execution_revision"] == "v1r2"
            and receipt["passed"] is True and receipt["primary_error"] is None
            and receipt["closing_errors"] == [] and receipt["closing_deadline_expired"] is False
            and receipt["no_automatic_retry"] is True, "Original successful receipt")
    normal_report = normal(a, inputs)
    small = archive(a, archive_path, receipt)
    sources(a, small, receipt, inputs)
    close = strict_json(small["STORE_CLOSE.json"])
    a.check(same_json_words(close, receipt["store_close"])
            and match_pin(small["records/INDEX.json"], close["index"]), "Store/index identity")
    result, stream, selected = read_stream(a, archive_path, small, receipt)
    process = strict_json(small["PROCESS.json"])
    env = strict_json(small["ENVIRONMENT.json"])
    a.check(process["primary_error"] is None and process["closing_errors_before_archive"] == []
            and process["automatic_retry"] is False and process["original_total_deadline_seconds"] == 540,
            "Original process closing scope")
    a.check(env["float_radix"] == 2 and env["float_mantissa"] == 53 and env["float_bytes"] == 8
            and env["network_model_native_calls"] == 0 and env["limits"]["CPU"] == [500, 540]
            and env["limits"]["AS"] == [536870912, 536870912], "Actual binary64 environment/inner limits")
    a.check(receipt["elapsed_seconds"] < receipt["closing_deadline_seconds_from_entry"] <= 540
            and process["math_wall_seconds"] <= 480, "Saved timing fields inside declared limits")
    after = {label: pin(expected["path"]) for label, expected in binding["inputs"].items()}
    source_after = {p.name: pin(p) for p in sorted(Path(__file__).parent.glob("*.py"))}
    a.check(before == after and source_before == source_after, "Reader/control inputs unchanged")
    a.check(pin(archive_path)["sha256"] == ZIP_SHA, "Original ZIP unchanged after complete audit")
    a.json("INPUTS_BEFORE_AFTER.json", {"before": before, "after": after})
    a.json("SOURCE_AFTER.json", source_after)
    a.json("ORIGINAL_PROCESS_ENVIRONMENT.json", {"process": process, "environment": env})
    report = {"schema": "ndu.portable.independent-saved-data-audit.v1", "passed": True,
              "normal": normal_report, "archive": pin(archive_path), "frames": 11084,
              "calls": 5537, "returns": 5537, "snapshots": 10, "checks": a.checks,
              "check_groups": dict(a.groups),
              "selected_returns": {k: v["files"]["frame"] for k, v in selected.items()
                                   if int(k) in (11078, 11080, 11082)},
              "original_result_sha256": sha(small["RESULT.json"]),
              "original_source_manifest_sha256": SOURCE_MF_SHA,
              "scope": "Serialization, byte custody, saved fields and integer-count joins only",
              "new_model_DP_gradient_exp_log_calls": 0, "candidate_imports": 0,
              "scientific_matrix_reruns": 0, "scientific_claims_recomputed": False,
              "whole_IEEE_graph_or_reference_regret_certified": False}
    a.json("RESULT.json", report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    # Absolute cutoff covers reads, writes, exception preservation, flush and OS exit.
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, 120)
    resource.setrlimit(resource.RLIMIT_CPU, (100, 110))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 ** 2, 512 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    out = Path(args.output).resolve()
    out.mkdir()
    a = Audit(out)
    failure = None
    try:
        run(a, args.binding, args.archive)
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
                   "checks_completed_before_failure": a.checks, "no_automatic_retry": True}
        a.json("FAILURE.json", failure)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    a.json("PROCESS.json", {"passed": failure is None, "exit_code": 0 if failure is None else 1,
        "wall_seconds": time.monotonic() - started, "cpu_user_seconds": usage.ru_utime,
        "cpu_system_seconds": usage.ru_stime, "max_rss_KiB": usage.ru_maxrss,
        "limits": {"wall_seconds": 120, "CPU": [100, 110], "AS_bytes": 536870912,
                   "output_bytes": OUTPUT_CAP}, "new_scientific_calls": 0})
    print(json.dumps({"passed": failure is None, "checks": a.checks, "output": str(out)}, sort_keys=True), flush=True)
    os._exit(0 if failure is None else 1)


if __name__ == "__main__":
    main()
