"""Run native Q61 controls and complete frozen prefixes in a bounded CPU process."""
import argparse
from collections import Counter
import ctypes
import json
import math
from pathlib import Path
import random
import resource
import sys
import time
import traceback

# -I deliberately omits the script directory; use this explicit trusted sibling.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_kernel as nk

R2_SHA = "f67020e949a4ba690a884dc265672e90614b19439eeafc53e2ad049c4298eacc"


def arithmetic_cases(kernel, result):
    rng = random.Random(20270102)
    olds = [-nk.LIMIT, -nk.F - 1, -nk.F, -1, 0, 1, nk.F, nk.F + 1, nk.LIMIT]
    cases = [(old, drive, tau, dt, -drive) for old in olds for drive in (-nk.H, -1, 0, 1, nk.H)
             for tau in (1, 2, 7, nk.MAX_TAU) for dt in (1, 2, 31, nk.U64 - 1, nk.U64)]
    cases += [(rng.randint(-nk.LIMIT, nk.LIMIT), rng.randint(-nk.H, nk.H),
               rng.randint(1, nk.MAX_TAU), rng.randint(1, nk.U64), rng.randint(-nk.H, nk.H))
              for _ in range(512)]
    for old, drive, tau, dt, prediction in cases:
        kernel.call(nk.packet(old, drive, prediction, tau, dt, True))
    for drive in (-nk.H, -1, 0, 1, nk.H):
        kernel.call(nk.packet(0, drive, -drive, nk.MAX_TAU, 0, False))
    result["arithmetic_cases"] = {"boundary_cartesian": len(cases) - 512,
                                  "deterministic_random": 512, "genesis": 5, "random_seed": 20270102,
                                  "full_u64_dt_is_raw_arithmetic_scope": True}
    valid = nk.packet(-nk.LIMIT, nk.H, -nk.H, nk.MAX_TAU, nk.U64, True)
    altered = []
    for offset, value in ((0, 1), (8, 2), (16, 0), (16, nk.MAX_TAU + 1), (24, 0),
                          (40, 2), (48, nk.H + 1), (56, (-nk.H - 1) & nk.U64)):
        raw = bytearray(valid)
        nk.struct.pack_into("<Q", raw, offset, value)
        altered.append(bytes(raw))
    altered += [b"", valid[:-1], valid + bytes([0]), nk.packet(1, 0, 0, 1, 0, False),
                nk.packet(0, 0, 0, 1, 1, False), nk.packet(nk.LIMIT + 1, 0, 0, 1, 1, True),
                nk.packet(-nk.LIMIT - 1, 0, 0, 1, 1, True)]
    for raw in altered:
        kernel.call(raw, wanted=0xFFFFFFFF)
    kernel.call(altered[0], capacity=0, wanted=0xFFFFFFFF)
    for capacity in (0, 1, 111):
        kernel.call(valid, capacity=capacity, wanted=0xFFFFFFFE)
    result["invalid_native_requests"], result["short_output_requests"] = len(altered) + 1, 3


