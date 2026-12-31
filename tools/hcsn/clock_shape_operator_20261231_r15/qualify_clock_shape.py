"""One bounded R15 constant-drift clock-shape qualification; no runtime adoption."""
import os
import resource
import signal
import time

START = time.monotonic()
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL, 60)
resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (55, 59))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import uuid

REQUEST = "hcsn-clock-shape-r15-20261231-v1"
CLOCK_SOURCE_SHA = "dbd2d987233b3b87a949e6f6e77e614ad4c17a25ad6f99b3c1a30f4f8eb53b98"
KERNEL_SOURCE_SHA = "9f26cb3e4ecf446ec659d0c9f395745f29f3733dc883d1c1cd7afa6591d4eed8"
LIMITS = {
    "five_moment_constructions": 1, "branch_checks": 2,
    "algebraic_inverse_calls": 4, "quadratic_calls": 3,
    "algebraic_sqrt_calls": 3, "linear_inverse_calls": 0,
    "shape_queries": 40, "scale_proposals": 18, "physical_observations": 19,
    "interval_operations": 5000, "interval_roundings": 20000,
    "kernel_calls": 1, "kernel_terms": 50, "kernel_roundings": 1024,
    "error_bound_calls": 0, "readout_error_calls": 0,
    "moment_query_calls": 0, "horner_steps": 0,
    "field_error_terms": 0, "query_roundings": 0,
    "shape_encodings": 6, "scale_encodings": 18,
    "terminal_field_checks": 18, "target_admissions": 13,
    "negative_controls": 8, "analytic_identity_checks": 1,
}


class Budget:
    def __init__(self):
        self.started = time.monotonic()
        self.counts = Counter()
        self.attempts = Counter()

    def tick(self, name, amount=1):
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise ValueError("invalid counter increment")
        self.attempts[name] += amount
        if name not in LIMITS or self.attempts[name] > LIMITS[name]:
            raise RuntimeError("operation budget exceeded: " + name)
        if time.monotonic() - self.started > 20:
            raise TimeoutError("20 second science deadline")
        self.counts[name] += amount


def encoded_json(value):
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return {str(k): encoded_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded_json(v) for v in value]
    return value

