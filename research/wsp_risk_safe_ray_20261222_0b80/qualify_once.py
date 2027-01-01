"""Fixed synthetic qualification, independent exhaustive affine-cell oracle."""
from pathlib import Path
from fractions import Fraction as F
from itertools import product
import hashlib
import importlib.util
import json
import math
import os
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
EVENT = "wsp0b80-safe-affine-ray-synthetic-once-v1"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def probes(lines):
    """All exact pairwise critical points and one point per open cell."""
    points = {F(0), F(1)}
    for i, (b, m) in enumerate(lines):
        for c, n in lines[:i]:
            if m != n:
                x = (c - b) / (m - n)
                if 0 <= x <= 1:
                    points.add(x)
    ordered = sorted(points)
    points.update((a + b) / 2 for a, b in zip(ordered, ordered[1:]))
    return sorted(points)


def selected(values):
    return min(values, key=lambda a: (-values[a], a))


def inside(parts, x):
    return any((part.lo < x or part.lo == x and part.left) and
               (x < part.hi or x == part.hi and part.right) for part in parts)


def expected(low, high, safe, x):
    worst = {a: (low if a in safe else high)[a][0] +
                x * (low if a in safe else high)[a][1] for a in low}
    return selected(worst) in safe


def qualify(core):
    counts = dict(exact_families=0, exact_cell_checks=0, box_families=0,
                  box_cell_checks=0, box_corner_checks=0, global_families=0,
                  global_cell_checks=0, binary64_checks=0, invalid_rejections=0)
    lines = [(F(b), F(m)) for b, m in product((-1, 0, 1), repeat=2)]
    axes = (0, 2, 5)
    for index, coefficients in enumerate(product(lines, repeat=3)):
        row = dict(zip(reversed(axes), reversed(coefficients)))
        samples = probes(list(row.values()))
        for bits in range(8):
            safe = {a for i, a in enumerate(axes) if bits & (1 << i)}
            parts = core.safe_regions(row, row, safe)
            counts["exact_families"] += 1
            for x in samples:
                want = selected({a: b + m * x for a, (b, m) in row.items()}) in safe
                assert inside(parts, x) == want, (index, bits, str(x), core.encode(parts))
                counts["exact_cell_checks"] += 1
    box_rows = []
    for case in range(32):
        lower, upper = {}, {}
        for a in range(4):
            b, m = F((case + 2 * a) % 5 - 2), F((3 * case + a) % 5 - 2)
            d0, d1 = F((case + a) % 3, 8), F((2 * case + a) % 3, 8)
            lower[a], upper[a] = (b, m), (b + d0, m + d1 - d0)
        for bits in (1, 3, 5, 14):
            safe = {a for a in lower if bits & (1 << a)}
            parts = core.safe_regions(lower, upper, safe)
            samples = probes(list(lower.values()) + list(upper.values()))
            box_rows.append((lower, upper, safe, parts))
            counts["box_families"] += 1
            for x in samples:
                corner_results = []
                for corner in product((0, 1), repeat=4):
                    values = {a: (lower if corner[a] == 0 else upper)[a][0] +
                              x * (lower if corner[a] == 0 else upper)[a][1] for a in lower}
                    corner_results.append(selected(values) in safe)
                    counts["box_corner_checks"] += 1
                assert inside(parts, x) == all(corner_results) == expected(lower, upper, safe, x)
                counts["box_cell_checks"] += 1
    for family in range(64):
        rows = [box_rows[(family * 11 + k * 23) % len(box_rows)] for k in range(3)]
        parts = [core.UNIT]
        for _, _, _, row_parts in rows:
            parts = core.intersect_unions(parts, row_parts)
        samples = probes([line for low, high, _, _ in rows for line in list(low.values()) + list(high.values())])
        for x in samples:
            assert inside(parts, x) == all(expected(low, high, safe, x) for low, high, safe, _ in rows)
            counts["global_cell_checks"] += 1
        counts["global_families"] += 1
    tiny = F(1, 2 ** 1074)
    binary_cases = [
        ([core.UNIT], 1.0),
        ([core.Interval(F(0), F(1, 2), True, False)], math.nextafter(.5, -math.inf)),
        ([core.Interval(F(0), tiny, False, False)], None),
        ([core.Interval(F(0), tiny, False, True)], float(tiny)),
        ([core.Interval(tiny, tiny)], float(tiny)),
        ([core.Interval(F(0), F(0)), core.Interval(tiny / 3, tiny / 2)], 0.0),
        ([core.Interval(F(0), F(1, 3))], float(F(1, 3))),
        ([core.Interval(F(1, 3), F(1, 3))], None),
        ([core.Interval(F(0), F(1, 2), True, False), core.Interval(F(1, 2), F(1), False, True)], 1.0),
    ]
    for parts, wanted in binary_cases:
        got = core.largest_binary64(parts)
        assert got == wanted and (got is None or inside(parts, F(got)))
        if got is not None and got < 1:
            assert not inside(parts, F(math.nextafter(got, math.inf)))
        counts["binary64_checks"] += 1
    gap = [core.Interval(F(0), F(1, 2), True, False), core.Interval(F(1, 2), F(1), False, True)]
    assert len(core.normalize(gap)) == 2 and not inside(core.normalize(gap), F(1, 2))
    for left_closed, right_closed in product((False, True), repeat=2):
        parts = [core.Interval(F(0), F(1, 2), True, left_closed),
                 core.Interval(F(1, 2), F(1), right_closed, True)]
        assert inside(core.normalize(parts), F(1, 2)) == (left_closed or right_closed)
        assert len(core.normalize(parts)) == (1 if left_closed or right_closed else 2)
    invalid = [
        lambda: core.rational(0.5), lambda: core.rational(True),
        lambda: core.rational(F(1, 2 ** 8193)),
        lambda: core.Interval(F(-1), F(1)), lambda: core.Interval(F(1), F(0)),
        lambda: core.Interval(F(0), F(0), False, True),
        lambda: core.safe_regions({}, {}, set()),
        lambda: core.safe_regions({0: (0, 0)}, {1: (0, 0)}, {0}),
        lambda: core.safe_regions({0: (1, 0)}, {0: (0, 0)}, {0}),
        lambda: core.safe_regions({0: (0, 2)}, {0: (1, 0)}, {0}),
        lambda: core.safe_regions({0: (0, 0)}, {0: (0, 0)}, {1}),
        lambda: core.safe_regions({1: (0, 0)}, {1: (0, 0)}, {True}),
        lambda: core.safe_regions({0: (0, 0, 0)}, {0: (0, 0)}, {0}),
        lambda: core.safe_regions({-1: (0, 0)}, {-1: (0, 0)}, {-1}),
        lambda: core.normalize([core.UNIT] * 3, cap=2),
    ]
    for call in invalid:
        try:
            call()
        except ValueError:
            counts["invalid_rejections"] += 1
        else:
            raise AssertionError("invalid input accepted")
    return counts