def panel_cases(kernel, retained, result):
    panel = retained["synthetic_panel"]
    baselines = [nk.replay(kernel, history, history["config"]["time_constant_micros"]) for history in panel]
    comparisons, outcomes = [], Counter()
    for entry in retained["edit_comparisons"]:
        index = entry["case"]
        history, baseline = panel[index], baselines[index]
        candidate = nk.replay(kernel, history, entry["candidate_tau"])
        actual = [b - a for a, b in zip(baseline["activation_q24"][-1], candidate["activation_q24"][-1])]
        nk.require(actual == entry["actual_response_q24"], "Native finite edit differs from retained R2")
        kernel.checks["finite_edit_matches_frozen_r2_response"] += 1
        reduction = baseline["prediction_error_q24"][-1] - candidate["prediction_error_q24"][-1]
        outcomes["improved" if reduction > 0 else "worsened" if reduction < 0 else "unchanged"] += 1
        calls = candidate["cost"]["scalar_native_calls"]
        divisor = math.gcd(abs(reduction), calls)
        comparisons.append({"case": index, "baseline_tau": baseline["tau"], "candidate": candidate,
                            "actual_response_q24": actual, "prediction_error_reduction_q24": reduction,
                            "break_even_error_units_per_replay_call": [reduction // divisor, calls // divisor],
                            "break_even_is_parametric_not_an_actual_tariff": True,
                            "retained_r2_action_subject": entry["action_subject_digest"],
                            "real_owner_adoption": False, "future_net_benefit": None})
    result["panel_baselines"], result["finite_edits"] = baselines, comparisons
    result["prediction_error_outcomes"] = dict(outcomes)
    result["panel_identity"] = {"histories": len(panel), "finite_edits": len(comparisons),
                                "source": "frozen R2 synthetic_panel; same inputs, new native execution",
                                "new_independent_task_samples": 0, "real_production_owner_input_prefixes": 0}
    for field, value in (("monotonic_micros", True), ("monotonic_micros", 1.0),
                         ("monotonic_micros", 1), ("sequence", 4)):
        history = json.loads(json.dumps(panel[0]))
        history["ticks"][1][field] = value
        before = kernel.calls
        try:
            nk.replay(kernel, history, history["config"]["time_constant_micros"])
        except ValueError:
            nk.require(kernel.calls == before, "Invalid prefix dispatched partial native work")
            kernel.checks["invalid_full_prefix_rejected_before_native_calls"] += 1
        else:
            raise ValueError("Invalid prefix accepted")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--retained-r2", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    result = {"schema": "hepta.research.temporal-q61.native-verification.v1", "status": "running"}
    checks, start = Counter(), time.monotonic_ns()
    try:
        build_bytes = (args.build / "BUILD_RESULT.json").read_bytes()
        build = json.loads(build_bytes)
        nk.require(build["status"] == "passed" and build["fresh_B1_B2_B3_match_locked_bytes"] is True,
                   "Successful original pinned B3 build required")
        image = (args.build / build["image_file"]).read_bytes()
        nk.require(nk.sha(image) == build["image_sha256"], "Native image bytes mismatch")
        retained_bytes = args.retained_r2.read_bytes()
        nk.require(nk.sha(retained_bytes) == R2_SHA, "Frozen R2 source bytes mismatch")
        retained = json.loads(retained_bytes)
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        nk.require(libc.prctl(4, 0, 0, 0, 0) == 0 and libc.prctl(3, 0, 0, 0, 0) == 0,
                   "Cannot disable native process dumpability")
        limits = ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_CPU, 10),
                  (resource.RLIMIT_AS, 256 << 20), (resource.RLIMIT_STACK, 8 << 20),
                  (resource.RLIMIT_FSIZE, 16 << 20), (resource.RLIMIT_NOFILE, 32))
        for kind, value in limits:
            resource.setrlimit(kind, (value, value))
            nk.require(resource.getrlimit(kind) == (value, value), "Resource limit readback differs")
        result.update(build_receipt_sha256=nk.sha(build_bytes), image_sha256=nk.sha(image),
                      retained_r2_sha256=R2_SHA, limits={str(k): v for k, v in limits},
                      observer="research batch observer, reused RX image; not official fresh-child observer",
                      arithmetic="direct signed integer truncation oracle; no Fraction or shadow arithmetic")
        with (args.output / "NATIVE_CALLS.bin").open("xb") as ledger:
            kernel = nk.NativeKernel(image, ledger, checks)
            arithmetic_cases(kernel, result)
            panel_cases(kernel, retained, result)
            result.update(physical_native_calls=kernel.calls, ffi_call_wall_ns=kernel.elapsed_ns,
                          ffi_call_process_cpu_ns=kernel.cpu_ns, division_rounds=kernel.division_rounds)
        nk.require(not [name for name in sys.modules if name.startswith("hepta.") or name == "fractions"],
                   "Compiler or Fraction module loaded in execution observer")
        result.update(status="passed", original_owner_charged_ndu=None, real_owner_adoptions=0,
                      future_task_utility=None, real_production_input_replay=False,
                      ledger_sha256=nk.sha((args.output / "NATIVE_CALLS.bin").read_bytes()))
    except Exception as error:
        result.update(status="failed", exception=repr(error), traceback=traceback.format_exc())
    result.update(checks=dict(checks), elapsed_ns=time.monotonic_ns() - start,
                  code_sha256={p.name: nk.sha(p.read_bytes()) for p in (Path(__file__), Path(nk.__file__))},
                  process_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (args.output / "RESULT_NATIVE.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result.get(key) for key in
                      ("status", "elapsed_ns", "physical_native_calls", "checks",
                       "prediction_error_outcomes", "exception")}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