def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("source must be an existing regular nonsymlink file")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def atomic_bytes(path, data, writes):
    if len(data) > (1 << 20):
        raise ValueError("per-file output limit")
    temporary = path.with_name(path.name + ".partial")
    writes["attempts"] += 1
    with temporary.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
    actual = path.read_bytes()
    writes["readbacks"] += 1
    if actual != data:
        raise IOError("output readback mismatch")
    writes["completed"] += 1
    return {"bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()}


def save_json(path, value, writes):
    raw = (json.dumps(encoded_json(value), sort_keys=True, separators=(",", ":"))
           + "\n").encode()
    return atomic_bytes(path, raw, writes)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def encode_scalar(value, kind):
    if kind not in ("f64", "f32"):
        raise ValueError("unknown floating format")
    format_ = "<d" if kind == "f64" else "<f"
    raw = struct.pack(format_, float(value))
    decoded = struct.unpack(format_, raw)[0]
    if not math.isfinite(decoded):
        raise ValueError("nonfinite encoded parameter")
    return raw, Fraction.from_float(decoded)


def admit_target(rate, fano, h, budget):
    budget.tick("target_admissions")
    if rate <= 0 or fano <= 0 or h < 0 or rate * h >= 1:
        raise ValueError("unattainable positive rate/Fano target")
    return fano / (1 - h * rate) ** 2


def filesystem(path):
    matches = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        before, after = line.split(" - ", 1)
        raw_mount = before.split()[4]
        mount = Path(raw_mount.replace("\\040", " ").replace("\\134", "\\"))
        if path == mount or mount in path.parents:
            matches.append((len(str(mount)), str(mount), after.split()[0]))
    if not matches:
        raise ValueError("filesystem type unavailable")
    _, mount, kind = max(matches)
    if kind in ("tmpfs", "ramfs", "proc", "sysfs", "devtmpfs"):
        raise ValueError("RAM or pseudo filesystem rejected")
    return {"mount": mount, "type": kind,
            "provider_release_persistence_requires_archive_collection": True}


def error_upper(interval, target):
    return max(abs(interval[0] - target), abs(interval[1] - target))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    out = Path(args.output).resolve()
    if out.name != REQUEST or not out.parent.is_dir():
        raise ValueError("fixed unique request directory required")
    if any(out == Path(x) or Path(x) in out.parents
           for x in ("/tmp", "/dev/shm", "/run", "/proc", "/sys")):
        raise ValueError("output path is not admitted")
    out.mkdir(exist_ok=False)
    writes = Counter()
    result = {
        "schema": "hepta.hcsn.clock-shape-qualification.v1",
        "request_id": REQUEST, "execution_id": str(uuid.uuid4()),
        "status": "started", "accepted": False, "runtime_adopted": False,
        "scope": "fixed constant-drift exponential-state-clock control",
        "source_before": {}, "source_after": {}, "checks": {},
        "shape_proposals": [], "encoded_shapes": [], "fields": [],
        "negative_controls": [], "failures": [], "postflight_failures": [],
        "new_ODE_solves": 0, "new_quadrature_calls": 0,
        "new_financial_field_calls": 0, "new_simulated_paths": 0,
        "BP_calls": 0, "gradient_descent_steps": 0, "finite_difference_calls": 0,
        "iterative_root_calls": 0, "qualified_field_files": 0,
        "source_imports": [], "children_started": 0,
    }
    save_json(out / "STARTED.json", result, writes)
    sources = {
        "qualifier": (Path(__file__).resolve(), args.source_sha256),
        "clock": (here / "clock_shape.py", CLOCK_SOURCE_SHA),
        "kernels": (here / "error_kernels.py", KERNEL_SOURCE_SHA),
    }
    budget = None
    qualification_ready = False
    try:
        affinity = sorted(os.sched_getaffinity(0))
        if affinity != [args.cpu]:
            raise ValueError("actual singleton CPU affinity required")
        fs = filesystem(out)
        free = os.statvfs(out).f_bavail * os.statvfs(out).f_frsize
        if free < 2 * (1 << 20):
            raise ValueError("two MiB free output space required")
        result["resources"] = {
            "affinity": affinity, "AS": resource.getrlimit(resource.RLIMIT_AS),
            "CPU": resource.getrlimit(resource.RLIMIT_CPU),
            "FSIZE": resource.getrlimit(resource.RLIMIT_FSIZE),
            "CORE": resource.getrlimit(resource.RLIMIT_CORE),
            "alarm_from_module_entry_seconds": 60,
            "alarm_default_and_unblocked": (signal.getsignal(signal.SIGALRM) == signal.SIG_DFL
                and signal.SIGALRM not in signal.pthread_sigmask(signal.SIG_BLOCK, set())),
            "alarm_never_extended": True,
            "science_seconds_limit": 20, "children_started": 0,
            "filesystem": fs, "free_bytes_before_science": free,
            "provider_aggregate_memory_claim": False,
        }
        if not result["resources"]["alarm_default_and_unblocked"]:
            raise ValueError("default unblocked SIGALRM required")
        for label, (path, expected) in sources.items():
            observed = identity(path)
            result["source_before"][label] = dict(observed, path=str(path))
            if len(expected) != 64 or observed["sha256"] != expected:
                raise ValueError("source pin mismatch: " + label)
        result["checks"]["source_and_resources"] = True
        budget = Budget()
        clock = load_module("clock_shape_r15", sources["clock"][0])
        result["source_imports"].append("clock_shape")
        kernels = load_module("clock_shape_error_kernels", sources["kernels"][0])
        result["source_imports"].append("error_kernels")
        Q = Fraction
        beta, alpha, a, D, h = Q(1,2), Q(1), Q(17,20), Q(8,25), Q(1,5)
        branch = (Q(-1,2), Q(1,2))
        C_targets = (Q(4,3), Q(3,2), Q(7,4))
        rate_targets = (Q(37,100), Q(21,50), Q(47,100))
        result["fixed_parameters"] = {
            "beta": beta, "alpha": alpha, "a": a, "D": D, "h": h,
            "branch": branch, "C_targets": C_targets,
            "rate_targets": rate_targets,
            "parameter_abi": clock.PARAMETER_ABI,
            "f64_absolute_gate": Q(1,10**9),
            "f32_absolute_gate": Q(1,10**7),
        }

        base = clock.five_moments(beta=beta, alpha=alpha, a=a, D=D,
                                  error_kernels=kernels, budget=budget)
        moments = base["moments"]
        result["five_moment_source"] = base
        branch_info = clock.decreasing_branch(moments, branch, budget)
        result["branch_proof"] = branch_info
        result["checks"]["strict_frozen_branch"] = True
        budget.tick("analytic_identity_checks")
        ar = clock.Arithmetic(budget)
        independent_A = ar.mul(-2 * D**2 * a / (beta**3 * (beta + D*alpha)**2),
                               ar.sub(1, base["exp_interval"]))
        actual_A = branch_info["A"]
        identity_ok = max(actual_A[0], independent_A[0]) <= min(actual_A[1], independent_A[1])
        result["analytic_A_identity"] = {
            "from_five_moments": actual_A, "direct_closed_form": independent_A,
            "intervals_intersect": identity_ok,
        }
        if not identity_ok:
            raise ArithmeticError("independent A identity mismatch")
        result["checks"]["analytic_A_identity"] = True

        def reject(name, operation):
            budget.tick("negative_controls")
            record = {"name": name, "status": "started", "rejected": False}
            result["negative_controls"].append(record)
            try:
                operation()
            except (ValueError, TypeError, ZeroDivisionError) as error:
                record.update(status="rejected", rejected=True,
                              exception_type=type(error).__name__, message=str(error))
            else:
                record["status"] = "unexpected_acceptance"
                raise AssertionError("negative control accepted: " + name)

        degenerate = {"m0": (Q(2), Q(2)), "m1": (Q(1), Q(1)),
                      "V00": (Q(3), Q(3)), "V01": (Q(3,2), Q(3,2)),
                      "V11": (Q(3,4), Q(3,4))}
        reject("constant_reward_nonidentifiable",
               lambda: clock.decreasing_branch(degenerate, branch, budget))
        reject("unreachable_C_target",
               lambda: clock.invert_shape(moments, Q(100), branch_info, budget))
        reject("zero_Fano", lambda: admit_target(Q(2,5), Q(0), h, budget))
        reject("negative_Fano", lambda: admit_target(Q(2,5), Q(-1), h, budget))
        reject("zero_rate", lambda: admit_target(Q(0), Q(1), h, budget))
        reject("refractory_rate_limit", lambda: admit_target(Q(5), Q(1), h, budget))
        reject("nonpositive_scale", lambda: clock.observe(moments, Q(0), Q(0), h, budget))
        reject("unit_shape_outside_strict_domain",
               lambda: clock.at_shape(moments, Q(1), budget))
        result["checks"]["eight_domain_and_identifiability_controls"] = (
            len(result["negative_controls"]) == 8
            and all(x["rejected"] for x in result["negative_controls"]))
        proposed_dir = out / "proposed"
        proposed_dir.mkdir()

        for ci, C_target in enumerate(C_targets):
            proposal = clock.invert_shape(moments, C_target, branch_info, budget)
            result["shape_proposals"].append(proposal)
            if proposal["true_root_distance_upper"] > Q(1,10**10):
                raise ValueError("fixed analytic shape proposal gate")
            for rate in rate_targets:
                F_target = (1 - h * rate)**2 * C_target
                if admit_target(rate, F_target, h, budget) != C_target:
                    raise ArithmeticError("target normalization identity")
            for kind in ("f64", "f32"):
                tolerance = Q(1, 10**9 if kind == "f64" else 10**7)
                budget.tick("shape_encodings")
                theta_raw, theta_actual = encode_scalar(proposal["proposal"], kind)
                if not branch[0] <= theta_actual <= branch[1]:
                    raise ValueError("encoded shape outside frozen branch")
                shape = clock.at_shape(moments, theta_actual, budget)
                shape_record = {"C_index": ci, "format": kind,
                                "bytes_hex": theta_raw.hex(), "actual": theta_actual,
                                "observation": shape,
                                "C_error_upper": error_upper(shape["C"], C_target)}
                result["encoded_shapes"].append(shape_record)
                if shape_record["C_error_upper"] > tolerance:
                    raise ValueError("encoded shape C gate")
                for ri, rate in enumerate(rate_targets):
                    s_proposal = clock.scale_for_rate(shape, rate, h, budget)
                    budget.tick("scale_encodings")
                    s_raw, s_actual = encode_scalar(s_proposal, kind)
                    name = "C%d_R%d_%s.field" % (ci, ri, kind)
                    payload = theta_raw + s_raw
                    record = {"name": name, "C_index": ci, "rate_index": ri,
                              "format": kind, "status": "write_started",
                              "scale_proposal": s_proposal, "accepted": False}
                    result["fields"].append(record)
                    field_identity = atomic_bytes(proposed_dir / name, payload, writes)
                    record.update(status="decode_started", identity=field_identity)
                    actual_payload = (proposed_dir / name).read_bytes()
                    writes["field_decode_reads"] += 1
                    fmt = "<dd" if kind == "f64" else "<ff"
                    actual_values = struct.unpack(fmt, actual_payload)
                    theta_read, s_read = map(Fraction.from_float, actual_values)
                    if (theta_read, s_read) != (theta_actual, s_actual):
                        raise IOError("decoded field differs from encoded parameters")
                    budget.tick("terminal_field_checks")
                    record.update(status="observation_started",
                                  bytes_hex=actual_payload.hex(),
                                  vartheta=theta_read, scale=s_read)
                    physical = clock.observe(moments, theta_read, s_read, h, budget)
                    F_target = (1 - h*rate)**2 * C_target
                    errors = {"rate": error_upper(physical["rate"], rate),
                              "Fano": error_upper(physical["Fano"], F_target),
                              "C": error_upper(physical["shape"]["C"], C_target)}
                    passed = all(value <= tolerance for value in errors.values())
                    record.update(status="completed", accepted=passed,
                                  observation=physical, target_rate=rate,
                                  target_Fano=F_target, target_C=C_target,
                                  absolute_gate=tolerance, errors_upper=errors)
                    save_json(out / "PROGRESS.json", result, writes)
        expected_counts = {
            "five_moment_constructions": 1, "branch_checks": 2,
            "algebraic_inverse_calls": 4, "quadratic_calls": 3,
            "algebraic_sqrt_calls": 3, "shape_queries": 30,
            "scale_proposals": 18, "physical_observations": 19,
            "kernel_calls": 1, "kernel_terms": 50,
            "shape_encodings": 6, "scale_encodings": 18,
            "terminal_field_checks": 18, "target_admissions": 13,
            "negative_controls": 8, "analytic_identity_checks": 1,
        }
        count_ok = all(budget.counts[k] == v for k, v in expected_counts.items())
        result["structural_expected_counts"] = expected_counts
        result["checks"]["fixed_actual_counts"] = count_ok
        result["checks"]["all_eighteen_encoded_fields"] = (
            len(result["fields"]) == 18 and all(x["accepted"] for x in result["fields"]))
        if not all(result["checks"].values()):
            result["status"] = "endpoint_contract_rejected"
        else:
            qualification_ready = True
            result["status"] = "qualified_pending_source_postflight"

    except BaseException as error:
        result.update(status="failed", accepted=False)
        result["failures"].append({"type": type(error).__name__, "message": str(error)})
    finally:
        if budget is not None:
            result["science_seconds_through_computation"] = time.monotonic() - budget.started
            result["budget"] = {"limits": LIMITS, "admitted_attempts": dict(budget.counts),
                                "all_attempts": dict(budget.attempts)}
            if result["science_seconds_through_computation"] > 20:
                qualification_ready = False
                result["failures"].append({"type": "TimeoutError",
                                           "message": "20 second science deadline exceeded"})
                result["status"] = "failed"
        for label, (path, expected) in sources.items():
            try:
                observed = identity(path)
                result["source_after"][label] = dict(observed, path=str(path))
                if (observed["sha256"] != expected
                        or result["source_after"][label] != result["source_before"].get(label)):
                    raise ValueError("source postflight mismatch")
            except BaseException as error:
                result["postflight_failures"].append({
                    "source": label, "type": type(error).__name__, "message": str(error)})
        result["checks"]["source_postflight"] = not result["postflight_failures"]
        if result["postflight_failures"]:
            qualification_ready = False
            result["status"] = "failed"
        if qualification_ready and not result["failures"] and all(result["checks"].values()):
            try:
                qualified_dir = out / "qualified"
                qualified_dir.mkdir()
                for record in result["fields"]:
                    raw = (out / "proposed" / record["name"]).read_bytes()
                    if hashlib.sha256(raw).hexdigest() != record["identity"]["sha256"]:
                        raise IOError("proposed field changed before qualification copy")
                    actual = atomic_bytes(qualified_dir / record["name"], raw, writes)
                    if actual != record["identity"]:
                        raise IOError("qualified field copy identity")
                    record["qualified_identity"] = actual
                    result["qualified_field_files"] += 1
                if result["qualified_field_files"] != 18:
                    raise ValueError("incomplete qualified field set")
                result.update(status="completed", accepted=True)
            except BaseException as error:
                result.update(status="failed", accepted=False)
                result["failures"].append({"phase": "qualification_copy",
                                           "type": type(error).__name__, "message": str(error)})
        result["artifact_io_before_final_result"] = dict(writes)
        result["elapsed_before_result_write_seconds"] = time.monotonic() - START
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result["rusage"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                            "maximum_rss_bytes": usage.ru_maxrss * 1024}
        result_identity = save_json(out / "RESULTS.json", result, writes)
        receipt = {
            "schema": "hepta.hcsn.clock-shape-execution-receipt.v1",
            "request_id": REQUEST, "execution_id": result["execution_id"],
            "status": result["status"], "accepted": result["accepted"],
            "result": result_identity,
            "elapsed_through_result_write_seconds": time.monotonic() - START,
            "artifact_io_through_result_write": dict(writes),
            "proposed_fields_recorded": len(result["fields"]),
            "qualified_fields_written": result["qualified_field_files"],
            "runtime_adopted": False, "children_started": 0,
        }
        save_json(out / "EXECUTION_RECEIPT.json", receipt, writes)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if result["accepted"] else 2


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(main())
