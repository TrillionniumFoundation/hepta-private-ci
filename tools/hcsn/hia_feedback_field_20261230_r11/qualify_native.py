"""Fixed independent native panel; no financial oracle and no adaptive cases."""
import ctypes
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import shutil
import struct
import time

from guard import CASES, run_case
from reference import (Table, bits, fixed_words, float_reference,
                       integer_reference, original_reference, value)
from resource_utils import append, environment, require, save, sha
from service import FIELD, ServiceFeedback, TABLE_BYTES

BUILD_FILES = ("SERVICE_BUILD.json", "financial_feedback_g64.hepta",
    "FIELD_Q58.bin", "financial_feedback_g64.so", "CONSTRUCTION.json",
    "INDEPENDENT_CHECK.json", "HIA_BUILD_RECEIPT.json",
    "HIA_ENCODING_RECEIPT.json", "HIA_EVALUATION_RECEIPT.json",
    "HIA_CORE_RECEIPT.json", "HIA_BINDING.json", "WORKLOAD.json",
    "PREPARATION_RESULTS.json", "PREPARATION_FINAL_RECEIPT.json")


def rational_hex(number):
    return dict(numerator_hex=hex(number.numerator), denominator_hex=hex(number.denominator))


def deadline_check(deadline):
    require(time.monotonic() < deadline, "Fixed full-panel scientific deadline")


def host_guards(native, result, output):
    rows = []
    for label, item in (("True",True),("False",False),("complex_zero",1+0j),
                        ("complex_nonzero",1+2j),("string","1"),("list",[1.])):
        before = native.calls_attempted
        rejected = False
        try:
            native.evaluate(item)
        except ValueError:
            rejected = True
        row = dict(label=label,rejected=rejected,
                   native_calls=native.calls_attempted-before)
        rows.append(row)
        append(output/"HOST_GUARDS.jsonl", row)
        require(rejected and row["native_calls"] == 0, "Host scalar contract failed")
    result["host_guards"] = rows


def tampered_builds(build, manifest_sha, result, output):
    rows = []
    for filename in ("FIELD_Q58.bin", "financial_feedback_g64.so"):
        path = output/("tampered_"+filename.replace(".","_"))
        path.mkdir()
        for name in BUILD_FILES:
            shutil.copyfile(Path(build)/name, path/name)
        raw = (path/filename).read_bytes()
        (path/filename).write_bytes(bytes((raw[0]^1,))+raw[1:])
        rejected, constructed = False, None
        try:
            constructed = ServiceFeedback(path, manifest_sha)
        except ValueError:
            rejected = True
        finally:
            if constructed is not None:
                constructed.close()
        row = dict(file=filename, rejected_at_load=rejected, native_calls=0)
        rows.append(row)
        append(output/"TAMPER_GUARDS.jsonl", row)
        require(rejected, "Tampered exact artifact was loaded")
    result["tamper_guards"] = rows


def performance(native, table, result, output, deadline):
    xs = [16*(j+.5)/128 for j in range(128)]
    words = [bits(x) for x in xs]
    buffer = (ctypes.c_ubyte*8)()
    packed_args = [(ctypes.c_void_p(native.table_memory.address),
                    ctypes.c_uint64(TABLE_BYTES), ctypes.c_void_p(ctypes.addressof(buffer)),
                    ctypes.c_uint64(8), ctypes.c_uint64(word)) for word in words]
    def public(index):
        return native.evaluate(xs[index])
    def prepacked(index):
        packed = int(native.function(*packed_args[index]))
        require(packed == 0, "Prepacked ABI status and Core return must both be zero")
        return struct.unpack("<d", bytes(buffer))[0]
    def host_float(index):
        return float_reference(table, words[index])
    def host_integer(index):
        return value(integer_reference(table, words[index])["word"])
    paths = (("native_public",public),("native_prepacked_ABI",prepacked),
             ("host_F64_same_coefficients",host_float),
             ("host_exact_integer_reference",host_integer))
    state = dict(samples_per_batch=128, rounds=5, warmup_calls_per_path=128,
                 calls={name:0 for name,_ in paths}, batches=[], completed=False,
                 midpoint_rule="x=16*(j+0.5)/128, j=0..127",
                 native_loader_seconds=native.load_seconds)
    result["performance"] = state
    for phase, round_index in [("warmup",-1)]+[("timed",i) for i in range(5)]:
        order = list(range(4)) if phase == "warmup" else [
            (round_index+j)%4 for j in range(4)]
        for path_index in order:
            deadline_check(deadline)
            name, function = paths[path_index]
            row = dict(phase=phase, round=round_index, path=name,
                       planned_calls=128, completed_calls=0, status="inflight")
            state["batches"].append(row)
            append(output/"PERFORMANCE_JOURNAL.jsonl", row)
            checksum = 0.
            started = time.perf_counter_ns()
            for index in range(128):
                checksum += function(index)
                row["completed_calls"] += 1
            duration = time.perf_counter_ns()-started
            row.update(status="completed", elapsed_ns=str(duration),
                       nanoseconds_per_call=duration/128, output_checksum=checksum)
            state["calls"][name] += 128
            append(output/"PERFORMANCE_JOURNAL.jsonl", row)
            save(output/"PERFORMANCE.json", state)
    state["completed"] = True
    save(output/"PERFORMANCE.json", state)


