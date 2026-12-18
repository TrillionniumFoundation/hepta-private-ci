"""Exact, bounded synthetic checks for Cell composition; no external execution."""

from dataclasses import asdict, dataclass, replace
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from time import perf_counter


@dataclass(frozen=True)
class PortProfile:
    schema: str
    encoder: str
    generation: int
    feature_order: tuple[str, ...]
    units: tuple[str, ...]


def direct_connect(sender, receiver):
    """Compatibility is exact declared identity, not inferred semantic equality."""
    if sender != receiver:
        raise ValueError("PORT_PROFILE_MISMATCH")


def encode(x, permutation, signs):
    return tuple(sign * x[index] for index, sign in zip(permutation, signs))


def calibrate(anchor_pairs):
    # Only observed anchor pairs enter this function: no unobserved permutation
    # or signs. These observed source columns are orthonormal, so A=T S^T.
    width = len(anchor_pairs[0][0])
    for i, (source, _) in enumerate(anchor_pairs):
        for j, (other, _) in enumerate(anchor_pairs):
            if sum(x * y for x, y in zip(source, other)) != int(i == j):
                raise ValueError("ORTHONORMAL_ANCHOR_PROFILE_REQUIRED")
    return tuple(tuple(sum(target[i] * source[j] for source, target in anchor_pairs)
                       for j in range(width)) for i in range(width))


def apply_adapter(matrix, signal):
    return tuple(sum(a * x for a, x in zip(row, signal)) for row in matrix)


def loss(predictions, targets):
    return sum((F(a) - b) ** 2 for a, b in zip(predictions, targets)) / len(targets)


