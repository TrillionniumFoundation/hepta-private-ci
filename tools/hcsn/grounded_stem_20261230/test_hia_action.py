"""Deterministic HIA VM qualification. Run directly to print the JSON receipt."""
import hashlib
import itertools
import json
import random

from hia_action import BOUND, MAX_D, MAX_N, MAX_SCORE, _compiled, choose, choose_receipt


def oracle(rows, weights, minimum, margin):
    scores = [sum(a*b for a, b in zip(row, weights, strict=True)) for row in rows]
    order = sorted(range(len(rows)), key=scores.__getitem__, reverse=True)
    i = order[0]
    if scores[i] < minimum:
        return -1, scores
    if len(order) >= 2:
        gap = scores[i] - scores[order[1]]
        if gap == 0 or gap < margin:
            return -1, scores
    return i, scores


def valid_cases():
    # Every placement of ties and every ranking of three ternary-valued rows.
    for xs in itertools.product((-1, 0, 1), repeat=3):
        for minimum, margin in ((-1, 0), (0, 1), (1, 2), (2, 3)):
            yield [[x] for x in xs], [1], minimum, margin
    for sign in (-1, 1):
        for diff in (-1, 0, 1):
            yield [[BOUND]], [sign*BOUND], sign*BOUND**2 + diff, 10**80
        yield [[1], [1]], [1], -(10**80), sign*10**80
        yield [[1], [2]], [1], -(10**80), sign*10**80
        yield [[1], [2]], [1], sign*10**80, 0
    w = [BOUND]*MAX_D
    lo = [-BOUND]*MAX_D
    hi = [BOUND]*MAX_D
    # Include first, last, tied, and both possible threshold failures.
    for index in (0, MAX_N-1):
        rows = [lo]*MAX_N
        rows[index] = hi
        for minimum, margin in ((MAX_SCORE, 2*MAX_SCORE), (MAX_SCORE+1, 0),
                                (-MAX_SCORE, 2*MAX_SCORE+1)):
            yield rows, w, minimum, margin
    yield [lo]*MAX_N, w, -MAX_SCORE, -42
    rng = random.Random(20261230)
    for n, d in [(1, 32), (2, 1), (5, 7), (8, 4), (11, 13), (32, 2), (64, 1)]:
        for k in range(6):
            weights = [rng.randint(-BOUND, BOUND) for _ in range(d)]
            rows = [[rng.randint(-BOUND, BOUND) for _ in range(d)] for _ in range(n)]
            _, scores = oracle(rows, weights, 0, 0)
            top = sorted(scores, reverse=True)
            gap = top[0] - top[1] if n > 1 else 0
            yield rows, weights, top[0] + (k % 3) - 1, gap + k // 3


def invalid_cases():
    for rows, weights in [
        ([], [1]), ([[]], []), ([[0]]*(MAX_N+1), [0]),
        ([[0]*(MAX_D+1)], [0]*(MAX_D+1)), ([[1, 2], [3]], [1]),
        ([[1, 2]], [1]), ([[0]], []), ([[1.0]], [1]),
        ([[False]], [1]), ([[1]], [True]), ([[1]], [1.0]),
        ([[BOUND+1]], [1]), ([[-BOUND-1]], [1]),
        ([[1]], [BOUND+1]), ([[1]], [-BOUND-1]), ([1], [0]),
        (None, [1]), ([[1]], "1"),
    ]:
        yield rows, weights, 0, 1
    yield [[0]], [0], False, 1
    yield [[0]], [0], 1, 1.0


def qualify():
    _compiled.cache_clear()
    transcript = hashlib.sha256()
    shapes = {}
    counts = {"vm_calls": 0, "score_values": 0, "abstentions": 0,
              "selected": 0, "invalid_inputs_rejected": 0}
    for args in valid_cases():
        rows, weights, _, _ = args
        receipt = choose_receipt(*args)
        expected, scores = oracle(*args)
        if receipt["status"] != "returned" or receipt["values"] != [expected] + scores:
            raise AssertionError((args, receipt, expected, scores))
        if not receipt["claims"]["finite_core_execution"]:
            raise AssertionError("No VM execution")
        transcript.update((json.dumps([args, receipt["values"]], separators=(",", ":")) + "\n").encode())
        counts["vm_calls"] += 1
        counts["score_values"] += len(scores)
        counts["abstentions" if expected == -1 else "selected"] += 1
        key = f"{len(rows)}x{len(weights)}"
        item = {"program_sha256": receipt["program_sha256"], "vm_steps": receipt["steps"]}
        if shapes.setdefault(key, item) != item:
            raise AssertionError("Expected one program and one VM tick count per shape")
    for args in invalid_cases():
        try:
            choose(*args)
        except ValueError:
            counts["invalid_inputs_rejected"] += 1
        else:
            raise AssertionError(("Invalid case accepted", args))
    # Public wrapper and cache must respect both input and weight changes.
    for x, w, expected in [(1, 2, (1, [2, 4])), (1, -2, (0, [-2, -4])),
                           (2, 1, (-1, [2, 2])), (3, 2, (0, [6, 4]))]:
        if choose([[x], [2]], [w], -5, 0) != expected:
            raise AssertionError("Stale action or wrong return shape")
    cache = _compiled.cache_info()
    if cache.misses != len(shapes) or cache.hits != counts["vm_calls"] + 4 - len(shapes):
        raise AssertionError("Shape cache did not behave as expected")
    return {
        "schema": "hcsn.action.vm.qualification.v1",
        "hepta_commit": "809f3523b585a33f2229db941de052cce9b35be8",
        "core_schema": "hepta.hia.program.v9", "device_actions": 0,
        "native_execution": False, "reference_vm_only": True,
        "oracle_comparisons": counts, "additional_wrapper_vm_calls": 4,
        "shape_cache": cache._asdict(), "shapes": shapes,
        "valid_cases_and_results_sha256": transcript.hexdigest(),
    }


def test_action_head():
    qualify()


if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2, sort_keys=True))
