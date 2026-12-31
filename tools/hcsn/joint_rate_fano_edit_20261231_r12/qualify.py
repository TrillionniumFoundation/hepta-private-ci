"""One fixed joint rate/Fano edit; original domain and actual stored parameters."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import uuid
import zlib

HERE = Path(__file__).resolve().parent
REQUEST_ID = "hcsn-joint-rate-fano-edit-r12-20261231-v1"
CORE_PATH = "tools/hcsn/rate_variability_20261231_r11/variance_core.py"
CORE_SHA = "cdf685c52bfc02a44bb315f861692807b25ec1ac0d7eff9dfe1dedd6eeb49623"
EDITOR_SHA = "3c6843f13427461d60816349a0734383d2e7925f82363f86b3f2cf6fa85627e7"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
DOMAIN_SHA = "bb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8"
D = F(8, 25)
WORKER_BYTES = 768*1024**2
MAXIMUM_COUNTS = {
    "solves":20,"steps":3140,"field_transform_terms":36267,
    "coefficient_rounds":401920,"recurrence_products":9118560,
    "residual_products":15543000,"queries":20,"observations":2,
    "point_attempts":20,"bisection_points":18,"stored_format_points":2,
    "parameter_write_attempts":4,"parameter_write_completions":4,"control_attempts":10}
EXPECTED_CHECKS = (
    "source_resource_and_fixed_inputs_preflight",
    "fixed_target_inside_original_small_domain",
    "ten_arithmetic_controls_without_oracle",
    "bounded_bisection_residual",
    "actual_stored_drift_two_fresh_solves",
    "F64_joint_target_gate","F32_joint_target_gate",
    "stored_pair_bytes_and_qualified_prefix",
    "write_attempts_and_completions_separate",
    "runtime_not_adopted","exact_cost_identities",
    "source_identity_before_after","inputs_identity_after","scientific_180_seconds")

def require(condition, message):
    if not condition:
        raise ValueError(message)


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    return value


def digest(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            state.update(block)
    return state.hexdigest()


def save(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(wire(value), handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def snapshot(root, manifest_path, expected_hash, source_commit):
    require(digest(manifest_path) == expected_hash, "Frozen manifest identity changed")
    manifest = json.loads(Path(manifest_path).read_text())
    require(manifest["request_id"] == REQUEST_ID
            and manifest["science_commit"] == source_commit, "Frozen execution identity mismatch")
    actual = {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and row["path"] not in actual, "Unsafe or duplicate source path")
        path = root/relative
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
                "Missing or redirected frozen source")
        actual[row["path"]] = digest(path)
        require(actual[row["path"]] == row["sha256"] and path.stat().st_size == row["bytes"],
                "Frozen source bytes differ: "+row["path"])
    require(digest(root/CORE_PATH) == CORE_SHA, "Independent variance core pin mismatch")
    require(digest(HERE/"editor.py") == EDITOR_SHA, "Frozen editor pin mismatch")
    return actual


class Journal:
    def __init__(self, path):
        self.raw = Path(path).open("xb")
        self.stream = gzip.GzipFile(filename="", mode="wb", fileobj=self.raw,
                                    compresslevel=6, mtime=0)
        self.events = 0

    def append(self, kind, record):
        if kind == "solve_started":
            record = dict(record)
            c = F(record["c"])
            record.update(exact_initial_r=str(-1/c), exact_initial_z=str(1/c**2),
                          exact_initial_w=str(-2*D/c**3), exact_initial_t=str(6*D/c**4))
        item = dict(sequence=self.events, kind=kind, record=wire(record))
        self.stream.write((json.dumps(item, separators=(",", ":"), allow_nan=False)+"\n").encode())
        self.stream.flush(zlib.Z_SYNC_FLUSH)
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.events += 1

    def close(self):
        self.stream.close()
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.raw.close()


def read_bound_input(path, expected, size):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == size,
            "Fixed input file/size admission failed")
    raw = path.read_bytes()
    require(len(raw) == size and hashlib.sha256(raw).hexdigest() == expected,
            "Fixed input byte identity failed")
    return raw


def validate_edit(edit, raw_domain, output):
    require(edit["accepted"] is True and edit["status"] == "completed"
            and edit["parameter_fields_valid_for_use"] is True, "Editor did not qualify")
    domain = json.loads(raw_domain)["domain"]
    c_domain = tuple(map(F, domain["drift_domain"]))
    r_domain = tuple(map(F, domain["rate_domain"]))
    k_domain = tuple(map(F, domain["normalized_target_domain"]))
    old_C = tuple(map(F, domain["ideal_cv2_interval"]))
    expected_r, h = F(21,50), F(1,5)
    expected_C = (old_C[1]+k_domain[1])/2
    expected_F = expected_C*(1-expected_r*h)**2
    checks = {}
    checks["fixed_target_inside_original_small_domain"] = (
        r_domain[0] < expected_r < r_domain[1]
        and k_domain[0] < expected_C < k_domain[1] and expected_C > old_C[1]
        and edit["targets"] == dict(rate=expected_r, normalized=expected_C, fano=expected_F)
        and edit["target_candidates"] == 1)
    controls = edit["controls"]
    names = ("complex_rate","nan_rate","bool_rate","sequence_normalized",
             "rate_boundary","normalized_boundary","custom_real","wrong_saved_domain",
             "F32_leaves_narrow_domain","wide_overlapping_interval")
    checks["ten_arithmetic_controls_without_oracle"] = (
        tuple(row["name"] for row in controls["records"]) == names
        and all(row["passed"] is True for row in controls["records"])
        and controls["passed"] is True and controls["custom_real_conversions"] == 0
        and controls["new_scientific_oracle_calls"] == 0)
    bisection = edit["bisection"]
    trace = bisection["trace"]
    candidate = F(bisection["candidate_c"])
    checks["bounded_bisection_residual"] = (
        bisection["status"] == "accepted" and 1 <= len(trace) <= 18
        and trace[-1]["action"] == "accept" and trace[-1]["actual_c"] == candidate
        and trace[-1]["residual_upper"] <= F(1,10**10)
        and bisection["residual_upper"] == trace[-1]["residual_upper"]
        and c_domain[0] < candidate < c_domain[1]
        and bisection["center_bound_reused_from"] == "8a0b0201-0ab9-41a2-a4cb-fc9592e2377a")
    calls = edit["point_calls"]
    counts = edit["budget"]["counts"]
    b = counts["bisection_points"]
    checks["actual_stored_drift_two_fresh_solves"] = (
        len(calls) == b+2 and [row["kind"] for row in calls] == ["bisection"]*b+["stored_format"]*2
        and all(row["status"] == "completed" and row["query"]["c"] == row["c"]
                and row["query"]["run_index"] == index
                for index,row in enumerate(calls)))
    require([row["format"] for row in edit["formats"]] == ["F64","F32"], "Two registered formats")
    byte_checks = []
    for row, code, tolerance in zip(edit["formats"], ("d","f"), (F(1,10**9),F(1,10**7))):
        name = row["format"]
        proposed = output/"edit"/("PROPOSED_"+name+".bin")
        qualified = output/"edit"/("QUALIFIED_"+name+".bin")
        require(proposed.is_file() and qualified.is_file()
                and not proposed.is_symlink() and not qualified.is_symlink(), "Regular parameter outputs")
        raw, copy = proposed.read_bytes(), qualified.read_bytes()
        expected_length = 16 if code == "d" else 8
        require(len(raw) == expected_length, "Stored parameter pair size")
        c, s = map(F, struct.unpack("<2"+code, raw))
        raw_hash = hashlib.sha256(raw).hexdigest()
        observed = row["observation"]
        rbox = tuple(map(F, observed["ideal_intervals"]["rate"]))
        fbox = tuple(map(F, observed["ideal_intervals"]["fano"]))
        re = max(abs(v-expected_r) for v in rbox)
        fe = max(abs(v-expected_F) for v in fbox)
        checks[name+"_joint_target_gate"] = (
            row["accepted"] is True and all(row["checks"].values())
            and row["stored_c"] == c == row["actual_c"] == observed["c"]
            and row["stored_s"] == s == observed["clock"]
            and c_domain[0] < c < c_domain[1] and F(1) < s < F(3,2)
            and observed["physical_refractory"] == h
            and re == row["rate_error_upper"] <= tolerance
            and fe == row["fano_error_upper"] <= tolerance)
        byte_checks.append(copy == raw and raw.hex() == row["storage"]["hex"]
            and raw_hash == row["storage"]["sha256"] == row["qualified_storage"]["sha256"]
            and row["qualified_storage"]["hex"] == raw.hex()
            and calls[row["point_call_index"]]["kind"] == "stored_format"
            and calls[row["point_call_index"]]["c"] == c)
    files = edit["parameter_files"]
    checks["stored_pair_bytes_and_qualified_prefix"] = (
        all(byte_checks) and edit["qualified_copies_written"] == 2
        and len(files) == 4
        and [x["purpose"] for x in files] == ["proposal","proposal","qualified_copy","qualified_copy"]
        and all(x["verified_complete"] is True for x in files)
        and all(x["eligible_for_use"] is (x["purpose"] == "qualified_copy") for x in files))
    checks["write_attempts_and_completions_separate"] = (
        counts["parameter_write_attempts"] == counts["parameter_write_completions"] == 4
        and all(x["opened"] is True and x["flush_completed"] is True
            and x["fsync_completed"] is True and x["readback_completed"] is True
            and x["bytes_written"] == x["expected_bytes"] == x["bytes"]
            and x["attempt_count"] == index+1 and x["completion_count"] == index+1
            for index,x in enumerate(files)))
    checks["runtime_not_adopted"] = edit["runtime_adopted"] is False
    n = b+2
    expected_counts = dict(solves=n,steps=157*n,field_transform_terms=36267,
        coefficient_rounds=128*157*n,recurrence_products=2904*157*n,
        residual_products=4950*157*n,queries=n,observations=2,
        point_attempts=n,bisection_points=b,stored_format_points=2,
        parameter_write_attempts=4,parameter_write_completions=4,control_attempts=10)
    checks["exact_cost_identities"] = (
        1 <= b <= 18 and counts == expected_counts
        and edit["budget"]["limits"] == MAXIMUM_COUNTS
        and all(0 <= counts[key] <= MAXIMUM_COUNTS[key] for key in MAXIMUM_COUNTS)
        and len(edit["budget"]["runs"]) == n
        and all(row["status"] == "constructed" and row["completed_steps"] == 157
                for row in edit["budget"]["runs"])
        and edit["field_preparation_attempts"] == edit["field_preparation_completed"] == 1
        and all(edit[key] == 0 for key in ("new_raw_HX_calls","new_HX_field_builds",
            "new_stochastic_paths","finite_difference_calls","backprop_calls","gradient_descent_calls")))
    require(all(checks.values()), "Stored edit qualification gate failed")
    return checks

def execute(args):
    output, root = Path(args.output).resolve(), Path(args.root).resolve()
    require(not output.exists(), "Fresh scientific output directory required")
    output.mkdir(parents=True)
    began = time.perf_counter()
    result = dict(schema="hepta.hcsn.joint-rate-fano-edit.qualification.v1",
        request_id=args.request_id, execution_id=str(uuid.uuid4()), source_commit=args.source_commit,
        utc=datetime.now(timezone.utc).isoformat(), accepted=False, status="preflight",
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        checks={}, edit=None, runtime_adopted=False, parameter_fields_valid_for_use=False,
        new_raw_HX_evaluations=0, new_field_builds=0, new_stochastic_paths=0,
        finite_difference_calls=0, backprop_calls=0, gradient_descent_calls=0,
        target_candidates=1,
        scope="One constructed rate/Fano target inside the fixed old small domain; no generalization claim")
    journal, before, editor, science_started = None, None, None, None
    def persist():
        save(output/"RESULTS.json", result)
    def terminated(signum, frame):
        raise TimeoutError("Owned worker termination signal "+str(signum))
    for name in ("SIGTERM","SIGXCPU","SIGXFSZ"):
        if hasattr(signal,name):
            signal.signal(getattr(signal,name),terminated)
    try:
        require(args.request_id == REQUEST_ID and len(args.source_commit) == 40
                and all(c in "0123456789abcdef" for c in args.source_commit), "Execution identity")
        require(sys.platform == "linux" and sys.implementation.name == "cpython"
                and sys.version_info[:2] in ((3,12),(3,13),(3,14))
                and not sys.flags.optimize, "Frozen Python runtime contract")
        require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
                and sys.float_info.max_exp == 1024, "Binary64 environment required")
        handshake = json.loads(Path(args.handshake).read_text())
        require(handshake["request_id"] == REQUEST_ID
                and handshake["manifest_sha256"] == args.manifest_sha256
                and handshake["worker"]["identity"]["pid"] == os.getpid()
                and handshake["worker"]["identity"]["pgid"] == os.getpgrp()
                and handshake["worker"]["parent_pid"] == os.getppid()
                and list(resource.getrlimit(resource.RLIMIT_AS)) == [WORKER_BYTES]*2
                and list(resource.getrlimit(resource.RLIMIT_CPU)) == [200,210]
                and sorted(os.sched_getaffinity(0)) == [handshake["logical_cpu"]]
                and handshake["worker"]["rounding_mode"] == 0
                and handshake["worker"]["parent_death_signal_number"] == 15,
                "Owned resource handshake absent or different")
        result["resource_handshake_sha256"] = digest(args.handshake)
        before = snapshot(root,Path(args.manifest),args.manifest_sha256,args.source_commit)
        result["source_sha256_before"],result["manifest_sha256"] = before,args.manifest_sha256
        raw_field = read_bound_input(args.field,FIELD_SHA,6858811)
        raw_domain = read_bound_input(args.finite_domain,DOMAIN_SHA,87413)
        result["inputs"] = dict(field_sha256=FIELD_SHA,finite_domain_sha256=DOMAIN_SHA,
            original_domain_commit="f51ea3a1647c65c5e98db6de00784f14e757a8ac",
            original_R11_commit="eec777cfa6d679a6033ea17908434021160e4180",
            domain_is_original_small_box=True)
        result["environment"] = dict(python=sys.version,implementation=sys.implementation.name,
            platform=platform.platform(),byteorder=sys.byteorder,float_mant_dig=53)
        result["checks"]["source_resource_and_fixed_inputs_preflight"] = True
        result["preflight_seconds"] = time.perf_counter()-began
        persist()
        science_started = time.perf_counter()
        spec = importlib.util.spec_from_file_location("hcsn_r12_frozen_editor",HERE/"editor.py")
        editor = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = editor
        spec.loader.exec_module(editor)
        require(editor.LIMITS == MAXIMUM_COUNTS, "Frozen editor budget differs")
        journal = Journal(output/"STEP_EVENTS.jsonl.gz")
        save(output/"LAST_PROGRESS.json",dict(stage="before_editor",events=0))
        def event(kind,record):
            journal.append(kind,record)
            if kind in ("edit_point_started","edit_point_completed","edit_point_failed",
                        "parameter_write_started","parameter_write_completed",
                        "parameter_write_failed","edit_terminal"):
                save(output/"LAST_PROGRESS.json",dict(last_event=kind,events=journal.events,
                    record=record))
        result["status"] = "editor_active"
        persist()
        edit = editor.run_edit(root,raw_field,raw_domain,output/"edit",event)
        result["edit"] = edit
        result["budget"] = edit["budget"]
        persisted = json.loads((output/"edit"/"EDIT_RESULTS.json").read_text())
        require(persisted == wire(edit), "Saved editor terminal differs from returned record")
        result["checks"].update(validate_edit(edit,raw_domain,output))
        result["status"] = "scientific_checks_completed"
        persist()
    except BaseException as error:
        result.update(status="failed",failure=dict(type=type(error).__name__,message=str(error),
                                                  traceback=traceback.format_exc()))
    finally:
        result["accepted"] = False
        # A hard failure can leave a valid partial editor report without a return value.
        if result.get("edit") is None and (output/"edit"/"EDIT_RESULTS.json").is_file():
            try:
                result["partial_editor_saved_record"] = json.loads(
                    (output/"edit"/"EDIT_RESULTS.json").read_text())
            except BaseException as error:
                result["partial_editor_read_error"] = dict(type=type(error).__name__,message=str(error))
        if journal is not None:
            try:
                journal.close()
                result["journal"] = dict(events=journal.events,closed=True,
                    bytes=(output/"STEP_EVENTS.jsonl.gz").stat().st_size,
                    sha256=digest(output/"STEP_EVENTS.jsonl.gz"))
            except BaseException as error:
                result["journal"] = dict(events=journal.events,closed=False,
                    error=type(error).__name__+": "+str(error))
                result["status"] = "failed"
        try:
            after = snapshot(root,Path(args.manifest),args.manifest_sha256,args.source_commit)
            result["source_sha256_after"] = after
            result["checks"]["source_identity_before_after"] = before is not None and before == after
            result["checks"]["inputs_identity_after"] = (
                digest(args.field) == FIELD_SHA and digest(args.finite_domain) == DOMAIN_SHA)
        except BaseException as error:
            result["checks"]["source_identity_before_after"] = False
            result["final_source_error"] = type(error).__name__+": "+str(error)
        if science_started is not None:
            result["scientific_seconds_through_final_checks"] = time.perf_counter()-science_started
            result["checks"]["scientific_180_seconds"] = (
                result["scientific_seconds_through_final_checks"] <= 180)
        result["accepted"] = (result["status"] == "scientific_checks_completed"
            and all(result["checks"].get(k) is True for k in EXPECTED_CHECKS)
            and result.get("journal",{}).get("closed") is True)
        result["status"] = "completed" if result["accepted"] else "failed"
        result["parameter_fields_valid_for_use"] = result["accepted"]
        result["runtime_adopted"] = False
        files = (result.get("edit") or result.get("partial_editor_saved_record") or {}).get(
            "parameter_files",[])
        result["whole_request_file_admission"] = {
            row["path"]: bool(result["accepted"] and row["verified_complete"]
                              and row["purpose"] == "qualified_copy") for row in files}
        result["admission_rule"] = (
            "Use requires this outer RESULTS.accepted and the owning wrapper's science_accepted; "
            "inner per-function eligibility alone is insufficient. Runtime adoption never occurs here.")
        result["worker_observed_seconds"] = time.perf_counter()-began
        use = resource.getrusage(resource.RUSAGE_SELF)
        result["worker_rusage"] = dict(user_cpu_seconds=use.ru_utime,system_cpu_seconds=use.ru_stime,
                                      maximum_rss_bytes=use.ru_maxrss*1024)
        persist()
        summary_keys = ("schema","request_id","execution_id","source_commit","accepted","status",
            "checks","failure","budget","runtime_adopted","parameter_fields_valid_for_use",
            "whole_request_file_admission","scientific_seconds_through_final_checks")
        save(output/"SUMMARY.json",{key:result.get(key) for key in summary_keys})
        print(json.dumps(wire({key:result.get(key) for key in ("request_id","execution_id",
            "accepted","status","checks","failure","runtime_adopted")}),allow_nan=False))
    return 0 if result["accepted"] else 1


def main():
    sys.set_int_max_str_digits(20000)
    parser = argparse.ArgumentParser()
    for name in ("root","field","finite-domain","manifest","manifest-sha256",
                 "handshake","output","source-commit","request-id"):
        parser.add_argument("--"+name,required=True)
    return execute(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
