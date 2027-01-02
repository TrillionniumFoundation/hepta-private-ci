"""Frozen exact-rational qualification of the net-return projection reference."""

import hashlib
import importlib.util
import json
import os
from fractions import Fraction
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

START = time.monotonic()
CHECKS = 0
OUTPUT = None


def require(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(message)


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def floor(value):
    return value.numerator // value.denominator


def ceiling(value):
    return -((-value.numerator) // value.denominator)


def independent_return(action, fee, outcome):
    z = Fraction(action - 65536, 65536)
    return 1 + outcome * z - Fraction(fee, 10000) * abs(z)


def independent_bounds(parent, fee, denominator):
    beta = Fraction(denominator - 1, denominator)
    kappa = Fraction(fee, 10000)
    delta_positive = beta * independent_return(parent, fee, 1) - 1
    delta_negative = beta * independent_return(parent, fee, -1) - 1
    z_lower = delta_positive / (1 + kappa if delta_positive <= 0 else 1 - kappa)
    z_upper = -delta_negative / (1 + kappa if delta_negative <= 0 else 1 - kappa)
    lower = max(1024, ceiling(65536 * (1 + z_lower)))
    upper = min(130048, floor(65536 * (1 + z_upper)))
    return lower, upper


def expire(signum, frame):
    raise TimeoutError("reference wall budget")


def main():
    global OUTPUT
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, 30)
    root = Path(sys.argv[1])
    protocol_raw = (root / "PROTOCOL.json").read_bytes()
    require(hashlib.sha256(protocol_raw).hexdigest() == sys.argv[2], "original protocol pin")
    protocol = json.loads(protocol_raw)
    OUTPUT = Path(protocol["output"])
    OUTPUT.mkdir()
    pins = {}
    for name, expected in protocol["source_files"].items():
        raw = (root / name).read_bytes()
        pins[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        require(pins[name] == expected, "source before: " + name)
    spec = importlib.util.spec_from_file_location("frozen_net_return", root / "net_return.py")
    implementation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(implementation)
    require(implementation.MAX_PRODUCT == 5629499532902400000 and
            implementation.MAX_PRODUCT < (1 << 63) - 1, "signed64 product proof bound")
    records, intervals = [], []
    for fee in protocol["fees"]:
        for parent in protocol["parents"]:
            for denominator in protocol["denominators"]:
                lower, upper = independent_bounds(parent, fee, denominator)
                actual = implementation.retention_bounds(parent, fee, denominator)
                require(actual[:2] == (lower, upper), "independent closed-form endpoints")
                require(lower <= parent <= upper, "parent feasibility")
                beta = Fraction(denominator - 1, denominator)
                for action, outcome in ((lower, 1), (upper, -1)):
                    require(independent_return(action, fee, outcome) >=
                            beta * independent_return(parent, fee, outcome), "endpoint feasible")
                if lower > 1024:
                    require(independent_return(lower - 1, fee, 1) <
                            beta * independent_return(parent, fee, 1), "tight lower endpoint")
                if upper < 130048:
                    require(independent_return(upper + 1, fee, -1) <
                            beta * independent_return(parent, fee, -1), "tight upper endpoint")
                intervals.append({"fee": fee, "parent": parent, "denominator": denominator,
                                  "lower": lower, "upper": upper})
                for candidate in protocol["candidates"]:
                    row = implementation.project_action(parent, candidate, fee, denominator)
                    require(row["selected"] == max(lower, min(candidate, upper)), "projection")
                    for outcome, label in ((1, "positive"), (-1, "negative")):
                        expected = independent_return(row["selected"], fee, outcome)
                        require(Fraction(row[label + "_selected_numerator"], row["return_denominator"])
                                == expected, "exact return encoding")
                        require(expected >= beta * independent_return(parent, fee, outcome),
                                "pointwise net-return retention")
                    again = implementation.project_action(parent, row["selected"], fee, denominator)
                    require(again["selected"] == row["selected"], "idempotent selected action")
                    records.append(row)
    exhaustive = []
    for parent, fee, denominator in protocol["exhaustive_profiles"]:
        lower, upper = independent_bounds(parent, fee, denominator)
        parent_plus = 10000 * parent - fee * abs(parent - 65536)
        parent_minus = 10000 * (131072 - parent) - fee * abs(parent - 65536)
        admissible, excluded = 0, 0
        for action in range(1024, 130049):
            plus = 10000 * action - fee * abs(action - 65536)
            minus = 10000 * (131072 - action) - fee * abs(action - 65536)
            accepted = (denominator * plus >= (denominator - 1) * parent_plus and
                        denominator * minus >= (denominator - 1) * parent_minus)
            require(accepted == (lower <= action <= upper), "complete finite action domain")
            admissible += int(accepted)
            excluded += int(not accepted)
        exhaustive.append({"parent": parent, "fee": fee, "denominator": denominator,
                           "actions": 129025, "admissible": admissible, "excluded": excluded,
                           "lower": lower, "upper": upper})
    refused = []
    for row in protocol["invalid_inputs"]:
        try:
            implementation.project_action(*row)
        except ValueError:
            refused.append(row)
        else:
            raise AssertionError("invalid input was admitted")
    for name, expected in pins.items():
        raw = (root / name).read_bytes()
        require({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == expected,
                "source after: " + name)
    saved = {"INTERVALS.json": save(OUTPUT / "INTERVALS.json", intervals),
             "PROJECTIONS.json": save(OUTPUT / "PROJECTIONS.json", records),
             "EXHAUSTIVE.json": save(OUTPUT / "EXHAUSTIVE.json", exhaustive),
             "REFUSALS.json": save(OUTPUT / "REFUSALS.json", refused)}
    result = {"status": "passed", "checks": CHECKS, "intervals": len(intervals),
              "successful_projection_calls": len(records) * 2,
              "recorded_projections": len(records),
              "exhaustive_action_checks": len(exhaustive) * 129025,
              "invalid_inputs_refused": len(refused), "source_before_after": pins,
              "artifacts": saved, "native_calls": 0, "HIA_calls": 0, "model_calls": 0,
              "new_statistical_samples": 0, "owner_calls": 0,
              "wall_seconds": time.monotonic() - START, "CPU_seconds": time.process_time()}
    save(OUTPUT / "RESULT.json", result)
    fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUTPUT is not None:
            save(OUTPUT / "FAILURE.json", {"type": type(error).__name__, "message": str(error),
                                          "checks": CHECKS, "traceback": traceback.format_exc()})
        traceback.print_exc()
        raise SystemExit(1)
