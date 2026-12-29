"""Synthetic exactness, fault and Q24 acceptance tests. No task examples or labels."""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .field import Cell, Refusal
from .symbols import encode
from ..evidence_consumer_20261228 import runtime_contract as contract


SOURCE = "32403bd49042a41ec8b14a1ca5fa81c00ec71dd45fa19daece1d41ffd19abd53"
SEED = 28122026
STEPS = 12_288
ROOT = Path(__file__).resolve().parents[3] / "research/hcsn_bind_cell_20261228"


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def reject(exception, method, *args):
    try:
        method(*args)
    except exception:
        return
    raise RuntimeError(f"{method} did not reject")


def address(width, i):
    return (i,) if width == 16 else divmod(i, 16)


def oracle_keys():
    h = np.array([[.25 * (-1)**((i & j).bit_count()) for j in range(16)] for i in range(16)], np.float32)
    return {16: h, 256: np.kron(h, h)}


def stress():
    rng = np.random.default_rng(SEED)
    keys = oracle_keys()
    for d, h in keys.items():
        require(np.array_equal(h @ h.T, np.eye(d)), "Gram matrix")
    truth = {d: np.zeros((4, d), np.float32) for d in keys}
    cell = Cell("dual")
    ops = {d: Counter() for d in keys}
    touched = {d: set() for d in keys}

    def verify(d, i, previous, sibling, after):
        width = 272 - d
        current = cell.weights(d)
        require(cell.weights(width).tobytes() == sibling, "sibling inheritance")
        residual = after - truth[d][:, i]
        truth[d][:, i] = after
        require(np.sum(np.square(current - previous, dtype=np.float64)) == residual @ residual,
                "energy")
        for size, h in keys.items():
            require(np.array_equal(cell.weights(size) @ h.T, truth[size]), "retention")

    for step in range(STEPS):
        for d in keys:
            i = int(rng.integers(d))
            touched[d].add(i)
            old = truth[d][:, i]
            v = encode(None if old.any() and step % 7 == 0 else int(rng.integers(16)))
            if np.array_equal(v, old):
                v = -old
            ops[d]["erase" if not v.any() else ("overwrite" if old.any() else "insert")] += 1
            f, sibling = cell.weights(d), cell.weights(272-d).tobytes()
            cell.write(cell.version, address(d, i), v)
            verify(d, i, f, sibling, v)
    require(all(len(touched[d]) == d for d in keys), "full address coverage")
    n = len(cell.history)
    require(n == 64, "retained suffix")
    before = cell.version.payload
    for ticket in reversed(cell.history):
        d = 16**len(ticket.address)
        i = ticket.address[0] if d == 16 else ticket.address[0]*16 + ticket.address[1]
        f, sibling = cell.weights(d), cell.weights(272-d).tobytes()
        cell.undo(cell.version, ticket)
        verify(d, i, f, sibling, np.array(ticket.before, np.float32))
        require(cell.version.payload == ticket.parent.payload, "undo")
    reject(Refusal, cell.undo, cell.version, ticket)
    require(cell.version.generation == 1 + 2*STEPS + n, "generation")
    return dict(seed=SEED, forward_per_width=STEPS, operations=ops, inverse=n,
                before_undo=before, after_undo=cell.version.payload,
                generation=cell.version.generation, verified_addresses=(2*STEPS+n)*272,
                protected_address_checks=(2*STEPS+n)*271, lane_errors=0, energy_errors=0,
                sibling_byte_errors=0, preimage_errors=0), cell


def noise_and_energy():
    cell = Cell("worst")
    stats = {}
    for d, h in oracle_keys().items():
        for i in range(d):
            cell.write(cell.version, address(d, i), encode(15))
        f = cell.weights(d)
        k = h[0]
        require(np.array_equal(f @ h.T, np.ones((4, d))), "uniform codebook")
        t = 1 / np.sqrt(d)
        worst = []
        for scale in (.5, 1., 1.5):
            x = k.copy()
            x[0] -= np.float32(scale * t)
            y = f @ x
            require(np.all(y == 1-scale), "noise margin")
            worst.append(float(y[0]))
        # Invalid non-unit input. A naive write leaks and overshoots.
        bad = k + np.float32(.25) * h[1]
        reject(Refusal, cell.write, cell.version, bad, encode(15))
        faulty = np.outer(encode(15), bad)
        overshoot = float((faulty @ bad)[0] - 1)
        leakage = float((faulty @ h[1])[0])
        require(overshoot == .0625 and leakage == .25, "non-unit counterexample")
        # Solve four independent minimum-norm constraints in float64.
        r = np.array([-2, 1, 0, -1], np.float64)
        delta = np.outer(r, k)
        numeric = np.linalg.lstsq(k[None, :].astype(np.float64), r[None, :], rcond=None)[0].T
        require(np.max(np.abs(numeric - delta)) < 1e-13, "minimum norm")
        z = np.outer(np.ones(4), h[1])
        require(np.array_equal((delta + z) @ k, r), "feasible alternative")
        require(np.sum((delta+z)**2) == np.sum(delta**2) + np.sum(z**2), "Pythagoras")
        stats[d] = dict(worst_weight=float(abs(f).max()), tie_l2=float(t),
                        aligned_y_at_half_full_and_1p5_tie=worst,
                        noisy_unchecked_write_overshoot=overshoot,
                        noisy_unchecked_write_leakage=leakage,
                        min_energy=float(np.sum(delta**2)), alternative_energy=float(np.sum((delta+z)**2)),
                        least_squares_error_below=1e-13)
    return stats, cell