def port_probe():
    inputs = tuple(product((-1, 1), repeat=8))
    targets = tuple(x[6] + 2 * x[7] for x in inputs)
    profiles = (
        ((1, 2, 3, 4, 5, 6, 7, 0), (1,) * 8),
        ((7, 5, 3, 1, 6, 4, 2, 0), (-1, 1, -1, 1, -1, 1, -1, 1)),
        ((0, 7, 1, 6, 2, 5, 3, 4), (1, -1, 1, 1, -1, 1, -1, 1)),
    )
    records = []
    for sender_id, (permutation, signs) in enumerate(profiles):
        signals = [encode(x, permutation, signs) for x in inputs]
        naive = [z[6] + 2 * z[7] for z in signals]
        records.append(dict(sender=sender_id, arm="copy", mse=loss(naive, targets),
                            predictions=naive, payload_bytes=32))
        for rank in (2, 4, 6, 7, 8):
            anchors = [tuple(int(j == i) for j in range(8)) for i in range(rank)]
            anchor_pairs = [(encode(x, permutation, signs), x) for x in anchors]
            adapter = calibrate(anchor_pairs)
            assert all(apply_adapter(adapter, source) == target
                       for source, target in anchor_pairs)
            decoded = [apply_adapter(adapter, z) for z in signals]
            predictions = [z[6] + 2 * z[7] for z in decoded]
            mse = loss(predictions, targets)
            assert mse == {2: 5, 4: 5, 6: 5, 7: 4, 8: 0}[rank]
            records.append(dict(sender=sender_id, arm=f"anchor_rank_{rank}",
                                training_anchor_mse=F(0), mse=mse,
                                predictions=predictions, payload_bytes=32))
        # This programmer-declared task port sends two observations, not labels.
        semantic_predictions = [x[6] + 2 * x[7] for x in inputs]
        records.append(dict(sender=sender_id, arm="declared_task_port",
                            mse=loss(semantic_predictions, targets),
                            predictions=semantic_predictions, payload_bytes=8))

    # Worlds T0=I and T1=diag(1,...,1,-1) agree on the first seven anchors.
    anchors = [tuple(int(j == i) for j in range(8)) for i in range(7)]
    flip = lambda x: x[:-1] + (-x[-1],)
    assert all(x == flip(x) for x in anchors)
    world1_targets = tuple(x[6] - 2 * x[7] for x in inputs)
    assert all(a != b for a, b in zip(targets, world1_targets))
    # Exact best predictor under equal prior over the indistinguishable worlds.
    midpoint = tuple((a + b) // 2 for a, b in zip(targets, world1_targets))
    minimax_mse = (loss(midpoint, targets) + loss(midpoint, world1_targets)) / 2
    assert minimax_mse == 4

    profile = PortProfile("signed-coordinate-v1", "encoder-A", 1,
                          tuple(f"x{i}" for i in range(8)), ("dimensionless",) * 8)
    direct_connect(profile, profile)
    bad = (
        replace(profile, encoder="encoder-B"),
        replace(profile, generation=2),
        replace(profile, feature_order=tuple(reversed(profile.feature_order))),
        replace(profile, units=("seconds",) + profile.units[1:]),
    )
    rejections = []
    for candidate in bad:
        try:
            direct_connect(profile, candidate)
        except ValueError as exc:
            rejections.append(dict(candidate=asdict(candidate), reason=str(exc)))
        else:
            raise AssertionError("incompatible port admitted")
    return dict(dimension=8, unique_inputs=256, records=records,
                indistinguishable_anchor_count=7, worlds_disagree_count=256,
                worst_world_mse_lower_bound=minimax_mse, profile_rejections=rejections,
                scope="programmed synthetic semantics; payload bytes only")


def gain_witness(matrix, weights):
    if any(v <= 0 for v in weights) or any(g < 0 for row in matrix for g in row):
        raise ValueError("POSITIVE_WEIGHTS_NONNEGATIVE_ENVELOPE_REQUIRED")
    q = max(sum(g * v for g, v in zip(row, weights)) / w
            for row, w in zip(matrix, weights))
    return dict(q=q, weights=weights, accepted=q < 1)


def trajectory(matrix, initial, delay, alternating, disturbance=F(0)):
    history = [tuple(F(x) for x in initial)]
    for tick in range(80):
        current = history[-1]
        received = history[max(0, len(history) - 1 - delay)]
        after = list(current)
        for node, row in enumerate(matrix):
            if alternating and node != tick % 2:
                continue
            after[node] = row[node] * current[node]
            after[node] += sum(row[j] * received[j] for j in range(2) if j != node)
            after[node] += disturbance * (1 if (tick + node) % 3 else -1)
        history.append(tuple(after))
    return history


def recurrent_probe():
    diagonal = F(1, 4)
    examples = (
        ("baseline", ((diagonal, F(1, 4)), (F(1, 4), diagonal)), (F(1), F(1))),
        ("local_exact_fit", ((diagonal, F(1)), (F(1), diagonal)), (F(1), F(1))),
        ("graph_constrained", ((diagonal, F(1, 2)), (F(1, 2), diagonal)), (F(1), F(1))),
        ("stable_nonnormal", ((diagonal, F(2)), (F(1, 8), diagonal)), (F(4), F(1))),
    )
    records = []
    eta = F(1, 1024)
    for name, matrix, weights in examples:
        witness = gain_witness(matrix, weights)
        local_inputs = tuple(range(-2, 3))
        predictions = tuple(matrix[0][1] * x for x in local_inputs)
        entry = dict(name=name, matrix=matrix, witness=witness,
                     local_teacher_mse=loss(predictions, local_inputs), schedules=[])
        for delay, alternating in product((0, 1, 2), (False, True)):
            nominal = trajectory(matrix, (1, 1), delay, alternating)
            perturbed = trajectory(matrix, (1, 1), delay, alternating, eta)
            error = max(abs(a - b) / w for x, y in zip(nominal, perturbed)
                        for a, b, w in zip(x, y, weights))
            record = dict(delay=delay, alternating=alternating, final=nominal[-1],
                          max_weighted_disturbance_error=error,
                          nominal_trace=nominal, perturbed_trace=perturbed)
            if witness["accepted"]:
                bound = max(eta / w for w in weights) / (1 - witness["q"])
                assert error <= bound
                record["disturbance_bound"] = bound
                record["within_bound"] = True
            entry["schedules"].append(record)
        records.append(entry)
    baseline, edited, guarded, nonnormal = records
    assert baseline["local_teacher_mse"] == F(9, 8)
    assert edited["local_teacher_mse"] == 0
    assert guarded["local_teacher_mse"] == F(1, 2)
    assert edited["schedules"][0]["final"] == (F(5, 4) ** 80,) * 2
    assert edited["witness"]["accepted"] is False
    assert guarded["witness"]["accepted"] is True
    assert max(sum(row) for row in nonnormal["matrix"]) > 1
    assert nonnormal["witness"]["q"] == F(3, 4)
    return dict(ticks=80, records=records, admitted_error_checks=18,
                rejected_linear_eigenvalue=F(5, 4),
                scope="exact specified linear law; bounded nonnegative gain model")


def encode_json(value):
    if isinstance(value, F):
        return {"n": str(value.numerator), "d": str(value.denominator), "approx": float(value)}
    raise TypeError(type(value).__name__)


def main():
    started = perf_counter()
    report = dict(schema="hepta-cell-composition-probe-v1", port=port_probe(),
                  circuit=recurrent_probe(), bp_calls=0, provider_calls=0,
                  production_changes=False, goal_complete=False)
    report["source_sha256"] = sha256(Path(__file__).read_bytes()).hexdigest()
    report["protocol_sha256"] = sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest()
    report["execution_seconds"] = perf_counter() - started
    target = Path(__file__).with_name("RESULT.json")
    target.write_text(json.dumps(report, default=encode_json, indent=2) + "\n")
    print(json.dumps(dict(result=str(target), bytes=target.stat().st_size,
                          seconds=report["execution_seconds"], port_arms=len(report["port"]["records"]),
                          admitted_error_checks=report["circuit"]["admitted_error_checks"],
                          source_sha256=report["source_sha256"])))


if __name__ == "__main__":
    main()
