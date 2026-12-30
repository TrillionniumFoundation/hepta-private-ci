"""Independent integer rebuilds and unchanged-reference state comparisons."""
import hashlib
import struct

import numpy as np

from fast_guard import IntegerRidgeState as DenseState, reference
from sources import require
from sparse_state import SparseIntegerRidgeState

STATES = (DenseState, SparseIntegerRidgeState)


def fingerprint(state):
    gram, rhs = state.moments()
    rows = tuple((i, row.dtype.str, row.shape, row.tobytes(), label)
                 for i, (row, label) in sorted(state._rows.items()))
    return state.version, state.live_count, gram.tobytes(), rhs.tobytes(), rows


def oracle(live, width, outputs, ridge):
    gram = [[ridge if i == j else 0 for j in range(width)] for i in range(width)]
    rhs = [[0] * outputs for _ in range(width)]
    for row, label in live.values():
        for i in range(width):
            for j in range(width):
                gram[i][j] += int(row[i]) * int(row[j])
            rhs[i][label] += int(row[i])
    return np.asarray(gram, dtype=np.int64), np.asarray(rhs, dtype=np.int64)


def compare(states, expected, live):
    for state in states:
        require(state.live_count == len(live) and state._rows.keys() == live.keys(), "membership")
        for actual, wanted in zip(state.moments(), expected):
            require(np.array_equal(actual, wanted), "exact moments")
    require(states[0].version == states[1].version, "version")


def small_checks():
    rng = np.random.default_rng(18021)
    accepted, witness_checks = 0, 0
    for trial in range(64):
        width, outputs = int(rng.integers(1, 9)), int(rng.integers(2, 9))
        ridge = int(rng.integers(1, 100))
        states, live, next_id = [cls(width, outputs, ridge) for cls in STATES], {}, -(1 << 80)
        for phase in range(32):
            if not live or (len(live) < 24 and rng.integers(2)):
                count = int(rng.integers(1, 5))
                ids = list(range(next_id, next_id + count))
                next_id += count
                rows = rng.integers(0, 2, (count, width), dtype=np.int64)
                labels = rng.integers(0, outputs, count, dtype=np.int64)
                for state in states:
                    state.add(ids, rows, labels)
                live.update((i, (row.tolist(), int(label))) for i, row, label in zip(ids, rows, labels))
                rows[:] = 1 - rows
                labels[:] = 0
            else:
                keys = list(live)
                chosen = rng.choice(len(keys), min(len(keys), int(rng.integers(1, 5))), replace=False)
                ids = [keys[int(i)] for i in chosen]
                for state in states:
                    state.remove(ids)
                for i in ids:
                    del live[i]
            compare(states, oracle(live, width, outputs, ridge), live)
            accepted += 1
            copies = [state.moments() for state in states]
            for pair in copies:
                for array in pair:
                    array[:] = -123
            compare(states, oracle(live, width, outputs, ridge), live)
            if phase % 8 == 0:
                weights = rng.integers(-8, 9, (width, outputs)).astype(np.float64) / 32
                queries = rng.integers(0, 2, (5, width), dtype=np.int64)
                witnesses = [state.witness(weights, "q24_exact") for state in states]
                require(witnesses[0].decide(queries) == witnesses[1].decide(queries), "witness actions")
                for prop in ("numerators", "residual"):
                    require(np.array_equal(getattr(witnesses[0], prop), getattr(witnesses[1], prop)), "witness values")
                frozen = [(w, w.numerators, w.residual, w.decide(queries)) for w in witnesses]
                witness_checks += len(queries)
            for witness, q, residual, decisions in frozen:
                require(np.array_equal(witness.numerators, q) and np.array_equal(witness.residual, residual)
                        and witness.decide(queries) == decisions, "historical witness mutated")
        if live:
            for state in states:
                state.remove(list(live))
            live.clear()
            compare(states, oracle(live, width, outputs, ridge), live)
            accepted += 1
    states = [cls(128, 64, 1_000_000) for cls in STATES]
    for state in states:
        state.add(range(600), np.ones((600, 128), dtype=np.uint8), np.full(600, 63, dtype=np.uint8))
        g, t = state.moments()
        require(np.array_equal(g, 600 * np.ones((128, 128), dtype=np.int64) + 1_000_000 * np.eye(128, dtype=np.int64)), "count600 Gram")
        expected = np.zeros((128, 64), dtype=np.int64)
        expected[:, 63] = 600
        require(np.array_equal(t, expected), "count600 RHS")
        state.remove([0])
        state.remove(range(1, 600))
        state.add([0], np.zeros((1, 128), dtype=np.uint8), [0])
        state.remove([0])
        require(np.array_equal(state.moments()[0], 1_000_000 * np.eye(128, dtype=np.int64))
                and not state.moments()[1].any() and state.live_count == 0, "special final empty")
    return dict(seed=18021, small_systems=64, accepted_versions=accepted,
                witness_queries=witness_checks, count600_width128=True,
                input_and_snapshot_alias_checks=True, historical_witness_isolation=True,
                pair_block_boundary_exercised=True)


