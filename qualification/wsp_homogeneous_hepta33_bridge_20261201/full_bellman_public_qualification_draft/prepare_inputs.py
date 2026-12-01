"""DRAFT once-only preparation of the two predeclared public byte fixtures.
No native compile, reference evaluation, model, prior experiment, RNG or provider.
"""
import argparse
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
from phase_io import (CASES, Journal, PhaseBudget, fresh_directory, json_bytes,
                      load_protocol, pin, save)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--output", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha", required=True)
    args = parser.parse_args()
    budget = PhaseBudget()
    output = None
    journal = None
    prefix = {"phase": "protocol", "case_attempted": None, "case_returned": None,
              "cases_attempted": 0, "cases_returned": 0, "files_returned": 0,
              "files_retained": 0, "retained": {}, "error": None, "complete": False}
    try:
        protocol, protocol_pin = load_protocol(args.protocol, args.protocol_sha, "prepare", budget)
        output = fresh_directory(Path(args.output))
        journal = Journal(output / "PREPARATION_JOURNAL.jsonl", 1 << 20, 131072, budget)
        journal.append("preparation_intent", {
            "protocol": protocol_pin, "cases": list(CASES), "source_bindings_complete": True,
            "native_or_reference_calls": 0})
        builder = importlib.import_module("public_fixture")
        if Path(builder.__file__).absolute() != HERE / "public_fixture.py":
            raise ValueError("FIXTURE_MODULE_ORIGIN")
        for name in CASES:
            prefix["phase"] = "construct_public_bytes"
            prefix["case_attempted"] = name
            prefix["cases_attempted"] += 1
            budget.check("PUBLIC_CASE_CONSTRUCTION_BEGIN", dict(prefix))
            returned = builder.make_case(name)
            prefix["case_returned"] = name
            prefix["cases_returned"] += 1
            prefix["files_returned"] += len(returned)
            # Construction's actual byte returns precede external layout gates.
            case_dir = fresh_directory(output / name)
            prefix["retained"][name] = {}
            for filename, raw in returned.items():
                if not isinstance(filename, str) or Path(filename).name != filename or not isinstance(raw, bytes):
                    raise ValueError("PUBLIC_RETURNED_FILE_TYPE")
                observed = save(case_dir / filename, raw, 131072)
                prefix["retained"][name][filename] = observed
                prefix["files_retained"] += 1
                journal.append("public_file_retained", {
                    "case": name, "filename": filename, "pin": observed,
                    "files_retained": prefix["files_retained"]})
            expected = {"CAPSULE.bin", "ROOT_WORDS.bin", "MODEL_DEFINITION.json",
                        "PUBLIC_DEFINITION.json", "INITIAL_CONTROLLER.json", "INPUT_MANIFEST.json"}
            if (set(returned) != expected or len(returned["CAPSULE.bin"]) != 52894
                    or len(returned["ROOT_WORDS.bin"]) != 272):
                raise ValueError("RETURNED_PUBLIC_LAYOUT")
            budget.check("PUBLIC_CASE_AFTER_RETENTION", {"case": name, "pins": prefix["retained"][name]})
        if (prefix["cases_returned"] != 2 or prefix["files_returned"] != 12
                or prefix["files_retained"] != 12):
            raise ValueError("PUBLIC_PREPARATION_CENSUS")
        prefix["phase"] = "complete"
        prefix["complete"] = True
        save(output / "PREPARATION_PREFIX.json", json_bytes(prefix), 1 << 20)
        journal_pin = journal.finish()
        budget.check("PREPARATION_AFTER_ALL_INPUTS_AND_PREFIX_RETAINED")
        result = {"schema": "hepta33-public-input-preparation-v1", "status": "COMPLETE",
                  "protocol": protocol_pin, "cases": list(CASES), "files": prefix["retained"],
                  "journal": journal_pin, "case_count": 2, "file_count": 12,
                  "cost_before_final_receipt": budget.observed(),
                  "native_calls": 0, "reference_calls": 0, "original_private_inputs": 0,
                  "final_receipt_write_and_exit_observed_by_outer_owner": True}
        result_pin = save(output / "PREPARATION_RESULT.json", json_bytes(result), 1 << 20)
        print(json.dumps({"status": "COMPLETE", "result": result_pin}, sort_keys=True), flush=True)
        return 0
    except BaseException as error:
        prefix["error"] = {"type": type(error).__name__, "message": str(error)}
        prefix["complete"] = False
        result = {"schema": "hepta33-public-input-preparation-v1", "status": "FAILED_WITH_PREFIX",
                  "prefix": prefix, "budget_last": budget.last,
                  "observed": budget.observed(), "retry_authorized": False}
        if journal is not None:
            journal.close_failed()
        if output is not None:
            try:
                save(output / "PREPARATION_FAILURE.json", json_bytes(result), 1 << 20)
            except BaseException as secondary:
                result["secondary_retention_error"] = {"type": type(secondary).__name__, "message": str(secondary)}
        print(json.dumps({"status": result["status"], "error": prefix["error"],
                          "secondary_retention_error": result.get("secondary_retention_error"),
                          "retry_authorized": False}, sort_keys=True), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
