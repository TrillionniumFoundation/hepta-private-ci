"""Execute native VJP, exact rational checks, dense-solve FD, and native trajectories."""

import argparse
from fractions import Fraction as F
import itertools
import json
import math
from pathlib import Path
import random
import struct
import traceback

import numpy as np

from build import SOURCES, require, sha, write
from fraction_reference import Q, S, local_bounds, reference
from native_runtime import NativeBackward, NativeForward


def ball(rng, radius):
    while True:
        point = [rng.randint(-radius, radius) for _ in range(2)]
        if sum(x*x for x in point) <= radius*radius:
            return point


def verify(backward, forward, output):
    rng = random.Random(20261220)
    count = 0
    max_error = [0.0]*6
    max_ratio = [0.0]*6
    case_log = (output / "VALID_CASES.jsonl").open("x")

    def check(rows, ticks, parameters, label):
        nonlocal count
        got = backward.vjp(rows, ticks, parameters, label=label)
        for row, p, values in zip(rows, parameters, got, strict=True):
            expected, ideal = reference(row, ticks, p)
            require(values == expected, "native/Fraction staged mismatch")
            for j, (value, truth, bound) in enumerate(zip(values, ideal, local_bounds(row, ticks), strict=True)):
                error = abs(F(value, Q) - truth)
                require(error <= bound, "local smooth-shadow error bound")
                max_error[j] = max(max_error[j], float(error))
                max_ratio[j] = max(max_ratio[j], float(error/bound))
            case_log.write(json.dumps(dict(label=label, row=row, ticks=ticks, parameters=p, native=values)) + "\n")
            count += 1
        case_log.flush()
        return got

    try:
        for ticks, lam, omega in itertools.product((0, 1, 2, 255, 256, 511, 512),
                                                  (64, 65, 256, 511, 512), (-768, -767, -1, 0, 1, 767, 768)):
            row = ball(rng, 8*S) + ball(rng, 8*Q)
            check([row], ticks, [(lam, omega)], "parameter-boundary-grid")
        axes = [(8*S, 0), (-8*S, 0), (0, 8*S), (0, -8*S)]
        adjoints = [(8*Q, 0), (-8*Q, 0), (0, 8*Q), (0, -8*Q)]
        rows = [list(z + alpha) for z, alpha in itertools.product(axes, adjoints)]
        check(rows, 512, [(64, (-1)**i*768) for i in range(len(rows))], "state-adjoint-sphere-boundaries")
        for sign in (-1, 1):
            got = check([[S, 0, sign*2, 0]], 128, [(256, 0)], "signed-half-tie")[0]
            require(got[0] == sign and got[4] == (1 if sign > 0 else 0), "ties toward positive infinity")
        rows = [ball(rng, 8*S) + ball(rng, 8*Q) for _ in range(512)]
        parameters = [(rng.randint(64, 512), rng.randint(-768, 768)) for _ in rows]
        full = check(rows, 173, parameters, "maximum-width")
        require(check(rows[::-1], 173, parameters[::-1], "permuted-width") == full[::-1], "row independence")
        zero = check(rows[:32], 0, parameters[:32], "zero-delta")
        require(all(g[:2] == row[2:] and g[2:] == [0]*4 for row, g in zip(rows[:32], zero, strict=True)), "zero delta identity")

        # A dense solver and central differences are independent of the closed-form integer oracle.
        fd_ideal_max = fd_native_max = 0.0
        jmatrix = np.array([[0.0, -1.0], [1.0, 0.0]])
        for _ in range(48):
            ticks, lam, omega = rng.randint(16, 480), rng.randint(128, 448), rng.randint(-512, 512)
            row = ball(rng, 2*S) + ball(rng, 2*Q)
            z, alpha = np.array(row[:2])/S, np.array(row[2:])/Q
            delta, p = ticks/256, np.array([lam/256, omega/256, 0.25, -0.375])
            h = ((1 + delta*p[0])*np.eye(2) - delta*p[1]*jmatrix) @ z - delta*p[2:]

            def loss(state, param):
                a = (1 + delta*param[0])*np.eye(2) - delta*param[1]*jmatrix
                return float(alpha @ np.linalg.solve(a, state + delta*param[2:]))

            estimates, epsilon = [], 2.0**-18
            for k in range(6):
                hplus, hminus, pplus, pminus = h.copy(), h.copy(), p.copy(), p.copy()
                plus, minus = (hplus, hminus) if k < 2 else (pplus, pminus)
                plus[k if k < 2 else k-2] += epsilon
                minus[k if k < 2 else k-2] -= epsilon
                estimates.append((loss(hplus, pplus) - loss(hminus, pminus))/(2*epsilon))
            got = check([row], ticks, [(lam, omega)], "dense-solve-finite-difference")[0]
            _, ideal = reference(row, ticks, (lam, omega))
            for value, truth, estimate, bound in zip(got, ideal, estimates, local_bounds(row, ticks), strict=True):
                fd_ideal_max = max(fd_ideal_max, abs(float(truth) - estimate))
                fd_native_max = max(fd_native_max, abs(value/Q - estimate))
                require(abs(float(truth) - estimate) <= 2e-7, "dense finite-difference reference tolerance")
                require(abs(value/Q - estimate) <= float(bound) + 2e-7, "native finite-difference tolerance")

        trajectories = []
        for mode in ("constant-clock", "irregular-clock"):
            ticks = [128]*32 if mode == "constant-clock" else [0, 1, 16, 64, 128, 256, 512, 32]*4
            parameters = [(256, 128, 1024, -2048)]*len(ticks)
            states = [[3*S, -2*S]]
            for i, (clock, p) in enumerate(zip(ticks, parameters, strict=True)):
                states.append(forward.step([states[-1]], clock, [p], label=f"{mode}/{i}")[0])
            alpha, shadow, error_bound = [Q//2, -3*Q//4], [F(1, 2), F(-3, 4)], 0.0
            steps, native_sum, ideal_sum, sum_bound = [], [0]*4, [F(0)]*4, [0.0]*4
            for i in range(len(ticks)-1, -1, -1):
                delta = F(ticks[i], 256)
                a, b = 1 + delta*F(parameters[i][0], 256), delta*F(parameters[i][1], 256)
                denominator = a*a + b*b
                shadow = [(a*shadow[0] + b*shadow[1])/denominator,
                          (a*shadow[1] - b*shadow[0])/denominator]
                contraction = 1/math.sqrt(float(denominator))
                error_bound = contraction*error_bound + (math.sqrt(2)/(2*Q) if ticks[i] else 0)
                row = states[i+1] + alpha
                got = check([row], ticks[i], [parameters[i][:2]], f"{mode}/reverse/{i}")[0]
                alpha = got[:2]
                require(sum(v*v for v in alpha) <= (8*Q)**2, "composable adjoint bound")
                error = math.sqrt(sum(float(F(v, Q)-truth)**2 for v, truth in zip(alpha, shadow, strict=True)))
                require(error <= error_bound + 1e-12, "recursive adjoint error bound")
                zx, zy = (F(v, S) for v in states[i+1])
                ideal = [-delta*(shadow[0]*zx + shadow[1]*zy), delta*(shadow[1]*zx - shadow[0]*zy),
                         delta*shadow[0], delta*shadow[1]]
                state_norm = math.hypot(float(zx), float(zy))
                bounds = [float(delta)*state_norm*error_bound + 1/(2*Q)]*2 + [float(delta)*error_bound + 1/(2*Q)]*2
                for k, (value, truth, bound) in enumerate(zip(got[2:], ideal, bounds, strict=True)):
                    require(abs(float(F(value, Q)-truth)) <= bound + 1e-12, "trajectory gradient error bound")
                    native_sum[k] += value
                    ideal_sum[k] += truth
                    sum_bound[k] += bound
                steps.append(dict(index=i, native=got, adjoint_error=error, adjoint_bound=error_bound))
            sum_error = [abs(float(F(v, Q)-truth)) for v, truth in zip(native_sum, ideal_sum, strict=True)]
            require(all(e <= b+1e-12 for e, b in zip(sum_error, sum_bound, strict=True)), "shared contribution sum bound")
            trajectories.append(dict(mode=mode, ticks=ticks, parameters=parameters, saved_q24_states=states,
                reverse_steps=steps, host_contribution_sum_q16=native_sum,
                contribution_sum_error=sum_error, contribution_sum_bound=sum_bound))
        write(output / "TRAJECTORIES.json", trajectories)

        source, result = struct.pack("<iiii", S, -S, Q, -Q), b"\x6d"*24
        workspace = struct.pack("<QQHh", 128, 1, 256, 128)

        def reject(s, o, w, label):
            backward.raw_call(s, o, w, expect_rejection=True, label="reject/" + label)

        for size in range(16):
            reject(source, result, workspace[:size], "short-header")
        for i, buffer in enumerate((source, result, workspace)):
            for changed in (buffer[:-1], buffer+b"\x00"):
                arguments = [source, result, workspace]
                arguments[i] = changed
                reject(*arguments, "exact-buffer-length")
        for t, n in ((513, 1), (2**64-1, 1), (128, 0), (128, 513), (128, 2**64-1)):
            reject(source, result, struct.pack("<QQHh", t, n, 256, 128), "header-range")
        bad = [((S, -S, Q, -Q), p) for p in ((63, 0), (513, 0), (256, -769), (256, 769))]
        bad += [(row, (256, 128)) for row in ((8*S+1, 0, 0, 0), (8*S, 8*S, 0, 0),
                 (-2**31, 0, 0, 0), (2**31-1, 0, 0, 0), (0, 0, 8*Q+1, 0), (0, 0, 8*Q, 8*Q),
                 (0, 0, -2**31, 0), (0, 0, 2**31-1, 0))]
        for row, p in bad:
            reject(source*2 + struct.pack("<iiii", *row), result*3,
                   struct.pack("<QQ", 128, 3) + struct.pack("<Hh", 256, 128)*2 + struct.pack("<Hh", *p),
                   "invalid-last-row-no-partial-write")
        before = backward.calls
        try:
            backward.vjp([[0]*4], 1, [], label="host-shape")
        except ValueError:
            pass
        else:
            raise AssertionError("host shape mismatch accepted")
        require(backward.calls == before and count >= 1400, "coverage and host preflight")
        return dict(checked_rows=count, local_max_absolute_error=max_error, local_max_bound_fraction=max_ratio,
                    finite_difference_cases=48, finite_difference_ideal_max_error=fd_ideal_max,
                    finite_difference_native_max_error=fd_native_max, native_forward_trajectories=2,
                    backward_calls=backward.calls, backward_rows=backward.rows, rejections=backward.rejections,
                    forward_calls=forward.calls, backward_native_ns=backward.native_ns, forward_native_ns=forward.native_ns)
    finally:
        case_log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--forward-build", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    require(output != source and source not in output.parents, "validation outside source")
    output.mkdir(parents=True, exist_ok=False)
    report, backward, forward = dict(schema="hepta.hia-temporal-vjp-check.v1", status="FAIL"), None, None
    try:
        frozen = {name: sha(source/name) for name in SOURCES}
        write(output / "SOURCE_MANIFEST.json", frozen)
        backward = NativeBackward(args.build, output / "BACKWARD_TRACE.jsonl")
        forward = NativeForward(args.forward_build, output / "FORWARD_TRACE.jsonl")
        report.update(verify(backward, forward, output))
        require(frozen == {name: sha(source/name) for name in SOURCES}, "source changed during validation")
        report.update(status="PASS", backward_library_sha256=backward.library_sha256,
                      forward_library_sha256=forward.library_sha256, numpy_version=np.__version__,
                      build_result_sha256=sha(args.build / "BUILD_RESULT.json"),
                      forward_build_result_sha256=sha(args.forward_build / "BUILD_RESULT.json"))
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        for kernel in (backward, forward):
            if kernel is not None:
                kernel.close()
        report["evidence_files"] = {p.name: sha(p) for p in output.iterdir() if p.is_file()}
        write(output / "RESULT.json", report)
        print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