def rejection_checks():
    states = [cls(3, 3, 2) for cls in STATES]
    for state in states:
        state.add([10, 11], [[1, 0, 1], [0, 1, 0]], [1, 2])
    cases = [
        ("duplicate_ids", "add", ([12, 12], [[0, 0, 0]] * 2, [0, 0])),
        ("live_id", "add", ([10], [[0, 0, 0]], [0])),
        ("bool_id", "add", ([True], [[0, 0, 0]], [0])),
        ("float_id", "add", ([1.0], [[0, 0, 0]], [0])),
        ("empty_add", "add", ([], np.empty((0, 3), dtype=np.int64), [])),
        ("wrong_width", "add", ([12], [[1, 0]], [0])),
        ("float_rows", "add", ([12], [[1.0, 0.0, 1.0]], [0])),
        ("bool_rows", "add", ([12], [[True, False, True]], [0])),
        ("nonbinary", "add", ([12], [[1, 2, 0]], [0])),
        ("negative_binary", "add", ([12], [[-1, 0, 0]], [0])),
        ("row_count", "add", ([12, 13], [[0, 0, 0]], [0, 0])),
        ("label_shape", "add", ([12], [[0, 0, 0]], [[0]])),
        ("float_label", "add", ([12], [[0, 0, 0]], [0.0])),
        ("negative_label", "add", ([12], [[0, 0, 0]], [-1])),
        ("large_label", "add", ([12], [[0, 0, 0]], [3])),
        ("batch_cap", "add", (range(100, 65_637), np.zeros((65_537, 3), dtype=np.uint8), np.zeros(65_537, dtype=np.uint8))),
        ("missing_remove", "remove", ([10, 12],)),
        ("duplicate_remove", "remove", ([10, 10],)),
        ("bool_remove", "remove", ([True],)),
        ("empty_remove", "remove", ([],)),
        ("remove_batch_cap", "remove", (range(65_537),)),
    ]
    receipts = []
    for name, method, args in cases:
        errors = []
        for state in states:
            before = fingerprint(state)
            try:
                getattr(state, method)(*args)
            except (ValueError, TypeError) as error:
                errors.append((type(error).__name__, str(error)))
            require(before == fingerprint(state), "rejection mutated state: " + name)
        require(len(errors) == 2 and errors[0] == errors[1], "rejection mismatch: " + name)
        receipts.append(dict(name=name, error=errors[0], unchanged=True))
    class CapFixture(dict):
        def __len__(self):
            return reference.MAX_ROWS
    for state in states:
        state._rows = CapFixture(state._rows)
        before = fingerprint(state)
        try:
            state.add([12], [[1, 0, 0]], [0])
        except ValueError as error:
            require(str(error) == "duplicate sample or row bound exceeded", "live cap message")
        else:
            raise ValueError("live cap accepted")
        require(before == fingerprint(state), "live cap mutation")
    return dict(cases=receipts, live_cap_controlled_dictionary_fixture=True,
                million_row_stress_executed=False)


def panel_checks(xi, labels, baseline):
    reports = []
    for width in (1, 8, 64, 256, 65_536):
        states = [cls(62, 27, 16) for cls in STATES]
        trace, boundaries, events = hashlib.sha256(), [], 0
        for position, (sign, ids, boundary) in enumerate(baseline["stream"](width)):
            for state in states:
                state.add(ids, xi[ids], labels[ids]) if sign > 0 else state.remove(ids)
            pair = states[0].moments()
            compare(states, pair, states[0]._rows)
            trace.update(struct.pack("<qqqq", position, sign, states[0].version, states[0].live_count))
            for array in pair:
                trace.update(array.astype("<i8", copy=False).tobytes())
            if boundary:
                alive = np.fromiter(states[0]._rows, dtype=np.int64)
                x = xi[alive]
                expected = (16 * np.eye(62, dtype=np.int64) + x.T @ x,
                            x.T @ np.eye(27, dtype=np.int64)[labels[alive]])
                compare(states, expected, states[0]._rows)
                boundaries.append(dict(position=position, live=states[0].live_count,
                                       sha256=[hashlib.sha256(a.tobytes()).hexdigest() for a in pair]))
            events += 1
        require(states[0].live_count == 0 and len(boundaries) == 88, "panel termination")
        reports.append(dict(width=width, events=events, trace_sha256=trace.hexdigest(), boundaries=boundaries))
    return reports
