"""DRAFT single reference process per declared public six-tick case.
Independent exact recursion, inert wire comparison, then the six-state extras
reference in the same process. No native invocation or subprocess is started.
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
from phase_io import (ROOT, CASES, Journal, PhaseBudget, fresh_directory, json_bytes,
                      load_protocol, load_six_inputs, parse_json, pin, regular, save)

REFERENCE_JOURNAL_CAP = 32 << 20
COMPARISON_JOURNAL_CAP = 12 << 20
FAILURE_AND_PREFIX_CAP = 4 << 20


class SmallRecords:
    """Eight MiB shared metadata/failure pool; four MiB reserved for failure."""
    def __init__(self, output):
        self.output = output
        self.bytes = 0
        self.files = {}
        self.current = None

    def save(self, name, raw, cap, failure=False):
        self.current = {"name": name, "pin": pin(raw), "failure_pool": failure}
        ceiling = 8 << 20 if failure else 4 << 20
        if (Path(name).name != name or name in self.files or len(self.files) >= 16
                or self.bytes + len(raw) > ceiling):
            raise ValueError("REFERENCE_SHARED_METADATA_POOL")
        observed = save(self.output / name, raw, min(cap, 4 << 20))
        self.files[name] = observed
        self.bytes += len(raw)
        return observed


class ReferenceRetention:
    def __init__(self, output, budget, small):
        self.output = output
        self.budget = budget
        self.small = small
        self.journal = Journal(output / "REFERENCE_JOURNAL.jsonl",
                               REFERENCE_JOURNAL_CAP, 1 << 20, budget)
        self.locations = {}
        self.failed_event_pin = None

    def refs(self, value):
        """Lossless external references only to already-fsynced whole records."""
        if isinstance(value, dict):
            is_node = {"index", "path", "controller", "mass", "b", "legal",
                       "q", "continuations", "complete"}.issubset(value)
            if is_node and value["complete"] is True and value["index"] in self.locations:
                location = self.locations[value["index"]]
                actual_pin = pin(json_bytes(value))
                if actual_pin != location["value_pin"]:
                    raise ValueError("RETURNED_REFERENCE_NODE_MUTATED")
                return {"reference_node_from_journal": location}
            return {k: self.refs(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.refs(v) for v in value]
        return value

    def emit(self, tag, value):
        if tag == "reference_failed_prefix":
            transformed = self.refs(value)
            self.failed_event_pin = self.small.save(
                "REFERENCE_FAILED_EVENT.json",
                json_bytes({"encoding": "lossless-journal-reference-v1", "value": transformed}),
                FAILURE_AND_PREFIX_CAP, failure=True)
            self.journal.append("reference_failed_prefix_retained",
                                {"file": "REFERENCE_FAILED_EVENT.json", **self.failed_event_pin})
            return
        location = self.journal.append(tag, value)
        if tag == "reference_node_returned":
            index = value["index"]
            if index in self.locations:
                raise ValueError("REFERENCE_NODE_RETAINED_TWICE")
            self.locations[index] = {
                "node": index, "value_pin": pin(json_bytes(value)),
                "record": location, "encoding": "canonical-json-record-value-v1",
            }


class ComparisonRetention:
    def __init__(self, output, budget):
        self.journal = Journal(output / "WIRE_COMPARE.jsonl",
                               COMPARISON_JOURNAL_CAP, 1 << 20, budget)

    def emit(self, tag, value):
        if tag == "wire_comparison" and value["matched"] is True:
            # The original actual values remain in RETURNED.bin and expected
            # values in REFERENCE_JOURNAL. Retain the returned Boolean and its
            # exact comparison identity, without a second copy of every array.
            retained = {"index": value["index"], "label": value["label"], "matched": True,
                        "values_retained_in_original_wire_and_reference": True}
        elif tag == "wire_frame_parsed":
            w = value["work"]
            retained = {"kind": value["kind"], "index": value["index"],
                        "cumulative": [w[k] for k in (
                            "bytes_returned", "frames_parsed", "atoms_parsed",
                            "dyadics_parsed", "limbs_parsed")],
                        "complete_work_retained_in_final_or_failure_prefix": True}
        else:
            # In particular a mismatching comparison retains full actual and
            # expected values before CompleteComparison raises its exception.
            retained = value
        return self.journal.append(tag, retained)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for name in ("case", "input", "native", "output", "protocol", "protocol-sha"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    budget = PhaseBudget()
    output = None
    small = None
    run = wire = comparison = retained = compared = None
    prefix = {"phase": "protocol", "case": args.case, "reference_calls_attempted": 0,
              "reference_calls_returned": 0, "wire_readbacks_attempted": 0,
              "wire_readbacks_returned": 0, "extras_reference_calls_attempted": 0,
              "extras_reference_calls_returned": 0, "error": None, "complete": False}
    try:
        protocol, protocol_pin = load_protocol(args.protocol, args.protocol_sha, "reference", budget)
        if args.case not in CASES:
            raise ValueError("UNDECLARED_CASE")
        output = fresh_directory(Path(args.output))
        small = SmallRecords(output)
        small.save("REFERENCE_INTENT.json", json_bytes({
            "schema": "hepta33-complete-reference-intent-v1", "case": args.case,
            "protocol": protocol_pin, "reference_calls": 1, "native_calls": 0,
            "additional_model_or_bellman_calls": 0,
            "retry_authorized": False,
        }), 65536)
        # Every imported project file was completely authenticated above.
        exact = importlib.import_module("exact_reference")
        readback = importlib.import_module("wire_readback")
        auth = importlib.import_module("input_auth")
        for module, filename in ((exact, "exact_reference.py"),
                                 (readback, "wire_readback.py"), (auth, "input_auth.py")):
            if Path(module.__file__).absolute() != HERE / filename:
                raise ValueError("REFERENCE_MODULE_ORIGIN")
        files, source_pins = load_six_inputs(Path(args.input), args.case)
        root_words, authentication = auth.authenticate_case(args.case, files, source_pins, budget.check)
        small.save("INPUT_AUTHENTICATION.json", json_bytes(authentication), 65536)
        native = Path(args.native)
        if not native.is_absolute():
            raise ValueError("ABSOLUTE_NATIVE_OUTPUT")
        native_result_raw = regular(native / "NATIVE_RESULT.json", 65536)
        native_result = parse_json(native_result_raw)
        if (native_result.get("native_complete") is not True
                or native_result.get("independent_reference_accepted") is not False
                or native_result.get("case") != args.case
                or native_result.get("compile_calls") != 1
                or native_result.get("evaluation_calls") != 1):
            raise ValueError("NATIVE_PHASE_NOT_COMPLETE")
        for original, prepared in (("CAPSULE.original.bin", "CAPSULE.bin"),
                                   ("ROOT_WORDS.original.bin", "ROOT_WORDS.bin")):
            if regular(native / original, 54000) != files[prepared]:
                raise ValueError("NATIVE_ORIGINAL_INPUT_BYTE_IDENTITY")
        retained = ReferenceRetention(output, budget, small)
        compared = ComparisonRetention(output, budget)
        prefix["phase"] = "independent_full_reference"
        prefix["reference_calls_attempted"] += 1
        run = exact.ReferenceRun(args.case, checkpoint=budget.check, emit=retained.emit,
                                 operation_cap=5000000, node_cap=1317,
                                 fraction_component_bits=512)
        reference_result = run.run()
        prefix["reference_calls_returned"] += 1
        # Complete actual reference return and losslessly encoded prefix are
        # retained before looking at any native action/Q/chart output.
        reference_pin = small.save("EXACT_REFERENCE_RETURN.json",
                             json_bytes(exact.packed(reference_result)), 65536)
        ref_prefix_pin = small.save("REFERENCE_PREFIX.json", json_bytes({
            "encoding": "lossless-journal-reference-v1",
            "prefix": retained.refs(exact.packed(run.prefix)),
            "referenced_node_records": len(retained.locations),
            "reconstruction": "replace reference_node_from_journal with its authenticated record.value",
        }), FAILURE_AND_PREFIX_CAP)
        reference_journal_pin = retained.journal.finish()
        budget.check("REFERENCE_ALL_RETURNED_NODES_AND_PREFIX_RETAINED")
        prefix["phase"] = "independent_wire_grammar"
        prefix["wire_readbacks_attempted"] += 1
        wire = readback.WireReadback(budget.check, compared.emit)
        returned_path = native / "RETURNED.bin"
        if returned_path.is_symlink() or not returned_path.is_file():
            raise ValueError("NATIVE_WIRE_REGULAR")
        with returned_path.open("rb") as handle:
            frames, wire_result = wire.run(handle)
        prefix["wire_readbacks_returned"] += 1
        wire_pin = small.save("WIRE_READBACK.json", json_bytes({
            "status": "GRAMMAR_COMPLETE_ONLY", "result": wire_result, "prefix": wire.prefix,
        }), 1 << 20)
        prefix["phase"] = "complete_path_comparison"
        comparison = readback.CompleteComparison(compared.emit, budget.check)
        matched = comparison.run(frames, run.prefix, reference_result, files["CAPSULE.bin"],
                                 root_words, source_pins)
        compare_pin = small.save("WIRE_COMPARE.json", json_bytes({
            "status": "PASS", "case": args.case, "result": matched, "prefix": comparison.prefix,
            "authority": "two declared public laws and actual returned paths only",
        }), 1 << 20)
        comparison_journal_pin = compared.journal.finish()
        budget.check("WIRE_COMPARISON_AND_ORIGINAL_PREFIX_RETAINED")
        prefix["phase"] = "same_process_source85_and_fee_reference"
        module_dir = ROOT / "rn85_fee_public_qualification_draft"
        sys.path.insert(0, str(module_dir))
        extra = importlib.import_module("reference85")
        if Path(extra.__file__).absolute() != module_dir / "reference85.py":
            raise ValueError("EXTRAS_MODULE_ORIGIN")
        prefix["extras_reference_calls_attempted"] += 1
        extra_result = extra.qualify_case(
            args.case, files, native, output / "extras",
            lambda: budget.check("RN85_FEE_REFERENCE_CHECKPOINT"))
        prefix["extras_reference_calls_returned"] += 1
        extra_pin = small.save("EXTRAS_REFERENCE_RETURN.json", json_bytes(extra_result), 1 << 20)
        if extra_result.get("status") != "COMPLETE_PUBLIC_SOURCE_REFERENCE":
            raise ValueError("EXTRAS_REFERENCE_FAILED_WITH_ORIGINAL_PREFIX")
        prefix["phase"] = "complete"
        prefix["complete"] = True
        phase_prefix_pin = small.save("PHASE_PREFIX.json", json_bytes(prefix), 65536)
        budget.check("REFERENCE_PHASE_AFTER_ALL_DATA_RETENTION")
        result = {
            "schema": "hepta33-two-complete-public-reference-v1", "case": args.case,
            "status": "COMPLETE", "protocol": protocol_pin,
            "reference_calls": 1, "wire_readbacks": 1,
            "independent_full_path_match": matched,
            "reference_result": reference_pin, "reference_prefix": ref_prefix_pin,
            "reference_journal": reference_journal_pin,
            "wire_readback": wire_pin, "wire_comparison": compare_pin,
            "comparison_journal": comparison_journal_pin, "extras_return": extra_pin,
            "native_result_original": pin(native_result_raw), "phase_prefix": phase_prefix_pin,
            "cost_before_final_receipt": budget.observed(),
            "additional_native_model_or_bellman_calls": 0,
            "original_checkpoint_or_installed_hepta_f64_or_quality_authority": False,
            "final_receipt_write_and_exit_observed_by_outer_owner": True,
        }
        result_pin = small.save("REFERENCE_RESULT.json", json_bytes(result), 1 << 20)
        print(json.dumps({"status": "COMPLETE", "case": args.case, "result": result_pin},
                         sort_keys=True), flush=True)
        return 0
    except BaseException as error:
        prefix["complete"] = False
        prefix["error"] = {"type": type(error).__name__, "message": str(error)}
        failure = {"schema": "hepta33-complete-reference-failure-v1", "status": "FAILED_WITH_PREFIX",
                   "phase": prefix, "budget_last": budget.last,
                   "observed": budget.observed(), "retry_authorized": False}
        if run is not None:
            try:
                failure["reference_prefix"] = retained.refs(exact.packed(run.prefix))
            except BaseException as secondary:
                failure["reference_prefix_encoding_error"] = {
                    "type": type(secondary).__name__, "message": str(secondary)}
                # Original completed records and the run's failed event remain.
        if wire is not None:
            failure["wire_prefix"] = wire.prefix
        if comparison is not None:
            failure["comparison_prefix"] = comparison.prefix
        for name, journal in (("reference", retained), ("comparison", compared)):
            if journal is not None:
                failure[name + "_journal_current"] = journal.journal.current
                failure[name + "_journal_bytes_returned"] = journal.journal.offset
                journal.journal.close_failed()
        if small is not None:
            failure["metadata_pool"] = {"bytes_retained": small.bytes, "files": small.files,
                                        "current": small.current, "hard_cap": 8 << 20}
            try:
                small.save("REFERENCE_FAILURE.json", json_bytes(failure),
                           FAILURE_AND_PREFIX_CAP, failure=True)
            except BaseException as secondary:
                failure["secondary_retention_error"] = {
                    "type": type(secondary).__name__, "message": str(secondary)}
        summary = {"status": "FAILED_WITH_PREFIX", "case": args.case,
                   "error_type": type(error).__name__, "error_message_prefix": str(error)[:4096],
                   "error_message_complete": len(str(error)) <= 4096,
                   "retry_authorized": False,
                   "secondary_retention_error": failure.get("secondary_retention_error")}
        print(json.dumps(summary, sort_keys=True), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