def digest(data):
    return sha256(data).hexdigest()


def affine(row, x, bias):
    q = contract.Q24
    total = sum(w*v for w, v in zip(row, x, strict=True)) + bias*q
    require(-(1 << 127) <= total < 1 << 127, "i128 overflow")
    return (1 if total >= 0 else -1) * (abs(total) // q)


def q24(cell, worst):
    """Feed the original bridge. Python integer affine math is an independent oracle."""
    c = contract
    require(digest(Path(c.__file__).read_bytes()) == SOURCE, "consumer hash")
    if worst:
        reject(c.ContractError, c.quantize_q24, cell.weights(256).ravel().tolist())
    packed = np.concatenate([cell.weights(16), cell.weights(256)], axis=1) / np.float32(2.)
    w = np.pad(packed, ((0, 2), (0, 0)))
    rows = tuple(c.quantize_q24(row.tolist()) for row in w)
    bias = c.quantize_q24([0]*5 + [1])
    identity = digest(np.array(rows, dtype="<i8").tobytes() + np.array(bias, dtype="<i8").tobytes())
    keys = oracle_keys()
    enc = digest(b"".join(h.astype("<f4").tobytes() for h in keys.values()))
    port = c.FeatureBinding(
        encoder_digest=digest(b"synthetic sylvester ordered v1"), weights_digest=enc,
        generation=cell.version.generation, observation_schema_digest=digest(b"arity,i,j"),
        feature_schema_digest=digest(b"unary-then-ordered-pair"), normalization_digest=digest(b"2*k"),
        input_units_digest=digest(b"address"), objective_digest=digest(b"synthetic recall"),
        input_width=3, output_schema_digest=digest(b"272 Q24 zero padded"), output_width=272)
    scope = c.EventScope("simulator", cell.version.owner, digest(b"synthetic principal"), "probe")
    names = tuple(f"lane{i}" for i in range(4))
    head = c.HeadBinding("memory", c.CellRole.MemoryRead, port, identity, digest(b"signed bits"),
                         names, 0)
    options = [c.Candidate(name, "action", True) for name in names] + [c.Candidate("hold", "abstain", True)]
    clock = c.EventClock()
    seq = 0
    for d, h in keys.items():
        for i in range(d):
            seq += 1
            x = np.zeros(272, np.float32)
            start = 0 if d == 16 else 16
            x[start:start+d] = 2*h[i]
            event = c.EventEnvelope(scope, port, seq, seq, seq+1, digest(b"synthetic"),
                                    digest(x.astype("<f4").tobytes()), digest(b"probe"))
            clock.commit(event)
            shared = c.export_shared_readout(event, x.tolist(), ("memory", "mirror"))
            q = shared.for_cell("memory")
            require(q is shared.for_cell("mirror"), "shared invocation")
            y = tuple(affine(row, q, b) for row, b in zip(rows, bias, strict=True))
            truth = cell.read(address(d, i)).tolist()
            require(y == c.quantize_q24(truth + [0, 1]), "Q24 oracle agreement")
            decoded = [v / c.Q24 for v in y]
            rep = c.export_representation(decoded[:4], [0]*4)
            require(rep.drive_q24 == y[:4], "drive")
            result = c.export_cell_head(head, port, decoded[:4], *decoded[4:], options)
            require(result.status == "abstain" and result.reason == "no_calibration_artifact"
                    and result.action_logits_q24 == y[:4], "uncalibrated gate")
    reject(c.ContractError, shared.for_cell, "wrong")
    stale = replace(port, generation=port.generation+1)
    reject(c.ContractError, clock.commit, replace(event, logical_sequence=seq+1, binding=stale))
    require(clock.previous == event, "clock mutation on refusal")
    reject(c.ContractError, c.export_cell_head, head, replace(port, generation=port.generation+1),
           decoded[:4], *decoded[4:], options)
    return dict(contract_sha256=SOURCE, head_digest=identity, weight_shape=list(w.shape),
                peak_weight=float(abs(packed).max()), addresses=seq, lane_errors=0,
                abstentions=seq, direct_out_of_range_rejection_checked=worst,
                native_runtime=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sequence, mixed = stress()
    edges, worst = noise_and_energy()
    result = dict(sequence=sequence, edges=edges, q24_mixed=q24(mixed, False), q24_peak=q24(worst, True))
    report = ROOT / "RESULT.json"
    text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.check:
        require(report.read_text() == text, "qualification changed")
    else:
        report.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