def run(field, build, manifest_sha, output, execution_id, source_commit, cpu, deadline):
    output = Path(output)
    output.mkdir()
    started = time.monotonic()
    result = dict(schema="hepta.hcsn.financial-feedback.native-qualification.v1",
        execution_id=execution_id, source_commit=source_commit,
        build_manifest_sha256=manifest_sha, accepted=False, checks={}, failures=[],
        scope="Finite native evidence plus exact mathematical table-error bounds; no universal compiler refinement.",
        new_financial_calls=0, new_ode_calls=0, new_lp_calls=0,
        valid_calls_attempted=0, valid_calls_completed=0,
        integer_reference_attempted=0, integer_reference_completed=0,
        original_saved_polynomial_attempted=0, original_saved_polynomial_completed=0,
        raw_guards=[],
        service_hia_native_calls="separate retained HIA evaluation receipt",
        source_sha256=sha(Path(__file__)))
    native = None
    try:
        environment()
        raw = Path(field).read_bytes()
        require(len(raw) == 6858811 and hashlib.sha256(raw).hexdigest() == FIELD,
                "Original exact FIELD identity")
        original = json.loads(raw)
        patches = original["patches"]
        coordinates = [F(p["left"]) for p in patches]+[F(16)]
        native = ServiceFeedback(build, manifest_sha)
        result["cold_loader_seconds"] = native.load_seconds
        table_started = time.perf_counter()
        table = Table(native.table_raw, native.manifest["table_sha256"])
        result["independent_table_reader_seconds"] = time.perf_counter()-table_started
        construction = json.loads((Path(build)/"CONSTRUCTION.json").read_text())
        independent = json.loads((Path(build)/"INDEPENDENT_CHECK.json").read_text())
        require(construction["status"] == "accepted" and independent["accepted"] is True
                and construction["table_sha256"] == independent["table_sha256"] == table.sha256,
                "Prior one-time construction and independent audit are bound")
        bound = F(construction["uniform_bounds"]["additional_error"])
        result["uniform_bounds"] = construction["uniform_bounds"]
        words = fixed_words(table)
        result["planned_valid_cases"] = len(words)
        save(output/"RESULTS.json", result)
        worst, worst_word, mismatch = F(0), None, 0
        for index, word in enumerate(words):
            deadline_check(deadline)
            row = dict(index=index,input_word=str(word),status="native_call_inflight")
            result["valid_calls_attempted"] += 1
            append(output/"VALID_CASES.jsonl", row)
            actual = native.word(word)
            result["valid_calls_completed"] += 1
            row.update(status="native_returned", actual_word=str(actual))
            append(output/"VALID_CASES.jsonl", row)
            result["integer_reference_attempted"] += 1
            reference = integer_reference(table, word)
            result["integer_reference_completed"] += 1
            result["original_saved_polynomial_attempted"] += 1
            exact = original_reference(patches, coordinates, value(word))
            result["original_saved_polynomial_completed"] += 1
            error = abs(F(value(actual))-exact)
            same = actual == reference["word"]
            mismatch += not same
            if error > worst:
                worst, worst_word = error, word
            row.update(status="completed",
                reference_word=str(reference["word"]), reference_q58=str(reference["q58"]),
                leaf=reference["leaf"],
                argument_q58=None if reference["argument_q58"] is None else str(reference["argument_q58"]),
                bits_identical=same, error_from_original_saved_polynomial=rational_hex(error),
                error_float_for_display=float(error),
                within_derived_global_bound=error <= bound)
            append(output/"VALID_CASES.jsonl", row)
            result.update(valid_bit_mismatches=mismatch,
                          maximum_sample_error=rational_hex(worst),
                          maximum_sample_error_float_for_display=float(worst),
                          worst_input_word=None if worst_word is None else str(worst_word))
            save(output/"RESULTS.json", result)
            require(same and error <= bound, "Native bit equality or exact error gate")
        result["checks"]["all_fixed_valid_cases"] = True
        host_guards(native, result, output)
        result["checks"]["host_rejection_before_native"] = True
        tampered_builds(build, manifest_sha, result, output)
        result["checks"]["tampered_table_and_image_rejected"] = True
        for index in range(len(CASES)):
            deadline_check(deadline)
            record = {}
            result["raw_guards"].append(record)
            save(output/"RESULTS.json", result)
            run_case(index, build, manifest_sha, output, cpu, deadline, record)
            save(output/"RESULTS.json", result)
        result["checks"]["all_raw_guards_abort_and_preserve_output"] = True
        mapped = ctypes.string_at(native.table_memory.address, TABLE_BYTES)
        require(hashlib.sha256(mapped).hexdigest() == table.sha256, "Actual read-only mapped table")
        result["checks"]["sealed_table_unchanged"] = True
        performance(native, table, result, output, deadline)
        result["checks"]["fixed_all_path_timing_complete"] = True
        environment()
        deadline_check(deadline)
        result["accepted"] = all(result["checks"].values())
    except BaseException as exc:
        result["accepted"] = False
        result["failures"].append(dict(type=type(exc).__name__, message=str(exc)))
    finally:
        if native is not None:
            result["native_service_calls_attempted"] = native.calls_attempted
            result["native_service_calls_completed"] = native.calls_completed
            result["last_native_service_call"] = native.last_call
            try:
                native.close()
                result["table_mapping_and_memfd_descriptors_released"] = True
                result["shared_object_unload"] = "deferred_to_owned_worker_process_exit"
            except BaseException as exc:
                result["accepted"] = False
                result["failures"].append(dict(stage="native_close",
                    type=type(exc).__name__,message=str(exc)))
        result["elapsed_seconds"] = time.monotonic()-started
        result["complete_raw_guard_attempts"] = sum(
            row.get("native_call_count") == 1 for row in result["raw_guards"])
        result["raw_guard_counts_complete"] = (len(result["raw_guards"]) == len(CASES)
            and all(row.get("native_call_count") is not None for row in result["raw_guards"]))
        result["source_sha256_after"] = sha(Path(__file__))
        if result["source_sha256_after"] != result["source_sha256"]:
            result["accepted"] = False
        save(output/"RESULTS.json", result)
    return result
