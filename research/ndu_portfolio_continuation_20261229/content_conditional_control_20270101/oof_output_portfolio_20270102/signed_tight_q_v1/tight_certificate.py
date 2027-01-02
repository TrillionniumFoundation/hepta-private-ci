"""Exact tight-Q comparison using three previously saved public scalar reports."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

PINS = {
    "original": (96878, "9f4130b61baa597bf116cd07c17b19e87fb551a298a933816b9360531d4f7adc"),
    "readback": (30101, "2cc29acd1da433c803f7c6f3389ff89405795b432d54b8fd0320262b26ba9d9b"),
    "conservative": (46637, "0165f94a005543e9a75166ed14dbebf0bc17f094cdae6b617860c995f850de96")}
BLOBS = {
    "original": "51c09146cc443220b1a71d0e3d5557a84db30c27",
    "readback": "727d46ebfd2a5fb88d5fb20bbcc71af164611d9b",
    "conservative": "3db2fa589f4cc10e7152275bf1312a49b3261c0d"}
CONSERVATIVE_FREEZE = "01ca09008f4bcc2e3b619d87b32ff3a10535a8d292f3b5a4208bbf71790a70b8"
OLD_FREEZE = "fc18bc5c0bbdb16d2872fce212cb53996cd66a68699ac81439ee18b1125ec4d6"
BETA = F(3602879701896397, 1 << 55)
AH = F(2296835809958953, 1 << 51)
LAM = F(5764607523034235, 1 << 60)
Q_BOUND = F(1, 2)
L_BOUND = (1 + 8 * BETA) / 2
RIDGES = (1e-6, .001, 1., 1000.)
NEGATIVE = "STRICTLY_NEGATIVE_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"
FILES = ("INPUT_REFERENCE.json", "PROTOCOL_ZH.md", "tight_certificate.py")
CAPS = {"reports_attempted":4, "reports_validated":4,
        "ratio_fields_attempted":60, "ratio_fields_decoded":60, "saved_Q_fields_attempted":4,
        "candidate_attempts":4, "candidates_completed":4,
        "dyadic_attempts":4, "power_candidates":8,
        "step_checks":32, "selection_comparisons":3}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inc(work, name):
    work[name] += 1
    require(work[name] <= CAPS[name], "declared work cap: " + name)


def ratio(row, work):
    inc(work, "ratio_fields_attempted")
    require(type(row) is dict and set(row) == {"numerator", "denominator"},
            "exact ratio fields")
    require(all(type(v) is str and 0 < len(v) <= 4096 for v in row.values()),
            "bounded integer strings")
    n, d = int(row["numerator"]), int(row["denominator"])
    require(d > 0 and str(n) == row["numerator"] and str(d) == row["denominator"],
            "canonical signed numerator and positive denominator")
    value = F(n, d)
    require((value.numerator, value.denominator) == (n, d), "reduced ratio")
    inc(work, "ratio_fields_decoded")
    return value


def encoded(x):
    if type(x) is F:
        return {"numerator":str(x.numerator), "denominator":str(x.denominator)}
    if type(x) is dict:
        return {k:encoded(v) for k,v in x.items()}
    if type(x) in (list, tuple):
        return [encoded(v) for v in x]
    return x


def unique_pairs(items):
    out = {}
    for key, value in items:
        require(key not in out, "duplicate JSON field")
        out[key] = value
    return out


def finite_float(text):
    value = float(text)
    require(math.isfinite(value), "finite JSON number")
    return value


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_float=finite_float,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("finite JSON")))


def dyadic(cap, work):
    inc(work, "dyadic_attempts")
    require(0 < cap <= 1, "positive bounded dyadic ceiling")
    k = max(0, cap.denominator.bit_length() - cap.numerator.bit_length())
    if k > 1074:
        return None
    inc(work, "power_candidates")
    alpha = F(1, 1 << k)
    if alpha > cap:
        k += 1
        if k > 1074:
            return None
        inc(work, "power_candidates")
        alpha = F(1, 1 << k)
    return k, alpha




def certificate_set(obj, readback, previous, work):
    require(obj["schema"] == "hepta.oof-output-direction-actual.v1" and
        obj["source_freeze_sha256"] == OLD_FREEZE and
        obj["functional_completion"] is True and obj["inputs_unchanged"] is True and
        obj["error"] is None, "completed original direction evidence")
    require(obj["primary_support"] == "original_common_value_guard" and
        obj["ridge_order"] == list(RIDGES) and len(obj["reports"]) == 4,
        "four fixed original rays and broad support")
    require(readback["schema"] == "hepta.oof-output-independent-readback.v3" and
        readback["reader_version"] == 3 and readback["passed"] is True and
        readback["check_count"] == 81 and readback["actual_source_freeze_sha256"] == OLD_FREEZE and
        readback["originals"]["result"] == dict(bytes=PINS["original"][0],
            sha256=PINS["original"][1]) and readback["originals"]["ray"] == dict(
            bytes=161767, sha256="25273e2a3e8260b88b4e0545d5dc2bc99c388e8a02b5fb42ba93f90b97f75e41") and
        len(readback["ray_summaries"]) == 4, "fixed completed exact aggregate readback")
    require(previous["schema"] == "hepta.signed-oof-support-only-actual.v1" and
        previous["source_freeze_sha256"] == CONSERVATIVE_FREEZE and
        previous["functional_completion"] is True and previous["error"] is None and
        previous["source_unchanged"] is True and previous["inputs_unchanged"] is True and
        previous["input_before"] == dict(bytes=PINS["original"][0], sha256=PINS["original"][1]) and
        len(previous["certificates"]["cases"]) == 4, "unchanged conservative actual")
    cases = []
    for index, report in enumerate(obj["reports"]):
        inc(work, "reports_attempted")
        require(type(report["index"]) is int and report["index"] == index and
                report["ridge"] == RIDGES[index], "fixed ray order")
        d = report["direction"]
        require(d["output_path"] == "alpha_times_stored_post_tanh_output" and
                d["support_key"] == "original_common_value_guard" and
                d["decision"] == NEGATIVE and d["uniform_atoms"] == 128,
                "original fixed output-ray contract")
        require(d["image_atoms_observed"] is False and
                d["original_image_moments_reconstructed"] is False and
                d["head_scaling_equivalence_claimed"] is False and
                d["global_simplex_optimality_claimed"] is False and
                d["finite_step_selected"] is False, "original evidence scope")
        profile = tuple(ratio(d[k], work) for k in
                        ("beta_word_exact", "a_H_word_exact", "lambda_word_exact"))
        require(profile == (BETA, AH, LAM), "unchanged exact quality coefficients")
        require(type(d["image_support"]) is list and len(d["image_support"]) == 2 and
                tuple(ratio(x, work) for x in d["image_support"]) == (F(-4), F(0)) and
                ratio(d["image_mass"], work) == F(1, 2), "fixed original support and masses")
        A = ratio(d["A"], work)
        require(type(d["F_direction_interval"]) is list and
                len(d["F_direction_interval"]) == 2, "one original direction interval")
        lo, hi = (ratio(x, work) for x in d["F_direction_interval"])
        require(lo <= hi < 0 and abs(A) <= F(1, 2), "negative direction and bounded covariance")
        qrow, old = readback["ray_summaries"][index], previous["certificates"]["cases"][index]
        require(qrow["index"] == old["index"] == index and
                qrow["ridge"] == old["ridge"] == RIDGES[index] and
                old["status"] == "CERTIFIED_IDEAL_OOF_DUAL_RETENTION_STEP" and
                old["original_A"] == d["A"] and
                old["original_F_direction_interval"] == d["F_direction_interval"],
                "same ray, original A/direction and completed conservative certificate")
        require(ratio(qrow["A"], work) == A, "Q aggregate shares original A")
        inc(work, "saved_Q_fields_attempted")
        Q = ratio(qrow["speech_weighted_output_square"], work)
        require(0 < Q <= Q_BOUND and 2 * A * A <= Q,
                "positive exact Q and support Cauchy consistency")
        old_alpha, old_df, old_du, old_dm = (ratio(old[k], work) for k in
            ("alpha", "delta_F_lower", "delta_U_lower", "mean_speech_OOF_MSE_decrease_lower"))
        require(0 < old_alpha <= 1 and min(old_df, old_du, old_dm) > 0,
                "positive conservative comparison")
        inc(work, "reports_validated")
        inc(work, "candidate_attempts")
        ar, gl, gu = -A, -hi, -lo
        L = (1 + 8 * BETA) * Q
        case = {"index":index, "ridge":RIDGES[index], "output_sign":-1,
                "original_A":A, "reversed_A":ar,
                "original_F_direction_interval":[lo,hi],
                "reversed_F_direction_interval":[gl,gu], "exact_saved_Q":Q,
                "L_upper":L, "conservative_Q_upper":Q_BOUND,
                "conservative_L_upper":L_BOUND, "conservative_alpha":old_alpha}
        if ar <= 0:
            case["status"] = "NO_STEP_EXTRA_MEAN_MSE_CONSTRAINT"
        else:
            cap = min(F(1), gl / L, ar / Q)
            case["ceiling"] = cap
            picked = dyadic(cap, work)
            if picked is None:
                case["status"] = "NO_REPRESENTABLE_DYADIC_STEP"
            else:
                k, alpha = picked
                df, dm = alpha * gl / 2, 2 * ar * alpha
                du = df / AH
                actual_dm = 4 * ar * alpha - 2 * Q * alpha * alpha
                step_ratio = alpha / old_alpha
                checks = {}
                predicates = (
                    ("dyadic_and_largest", lambda: alpha.numerator == 1 and
                        alpha.denominator == 1 << k and 0 <= k <= 1074 and
                        0 < alpha <= cap < 2 * alpha),
                    ("all_three_caps", lambda: alpha <= 1 and L * alpha <= gl and Q * alpha <= ar),
                    ("F_remainder", lambda: alpha * gl - L * alpha * alpha / 2 >= df > 0),
                    ("mean_MSE_remainder", lambda: actual_dm >= dm > 0),
                    ("inverse_transfer", lambda: du * AH == df and AH > LAM >= 0),
                    ("monotone_support", lambda: 0 <= 4 * BETA <= 1 and 0 < Q <= Q_BOUND and L <= L_BOUND),
                    ("conservative_step_not_larger", lambda: alpha >= old_alpha),
                    ("same_bound_scaling", lambda: step_ratio >= 1 and df == old_df * step_ratio and
                        du == old_du * step_ratio and dm == old_dm * step_ratio))
                for name, predicate in predicates:
                    inc(work, "step_checks")
                    checks[name] = predicate()
                    require(checks[name], "finite-step check: " + name)
                case.update(status="CERTIFIED_IDEAL_OOF_DUAL_RETENTION_STEP",
                    alpha=alpha, dyadic_exponent=-k, delta_F_lower=df,
                    delta_U_lower=du, mean_speech_OOF_MSE_decrease_lower=dm,
                    ideal_real_mean_speech_OOF_MSE_decrease_exact=actual_dm,
                    step_and_lower_bound_factor_vs_conservative=step_ratio, checks=checks)
        inc(work, "candidates_completed")
        cases.append(case)
    best = None
    for case in cases:
        if case["status"] != "CERTIFIED_IDEAL_OOF_DUAL_RETENTION_STEP":
            continue
        if best is None:
            best = case
        else:
            inc(work, "selection_comparisons")
            if case["delta_F_lower"] > best["delta_F_lower"]:
                best = case
    return {"schema":"hepta.signed-oof-tight-q-certificates.v1",
        "authority":"DENY_ALL", "cases":cases,
        "selected_index":None if best is None else best["index"],
        "selection_rule":"largest certified F lower bound; exact tie uses original index",
        "Q_source":"previous exact row-aggregate readback v3; not new row reductions",
        "signed_family":"sum(abs(w)) <= 1; delivered output is linear before fixed scoring",
        "scope":"four negative rays only; no joint signed optimization",
        "quality_function":"mean(Y)-beta*(sqrt(1+Var(Y))-1)",
        "direction_intervals_changed":False, "image_support_changed":False,
        "joint_signed_optimality_claimed":False, "nonnegative_simplex_result_revised":False,
        "physical_adoption_authorized":False, "deployment_or_new_holdout_claimed":False,
        "PCM16_nonzero_claimed":False, "PCM16_quality_gain_claimed":False,
        "extra_MSE_constraint_applied":True}

def identity_read(path, cap, io, kind):
    io[kind + "_read_attempts"] += 1
    started = time.perf_counter()
    try:
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap,
                "regular bounded file: " + str(path))
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino),
                    "open identity")
            raw = stream.read(cap + 1)
            io[kind + "_bytes_read"] += len(raw)
            after_fd = os.fstat(stream.fileno())
        after = path.lstat()
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        require(all(getattr(before, k) == getattr(after_fd, k) == getattr(after, k)
                    for k in fields) and len(raw) == before.st_size <= cap,
                "stable read identity")
        io[kind + "_reads_completed"] += 1
        return raw, {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
    except BaseException:
        io[kind + "_read_failures"] += 1
        raise
    finally:
        io["read_seconds"] += time.perf_counter() - started


def source_identity(here, expected, io):
    raw, identity = identity_read(here / "SOURCE_FREEZE.json", 32768, io, "control")
    require(identity["sha256"] == expected, "caller-bound source freeze")
    manifest = decode(raw)
    require(manifest["schema"] == "hepta.signed-oof-tight-q-source.v1" and
            tuple(sorted(manifest["files"])) == tuple(sorted(FILES)),
            "closed source set")
    out = {"SOURCE_FREEZE.json":identity}
    for name in FILES:
        _, out[name] = identity_read(here / name, 131072, io, "control")
        require(out[name] == manifest["files"][name], "source pin: " + name)
    return out


def write_new(path, value):
    raw = (json.dumps(encoded(value), ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode("utf-8")
    require(len(raw) <= 1048576, "bounded output")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}


def deadline(_signum, _frame):
    raise TimeoutError("fixed 15 second certificate deadline")



def main():
    started = time.perf_counter()
    parser = argparse.ArgumentParser()
    for name in PINS:
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=False, exist_ok=False)
    write_new(output / "ONCE.json", {
        "schema":"hepta.signed-oof-tight-q-once.v1", "pid":os.getpid(),
        "source_freeze_sha256":args.freeze_sha256, "input_pins":PINS,
        "retry_authorized":False, "parent_run_complete":False})
    work = dict.fromkeys(CAPS, 0)
    io = {k + suffix:0 for k in ("input", "control") for suffix in
          ("_read_attempts", "_reads_completed", "_read_failures", "_bytes_read")}
    io["read_seconds"] = 0.0
    result = {"schema":"hepta.signed-oof-tight-q-actual.v1",
        "source_freeze_sha256":args.freeze_sha256,
        "functional_completion":False, "error":None, "certificates":None,
        "source_before":None, "source_after":None, "input_before":{}, "input_after":{},
        "inputs_unchanged":False, "source_unchanged":False, "work":work,
        "work_caps":CAPS, "io":io, "input_git_blobs":BLOBS,
        "models":0, "inverse_roots":0, "coordinate_dots":0, "fits":0,
        "transcendental_evaluations":0, "sqrt_isqrt":0,
        "new_saved_row_aggregate_reductions":0, "private_per_row_Q_reads":0,
        "image_atom_reads":0, "validation_test_reads":0, "physical_weights_or_waveforms_written":0,
        "old_science_or_readback_reexecuted":False, "adoption_authority":"DENY_ALL"}
    try:
        require(sys.version_info >= (3, 11), "Python arbitrary precision stdlib profile")
        sys.set_int_max_str_digits(16384)
        affinity = os.sched_getaffinity(0)
        require(bool(affinity), "available CPU")
        os.sched_setaffinity(0, {min(affinity)})
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(15)
        result["runtime"] = {"python":sys.version, "cpu_affinity":sorted(os.sched_getaffinity(0)),
            "address_space_bytes":256*1024*1024, "cpu_seconds":5,
            "wall_alarm_seconds":15, "child_processes_created":0}
        here = Path(__file__).resolve().parent
        result["source_before"] = source_identity(here, args.freeze_sha256, io)
        inputs = {}
        for name, (size, digest) in PINS.items():
            raw, result["input_before"][name] = identity_read(Path(getattr(args, name)), size, io, "input")
            require(result["input_before"][name] == {"bytes":size, "sha256":digest},
                    "original saved input bytes: " + name)
            inputs[name] = decode(raw)
        result["certificates"] = certificate_set(inputs["original"], inputs["readback"],
                                                  inputs["conservative"], work)
        for name, (size, _) in PINS.items():
            _, result["input_after"][name] = identity_read(Path(getattr(args, name)), size, io, "input")
        result["source_after"] = source_identity(here, args.freeze_sha256, io)
        result["inputs_unchanged"] = result["input_before"] == result["input_after"]
        result["source_unchanged"] = result["source_before"] == result["source_after"]
        require(result["inputs_unchanged"] and result["source_unchanged"],
                "before-after source and input identity")
        result["functional_completion"] = True
    except BaseException as error:
        result["error"] = {"type":type(error).__name__, "message":str(error),
                           "traceback":traceback.format_exc()}
    finally:
        signal.alarm(0)
        result["host_elapsed_seconds_before_result_write"] = time.perf_counter() - started
        receipt = write_new(output / "RESULT.json", result)
    print(json.dumps({"functional_completion":result["functional_completion"],
                      "result":receipt, "work":work}, sort_keys=True))
    return 0 if result["functional_completion"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
