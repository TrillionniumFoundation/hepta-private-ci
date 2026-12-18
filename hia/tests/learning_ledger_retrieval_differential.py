"""Execute retained Rust and both native entries with complete guarded byte records."""

import argparse
from collections import Counter
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

from native_archive_admission import admit as admit_archive
from native_producer_admission import admit as admit_source_producer, native_mode

sys.dont_write_bytecode = True

from learning_ledger_append_differential import answers, execute_original, native_call
from learning_ledger_retrieval_cases import cases
import learning_ledger_support as support

MODULE = "learning_ledger_retrieval"
SYMBOL = "codex_hia_" + MODULE
CORE_SHA256 = "049933d6b3aa147b8b04a0287998de04e181fbd6be9e58c545cfcbe1acc121b6"
CATEGORIES = dict(original_decision=2876, capacity_refusal=64, abi_refusal=186)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    configuration, configuration_identity = support.read_json(args.binding, args.sha256)
    args.output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.learning-ledger.retrieval.original-differential.v1", passed=False,
                  commands=[], failure=None, post_errors=[], original_processes_started=0,
                  original_answers_completed=0, original_answers_count_complete=False,
                  native_attempts=0, native_completed=0, native_count_complete=False,
                  product_tests=0, whole_crate_qualified=False, source_or_registry_writes=0)
    before = []
    journal = None
    try:
        support.require(configuration["schema"] == "hepta.learning-ledger.retrieval.current-differential-input.v1",
                        "fixed retrieval differential binding")
        for entry in configuration["inputs"]:
            actual = support.record(entry["path"], entry["sha256"])
            support.require(actual == entry, "complete frozen worker input identity")
            before.append(actual)
        before.append(configuration_identity)
        report["inputs_before"] = before
        values = list(cases())
        manifest, manifest_identity = support.read_json(configuration["case_manifest"])
        support.require(len(values) == len({case.label for case in values}) == manifest["case_count"] == 3126,
                        "complete unique retrieval corpus")
        support.require(dict(Counter(case.category for case in values)) == manifest["categories"] == CATEGORIES,
                        "distinct semantic, capacity and ABI cases")
        payload = bytearray()
        for index, (case, entry) in enumerate(zip(values, manifest["cases"], strict=True)):
            request = case.request()
            actual = dict(index=index, label=case.label, category=case.category, bytes=len(request),
                          sha256=sha(request), git_blob=hashlib.sha1(b"blob " + str(len(request)).encode()
                              + b"\0" + request).hexdigest(),
                          source_bytes=len(case.source), control_bytes=len(case.control),
                          output_capacity=case.capacity)
            support.require(actual == entry, "frozen case input " + case.label)
            payload.extend(request)
        support.require(len(payload) == manifest["total_request_bytes"] == 2715307, "complete framed payload")
        input_path = args.output / "original-batch.stdin"
        with input_path.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        report["original_input"] = support.record(input_path)
        native = configuration["native_build"]
        built, build_identity = support.read_json(native["build"]["path"], native["build"]["sha256"])
        for path in admit_archive(Path(native["build"]["path"]).parent, built):
            before.append(support.record(path))
        if native_mode(built):
            for path in admit_source_producer(Path(native["build"]["path"]).parent, built):
                before.append(support.record(path))
        support.require(build_identity == native["build"] and built["status"] == "built"
                        and built["modules"][MODULE] == native["module"]
                        and native["module"]["core_sha256"] == CORE_SHA256
                        and native["current_manifest_verified"] is True, "current complete native producer")
        command = execute_original(support, "original-batch", [configuration["oracle"], "--batch"],
                                   args.output, report, configuration["environment"],
                                   stdin=report["original_input"]["path"], timeout=60)
        report["original_processes_started"] = 1
        expected = answers(Path(command["stdout"]["path"]).read_bytes(), values)
        report.update(original_answers_completed=len(expected), original_answers_count_complete=True,
                      actual_original_decision_expressions=CATEGORIES["original_decision"],
                      wire_admission_cases=CATEGORIES["abi_refusal"], output_capacity_cases=CATEGORIES["capacity_refusal"],
                      original_output=command["stdout"])
        libraries = configuration["libraries"]
        support.require(len(libraries) == 2 and {row["symbol"] for row in libraries} == {"f0", SYMBOL},
                        "two distinct actual entry points")
        loaded = []
        for row in libraries:
            library = ctypes.CDLL(row["path"])
            function = getattr(library, row["symbol"])
            function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                                 ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64]
            function.restype = ctypes.c_uint64
            loaded.append((row, library, function))
        journal = (args.output / "native-journal.jsonl").open("xb")
        result_codes = Counter()
        request_offset = 0
        for index, (case, original) in enumerate(zip(values, expected, strict=True)):
            admission = dict(original_decision=8, capacity_refusal=0xfffffffe, abi_refusal=0xffffffff)[case.category]
            support.require(original["returned"] == admission, "actual original category admission")
            if case.category == "original_decision":
                result_codes[int.from_bytes(original["output"][:8], "little")] += 1
            for row, library, function in loaded:
                ordinal = report["native_attempts"]
                attempt = dict(kind="attempt", ordinal=ordinal, index=index, label=case.label,
                               category=case.category, symbol=row["symbol"], library_sha256=row["sha256"],
                               request_offset=request_offset, request_bytes=len(case.request()),
                               request_sha256=sha(case.request()), source_hex=case.source.hex(),
                               control_hex=case.control.hex(), capacity=case.capacity,
                               original_offset=original["offset"], original_end=original["end"])
                journal.write((json.dumps(attempt, sort_keys=True) + "\n").encode())
                journal.flush()
                os.fsync(journal.fileno())
                report["native_attempts"] += 1
                observed = native_call(function, case)
                passed = (observed["returned"] == original["returned"]
                          and bytes.fromhex(observed["output_hex"]) == original["output"]
                          and bytes.fromhex(observed["full_output_hex"]) ==
                              b"\xa5" * 64 + original["output"] + b"\xa5" * 64
                          and observed["source_unchanged"] and observed["workspace_unchanged"]
                          and observed["output_guards_unchanged"])
                result = dict(kind="result", ordinal=ordinal, index=index, label=case.label,
                              symbol=row["symbol"], expected_returned=original["returned"],
                              expected_output_hex=original["output"].hex(), actual=observed, passed=passed)
                journal.write((json.dumps(result, sort_keys=True) + "\n").encode())
                journal.flush()
                os.fsync(journal.fileno())
                report["native_completed"] += 1
                support.require(passed, "native/Rust byte mismatch: " + case.label + "/" + row["symbol"])
            request_offset += len(case.request())
        support.require(set(result_codes) == set(range(8)), "original success and all seven error kinds exercised")
        report.update(native_count_complete=True, original_result_codes=dict(result_codes),
                      case_count=len(values), passed=True)
    except BaseException as error:
        report["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        if journal is not None:
            journal.close()
            report["native_journal"] = support.record(args.output / "native-journal.jsonl")
        report["original_processes_started"] = sum(
            isinstance(row.get("pid"), int) and row["pid"] > 0
            for row in report["commands"] if row["label"] == "original-batch")
        try:
            support.recheck(before)
            report["inputs_after"] = [support.record(entry["path"]) for entry in before]
            support.require(report["inputs_before"] == report["inputs_after"], "worker inputs changed")
        except BaseException as error:
            report["post_errors"].append(repr(error))
        if report["post_errors"] or report["failure"] is not None:
            report["passed"] = False
        support.save(args.output / "report.json", report)
    print(json.dumps({key: report[key] for key in ("passed", "original_answers_completed", "native_completed")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
