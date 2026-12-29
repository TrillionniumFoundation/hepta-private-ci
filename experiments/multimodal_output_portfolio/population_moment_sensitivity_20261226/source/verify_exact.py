"""One bounded exact mathematical verification. No Rust/model/bank/codec import."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_sensitivity import ExactWork, moments_tangent, regression_tangent, reverse, pairing, matmul, inv_small
from independent_polynomial import PolynomialArithmetic, raw_polynomial_reference
from fixed_examples import scalar_fixture, matrix_fixture, at_zero

GROUPS = (
    "Q1_nonuniform_nonlinear_polynomial",
    "Q2_weight_state_continuation_fee_and_reverse",
    "Q3_matrix_orientation_independent_polynomial",
    "Q4_duration_storage_and_physical_units",
    "Q5_two_atoms_rank_refusal",
    "Q6_parameter_dependent_coordinate_transform",
    "Q7_standardized_nonuniform_two_point",
)


def plain(value):
    if type(value) is Q:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("unsupported exact retained value")


def encoded(value):
    return (json.dumps(plain(value), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


class Retainer:
    def __init__(self, root, cap=4 * 1024 * 1024):
        self.root, self.cap = root, cap
        self.used = 0
        self.files = []

    def save(self, name, value):
        data = encoded(value)
        if self.used + len(data) > self.cap:
            raise ValueError("fixed output byte limit")
        path = self.root / name
        with path.open("xb", buffering=0) as stream:
            pos = 0
            while pos < len(data):
                written = stream.write(data[pos:])
                if written is None or written <= 0:
                    raise OSError("no write progress")
                pos += written
            os.fsync(stream.fileno())
        actual = path.read_bytes()
        if actual != data:
            raise OSError("retained bytes mismatch")
        self.used += len(data)
        self.files.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        return self.files[-1]


def matrix_part(pairs, index):
    return [[pair[index] for pair in row] for row in pairs]


def vector_part(pairs, index):
    return [pair[index] for pair in pairs]


def execute(retain, deadline):
    work, reference = ExactWork(), PolynomialArithmetic()
    counts = {"moment_tangent_returns": 0, "regression_attempts": 0, "regression_returns": 0,
              "independent_raw_polynomial_returns": 0, "reverse_returns": 0,
              "expected_rank_refusals": 0, "group_returns": 0, "assertions": 0,
              "operator_requests": 0, "operator_returns": 0, "operator_exceptions": 0}
    completed = []

    def enter():
        if time.monotonic() > deadline:
            raise TimeoutError("fixed cooperative mathematical deadline")

    def invoke(kind, request, function):
        enter()
        counts["operator_requests"] += 1
        prefix = "CALL_%03d_%s" % (counts["operator_requests"], kind)
        retain.save(prefix + ".REQUEST.json", request)
        try:
            value = function()
        except BaseException as exc:
            counts["operator_exceptions"] += 1
            retain.save(prefix + ".EXCEPTION.json", {"type": type(exc).__name__, "message": str(exc)})
            raise
        counts["operator_returns"] += 1
        retain.save(prefix + ".RETURN.json", value)
        return value

    def mt(*args):
        value = invoke("moments", args, lambda: moments_tangent(*args, work))
        counts["moment_tangent_returns"] += 1
        return value

    def solve(m):
        counts["regression_attempts"] += 1
        value = invoke("regression", m, lambda: regression_tangent(m, work))
        counts["regression_returns"] += 1
        return value

    def rp(f):
        value = invoke("polynomial", f, lambda: raw_polynomial_reference(f["weights"], f["x"], f["y"], reference))
        counts["independent_raw_polynomial_returns"] += 1
        return value

    def rv(m, z, G, h=None, k=None):
        value = invoke("reverse", {"moments": m, "regression": z, "G": G, "h": h, "k": k},
                       lambda: reverse(m, z, G, work, h, k))
        counts["reverse_returns"] += 1
        return value

    def finish(name, raw, assertions):
        # Complete mathematical returns are durable before their assertion gate.
        retain.save(name + ".RETURN.json", raw)
        counts["group_returns"] += 1
        checks = {key: bool(value) for key, value in assertions.items()}
        counts["assertions"] += len(checks)
        retain.save(name + ".CHECK.json", checks)
        if not all(checks.values()):
            raise AssertionError(name + ": " + ", ".join(k for k, v in checks.items() if not v))
        completed.append(name)
        enter()

    try:
        enter()
        f = scalar_fixture()
        inputs = at_zero(f)
        m = mt(*inputs)
        z = solve(m)
        pr = rp(f)
        expected = {"p": [Q(1, 4), Q(1, 2), Q(1, 4)],
                    "dp": [Q(1, 8), Q(-1, 2), Q(3, 8)],
                    "mu": [Q(1, 4)], "nu": [Q(7, 8)], "dmu": [Q(7, 8)], "dnu": [Q(1, 32)],
                    "C": [[Q(19, 16)]], "B": [[Q(5, 4)]],
                    "dC": [[Q(-5, 16)]], "dB": [[Q(75, 128)]],
                    "Z": [[Q(20, 19)]], "dZ": [[Q(2225, 2888)]]}
        actual = {**m, **z}
        checks = {"hand_" + k: actual[k] == v for k, v in expected.items()}
        for key in ("C", "B", "Z"):
            checks["independent_" + key] = actual[key] == matrix_part(pr[key + "_pairs"], 0)
            checks["independent_d" + key] = actual["d" + key] == matrix_part(pr[key + "_pairs"], 1)
        finish(GROUPS[0], {"inputs": f, "centered_return": m, "regression_return": z,
                          "independent_raw_polynomials": pr, "predeclared_hand_values": expected}, checks)

        enter()
        weights, x, y, dw, dx, dy = inputs
        zero_weights = [Q(0)] * 3
        zero_values = [[Q(0)] for _ in range(3)]
        channels = {}
        channel_directions = (
            ("weight", dw, zero_values, zero_values),
            ("state", zero_weights, dx, zero_values),
            ("continuation", zero_weights, zero_values, f["continuation_direction"]),
            ("fee", zero_weights, zero_values, [[-v[0]] for v in f["fee_direction"]]),
        )
        for label, wdot, xdot, ydot in channel_directions:
            enter()
            mi = mt(weights, x, y, wdot, xdot, ydot)
            zi = solve(mi)
            channels[label] = {"dC": mi["dC"], "dB": mi["dB"], "dZ": zi["dZ"]}
        bars = rv(m, z, [[Q(1)]])
        reverse_pair = work.add(work.total(work.mul(a, b) for a, b in zip(bars["bar_w"], dw)),
                                work.add(pairing(bars["bar_x"], dx, work), pairing(bars["bar_y"], dy, work)))
        sum_channels = work.total(row["dZ"][0][0] for row in channels.values())
        omitted = {name: work.sub(z["dZ"][0][0], row["dZ"][0][0]) for name, row in channels.items()}
        shifted_y = [[work.sub(row[0], Q(2, 7))] for row in y]
        shifted_dy = [[work.sub(row[0], Q(3, 11))] for row in dy]
        shifted_m = mt(weights, x, shifted_y, dw, dx, shifted_dy)
        shifted_z = solve(shifted_m)
        channel_expected = {"weight": Q(125, 1444), "state": Q(235, 361),
                            "continuation": Q(2, 19), "fee": Q(-11, 152)}
        finish(GROUPS[1], {"channels": channels, "reverse": bars, "reverse_pair": reverse_pair,
                          "sum_channels": sum_channels, "omission_derivatives": omitted,
                          "common_fee_shift": {"fee": Q(2, 7), "fee_direction": Q(3, 11),
                                               "moments": shifted_m, "regression": shifted_z}},
               {"channel_" + k: channels[k]["dZ"][0][0] == v for k, v in channel_expected.items()} |
               {"channels_sum_full": sum_channels == z["dZ"][0][0],
                "reverse_pair_full": reverse_pair == z["dZ"][0][0],
                "all_four_omissions_differ": all(v != z["dZ"][0][0] for v in omitted.values()),
                "common_fee_leaves_covariance_and_Z": shifted_m["C"] == m["C"] and shifted_m["B"] == m["B"] and shifted_z == z,
                "common_fee_changes_mean": shifted_m["nu"][0] == m["nu"][0] - Q(2, 7) and shifted_m["dnu"][0] == m["dnu"][0] - Q(3, 11)})

        enter()
        mf = matrix_fixture()
        mi = at_zero(mf)
        mm = mt(*mi)
        mz = solve(mm)
        mr = rp(mf)
        mb = rv(mm, mz, mf["seed_Z"], mf["seed_mu"], mf["seed_nu"])
        left = work.total([pairing(mf["seed_Z"], mz["dZ"], work),
                           work.total(work.mul(a, b) for a, b in zip(mf["seed_mu"], mm["dmu"])),
                           work.total(work.mul(a, b) for a, b in zip(mf["seed_nu"], mm["dnu"]))])
        right = work.total([work.total(work.mul(a, b) for a, b in zip(mb["bar_w"], mi[3])),
                            pairing(mb["bar_x"], mi[4], work), pairing(mb["bar_y"], mi[5], work)])
        matrix_checks = {"vjp_jvp_pairing": left == right, "nonzero_total_direction": left != 0,
                         "raw_weight_gauge": work.total(work.mul(a, b) for a, b in zip(mb["bar_w"], mi[0])) == 0}
        for key, obj in (("C", mm), ("B", mm), ("Z", mz)):
            matrix_checks["independent_" + key] = obj[key] == matrix_part(mr[key + "_pairs"], 0)
            matrix_checks["independent_d" + key] = obj["d" + key] == matrix_part(mr[key + "_pairs"], 1)
        for key in ("mu", "nu"):
            matrix_checks["independent_" + key] = mm[key] == vector_part(mr[key + "_pairs"], 0)
            matrix_checks["independent_d" + key] = mm["d" + key] == vector_part(mr[key + "_pairs"], 1)
        finish(GROUPS[2], {"inputs": mf, "centered_return": mm, "regression_return": mz,
                          "independent_raw_polynomials": mr, "cotangents": mb,
                          "seed_pairing": left, "input_pairing": right}, matrix_checks)

        enter()
        h, dh = f["duration"]
        C, B, dC, dB, Z = (m["C"][0][0], m["B"][0][0], m["dC"][0][0], m["dB"][0][0], z["Z"][0][0])
        Sigma = work.div(C, h)
        rhs = work.div(B, h)
        dSigma = work.sub(work.div(dC, h), work.div(work.mul(C, dh), work.mul(h, h)))
        drhs = work.sub(work.div(dB, h), work.div(work.mul(B, dh), work.mul(h, h)))
        rate_dZ = work.div(work.sub(drhs, work.mul(Z, dSigma)), Sigma)
        wrong_rhs = work.div(work.sub(work.div(dB, h), work.mul(Z, dSigma)), Sigma)
        wrong_covariance = work.div(work.sub(drhs, work.mul(Z, work.div(dC, h))), Sigma)
        finish(GROUPS[3], {"h": h, "dh": dh, "Sigma": Sigma, "rhs": rhs,
                          "dSigma": dSigma, "drhs": drhs, "consistent_dZ": rate_dZ,
                          "omit_rhs_duration": wrong_rhs, "omit_covariance_duration": wrong_covariance},
               {"rate_covariance": Sigma == Q(19, 8), "rate_rhs": rhs == Q(5, 2),
                "rate_covariance_direction": dSigma == Q(-29, 16), "rate_rhs_direction": drhs == Q(-5, 64),
                "same_Z_direction": rate_dZ == z["dZ"][0][0],
                "one_sided_scaling_error_plus": wrong_rhs - rate_dZ == Q(10, 19),
                "one_sided_scaling_error_minus": wrong_covariance - rate_dZ == Q(-10, 19)})

        enter()
        rank_input = ([Q(1), Q(3)], [[Q(0), Q(0)], [Q(1), Q(2)]], [[Q(0)], [Q(1)]],
                      [Q(0), Q(0)], [[Q(0), Q(0)], [Q(0), Q(0)]], [[Q(0)], [Q(0)]])
        rm = mt(*rank_input)
        refusal = None
        try:
            solve(rm)
        except ValueError as exc:
            refusal = {"type": type(exc).__name__, "message": str(exc)}
            counts["expected_rank_refusals"] += 1
        determinant = work.sub(work.mul(rm["C"][0][0], rm["C"][1][1]),
                               work.mul(rm["C"][0][1], rm["C"][1][0]))
        finish(GROUPS[4], {"input": rank_input, "moments": rm, "determinant": determinant, "refusal": refusal},
               {"exact_rank_defect": determinant == 0,
                "positive_marginal_variances_do_not_imply_full_rank": rm["C"][0][0] > 0 and rm["C"][1][1] > 0,
                "full_rank_regression_refused": refusal is not None and refusal["message"] == "covariance not positive definite"})

        enter()
        L = [[Q(2), Q(0)], [Q(1), Q(3)]]
        dL = [[Q(1, 4), Q(0)], [Q(-1, 2), Q(1, 3)]]
        ZL = matmul(mz["Z"], L, work)
        dZL1, dZL2 = matmul(mz["dZ"], L, work), matmul(mz["Z"], dL, work)
        dZL = [[work.add(a, b) for a, b in zip(ar, br)] for ar, br in zip(dZL1, dZL2)]
        correction = matmul(mz["Z"], dL, work)
        back = matmul([[work.sub(a, b) for a, b in zip(ar, br)] for ar, br in zip(dZL, correction)],
                      inv_small(L, work), work)
        omitted_transform = matmul(dZL, inv_small(L, work), work)
        finish(GROUPS[5], {"L": L, "dL": dL, "whitened_Z": ZL, "whitened_dZ": dZL,
                          "recovered_original_dZ": back, "omitted_transform_direction": omitted_transform},
               {"changing_coordinate_chain": back == mz["dZ"],
                "omitting_transform_is_different": omitted_transform != mz["dZ"]})

        enter()
        two_input = ([Q(4, 5), Q(1, 5)], [[Q(-1, 2)], [Q(2)]], [[Q(-1, 4)], [Q(3, 4)]],
                     [Q(-3, 50), Q(3, 50)], [[Q(-3, 32)], [Q(-3, 8)]], [[Q(1, 7)], [Q(-2, 7)]])
        tm = mt(*two_input)
        tz = solve(tm)
        finish(GROUPS[6], {"input": two_input, "moments": tm, "regression": tz,
                          "analytic_z_direction": Q(-177, 1400)},
               {"standardized_mean": tm["mu"] == [Q(0)] and tm["dmu"] == [Q(0)],
                "unit_increment_covariance": tm["C"] == [[Q(1)]] and tm["dC"] == [[Q(0)]],
                "z_matches_weighted_gap": tz["Z"] == [[Q(2, 5)]],
                "z_direction_matches_full_probability_chain": tz["dZ"] == [[Q(-177, 1400)]]})

        expected_counts = {"moment_tangent_returns": 9, "regression_attempts": 9, "regression_returns": 8,
                           "independent_raw_polynomial_returns": 2, "reverse_returns": 2,
                           "expected_rank_refusals": 1, "group_returns": 7,
                           "operator_requests": 22, "operator_returns": 21, "operator_exceptions": 1, "assertions": 56}
        # Counter evidence itself is saved before its final gate.
        retain.save("COUNTERS.json", {"actual": counts, "expected": expected_counts,
                                     "direct_arithmetic": work.report(), "reference_arithmetic": reference.report()})
        if any(counts[k] != v for k, v in expected_counts.items()) or tuple(completed) != GROUPS:
            raise AssertionError("fixed mathematical verification count differs")
        return {"schema": "ndu.population-sensitivity.exact-result.v1", "status": "PASSED",
                "groups": completed, "counts": counts, "direct_arithmetic": work.report(),
                "reference_arithmetic": reference.report(),
                "scalar": {"C": C, "B": B, "Z": Z, "dC": dC, "dB": dB,
                           "dZ": z["dZ"][0][0], "rate_dZ": rate_dZ,
                           "channel_dZ": {k: v["dZ"][0][0] for k, v in channels.items()}},
                "matrix_dZ": mz["dZ"], "matrix_pairing": left,
                "new_native_Rust_tests": 0, "model_bank_codec_LP_calls": 0,
                "claim": "exact finite rational mathematical checks; no production adoption or F64 derivative certificate"}
    except BaseException:
        retain.save("FAILED_PREFIX.json", {"completed_groups": completed, "counts": counts,
                                          "direct_arithmetic": work.report(), "reference_arithmetic": reference.report(),
                                          "last_direct": work.last, "last_reference": reference.last})
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (8, 10))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    started_wall, started_cpu = time.monotonic(), time.process_time()
    out = Path(args.output)
    out.mkdir(parents=False, exist_ok=False)
    retain = Retainer(out)
    status = 1
    errors = []
    try:
        source = Path(__file__).resolve().parent
        raw_manifest = (source / "SOURCE_MANIFEST.json").read_bytes()
        if hashlib.sha256(raw_manifest).hexdigest() != args.source_manifest_sha256:
            raise ValueError("frozen source manifest differs")
        manifest = json.loads(raw_manifest)
        members = {}
        for name, expected in manifest["files"].items():
            raw = (source / name).read_bytes()
            actual = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            if actual != expected:
                raise ValueError("frozen source differs: " + name)
            members[name] = actual
        retain.save("ADMISSION.json", {"schema": "ndu.population-sensitivity.admission.v1",
            "source_manifest_sha256": args.source_manifest_sha256, "source": members,
            "executable": sys.executable, "python_version": sys.version,
            "limits": {k: resource.getrlimit(getattr(resource, k))
                       for k in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_CORE")},
            "cooperative_seconds": 30, "new_native_Rust_tests": 0, "model_bank_codec_LP_calls": 0})
        result = execute(retain, started_wall + 30)
        retain.save("RESULT.json", result)
        status = 0
    except BaseException as exc:
        status = 1
        errors.append({"type": type(exc).__name__, "message": str(exc)})
        try:
            retain.save("FAILURE.json", {"errors": errors, "traceback": traceback.format_exc()})
        except BaseException as save_exc:
            errors.append({"type": type(save_exc).__name__, "message": str(save_exc), "stage": "failure retention"})
    finally:
        try:
            retain.save("PROCESS.json", {"status": "PASSED" if status == 0 else "FAILED",
                "exit_code": status, "errors": errors,
                "elapsed_wall_ns": int((time.monotonic() - started_wall) * 1_000_000_000),
                "elapsed_cpu_ns": int((time.process_time() - started_cpu) * 1_000_000_000)})
            retain.save("FILE_MANIFEST.json", {"schema": "ndu.population-sensitivity.files.v1",
                                               "files": list(retain.files), "saved_bytes_before_manifest": retain.used})
            archive = out.with_suffix(".original.zip")
            with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as zf:
                for path in sorted(out.iterdir()):
                    if path.is_file():
                        zf.write(path, path.name)
            with zipfile.ZipFile(archive) as zf:
                if zf.testzip() is not None:
                    raise OSError("archive CRC failure")
                for item in retain.files:
                    data = zf.read(item["path"])
                    if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                        raise OSError("archive member differs")
            data = archive.read_bytes()
            print(json.dumps({"schema": "ndu.population-sensitivity.normal-summary.v1",
                              "status": "PASSED" if status == 0 else "FAILED", "output": str(out),
                              "archive": {"path": str(archive), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()},
                              "saved_files": len(retain.files), "source_manifest_sha256": args.source_manifest_sha256,
                              "new_native_Rust_tests": 0, "model_bank_codec_LP_calls": 0}, sort_keys=True))
        except BaseException:
            status = 1
            traceback.print_exc()
    return status


if __name__ == "__main__":
    raise SystemExit(main())
