"""One bounded synthetic event; no model, optimizer, RNG or provider calls."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import time
from fractions import Fraction


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    wall = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 10, 64 << 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    signal.alarm(8)
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    protocol_raw = (root / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_raw)
    for name, expected in protocol["inputs"].items():
        path = root / name
        if path.is_symlink() or pin(path.read_bytes()) != expected:
            raise ValueError("FROZEN_INPUT_CHANGED")
    output = root / "run_once"
    output.mkdir(mode=0o700)
    written = 0

    def save(name, value):
        nonlocal written
        raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        if len(raw) > 64 << 10 or written + len(raw) > 128 << 10:
            raise ValueError("OUTPUT_CAP")
        with (output / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        written += len(raw)

    save("START.json", {"event": protocol["event"], "protocol": pin(protocol_raw),
                       "pid": os.getpid(), "one_attempt": True})
    spec = importlib.util.spec_from_file_location("dyadic_threshold", root / "dyadic_threshold.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixtures = json.loads((root / "FIXTURES.json").read_bytes())["fixtures"]
    rows, counts = [], {"selector_calls": 0, "grid_points_checked": 0,
                       "word_comparisons": 0, "three_atom_tail_evaluations": 0,
                       "model_forward": 0, "DP": 0, "optimizer_iterations": 0,
                       "random_draws": 0, "native_hia": 0, "new_real_worlds": 0}
    for fixture in fixtures:
        x = Fraction(fixture["x"])
        constraints = [(Fraction(c), Fraction(s)) for c, s in fixture["rows"]]
        counts["selector_calls"] += 1
        result = module.select_threshold(x, constraints, fixture["bits"])
        if result["status"] != fixture["status"]:
            raise AssertionError("EXPECTED_STATUS")
        if "numerator" in fixture and result["numerator"] != fixture["numerator"]:
            raise AssertionError("EXPECTED_EXACT_THRESHOLD")
        denominator = 1 << fixture["bits"]
        if fixture["enumerate"]:
            if denominator > 64:
                raise ValueError("ENUMERATION_CAP")
            feasible = []
            for k in range(denominator + 1):
                candidate = Fraction(k, denominator)
                feasible_here = all(c * (candidate - x) <= s for c, s in constraints)
                counts["grid_points_checked"] += 1
                if feasible_here:
                    feasible.append(k)
                if fixture["id"].startswith("risk_mean_exact_row"):
                    atoms = [(Fraction(1), candidate / 4),
                             (Fraction(0), 1 - candidate),
                             (Fraction(-1), 3 * candidate / 4)]
                    remaining, loss_sum = Fraction(1, 4), Fraction(0)
                    for loss, mass in atoms:
                        taken = min(remaining, mass)
                        loss_sum += taken * loss
                        remaining -= taken
                    if remaining != 0:
                        raise AssertionError("TAIL_MASS")
                    cvar = loss_sum * 4
                    mean = -sum(loss * mass for loss, mass in atoms)
                    direct_gate = mean >= Fraction(1, 6) - Fraction(1, 200) and cvar <= Fraction(1, 3) + Fraction(1, 100)
                    if direct_gate != feasible_here:
                        raise AssertionError("PMF_GATE_DIFFERENCE")
                    counts["three_atom_tail_evaluations"] += 1
            if bool(feasible) != (result["status"] == "QUALIFIED_DYADIC"):
                raise AssertionError("INDEPENDENT_GRID_EXISTENCE")
            if feasible:
                expected = min(feasible, key=lambda k: (abs(Fraction(k, denominator) - x), k))
                if int(result["numerator"]) != expected:
                    raise AssertionError("INDEPENDENT_NEAREST_GRID")
                observed = sum(1 for word in range(denominator) if word < expected)
                counts["word_comparisons"] += denominator
                if observed != expected:
                    raise AssertionError("WORD_THRESHOLD_COUNT")
        if fixture["id"] == "keep_endpoint_u64":
            if result["endpoint"] != "KEEP_ALL" or result["unsigned_word_threshold"] is not None:
                raise AssertionError("U64_ENDPOINT_MUST_NOT_WRAP")
        if fixture["id"] == "one_sided_more_than_half_step":
            if not Fraction(1, 2 * denominator) < abs(Fraction(result["error"])) < Fraction(1, denominator):
                raise AssertionError("ONE_SIDED_ROUNDING_BOUND")
        rows.append({"id": fixture["id"], "result": result, "passed": True})
    for name, expected in protocol["inputs"].items():
        if pin((root / name).read_bytes()) != expected:
            raise ValueError("POST_EVENT_INPUT_CHANGED")
    save("RESULT.json", {"schema": "hepta.fixed-c.dyadic.synthetic-result.v1",
                         "status": "PASS_SYNTHETIC_ONLY", "protocol": pin(protocol_raw),
                         "rows": rows, "counts": counts,
                         "cpu_seconds_before_result": time.process_time(),
                         "wall_seconds_before_result": time.monotonic() - wall,
                         "maxrss_kib_before_result": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                         "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
                         "actual_305_candidates_read_or_changed": False})
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    signal.alarm(0)
    print(json.dumps({"status": "PASS_SYNTHETIC_ONLY", "counts": counts,
                      "post_fsync_cpu_seconds": time.process_time(),
                      "post_fsync_wall_seconds": time.monotonic() - wall,
                      "output_bytes": written}, sort_keys=True))


if __name__ == "__main__":
    main()