def main():
    wall_start = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.alarm(35)
    protocol_raw = (ROOT / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_raw)
    assert protocol["event"] == EVENT and protocol["frozen"] is True
    for name, identity in protocol["source_files"].items():
        assert pin((ROOT / name).read_bytes()) == identity, name
    output = ROOT / "synthetic_once"
    output.mkdir(mode=0o700)
    (output / "EVENT_LOCK").write_text(EVENT + "\n")
    spec = importlib.util.spec_from_file_location("safe_affine_core", ROOT / "affine_regions.py")
    core = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = core
    spec.loader.exec_module(core)
    counts = qualify(core)
    result = dict(event=EVENT, complete=True, counts=counts, protocol=pin(protocol_raw),
                  actual_checkpoints=0, model_forwards=0, DP=0, LP=0, gradient_steps=0,
                  random_calls=0, production_changes=0, affine_score_box_only=True,
                  CPU_before_write=time.process_time(), wall_before_write=time.monotonic() - wall_start,
                  peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    with (output / "RESULT.json").open("xb") as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    directory = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(directory)
    os.close(directory)
    print(json.dumps(dict(complete=True, event=EVENT, result=pin(raw), counts=counts,
                          CPU_after_fsync=time.process_time(), wall_after_fsync=time.monotonic() - wall_start)), flush=True)


if __name__ == "__main__":
    main()
