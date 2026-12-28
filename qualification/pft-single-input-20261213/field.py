"""Conditional readout with a frozen training nuisance quotient.

This does not identify model parameters, training trajectories or FBSDE coefficients.
"""

import hashlib
import time

import numpy as np


def digest_array(value):
    value = np.ascontiguousarray(value)
    return hashlib.sha256(value.dtype.str.encode() + str(value.shape).encode()
                          + value.tobytes()).hexdigest()


class ConditionalField:
    def __init__(self, hidden, labels, gaps, negatives, nuisance_rows, rank):
        started = time.perf_counter()
        hidden = np.asarray(hidden, dtype=np.float64)
        labels = np.asarray(labels, dtype=np.int64)
        gaps = np.asarray(gaps, dtype=np.float64)
        negatives = np.asarray(negatives, dtype=np.float64)
        if not (hidden.ndim == 2 and len(hidden) == len(labels) == len(gaps)):
            raise ValueError("Inconsistent anchor arrays")
        if not all(np.isfinite(x).all() for x in [hidden, gaps, negatives, nuisance_rows]):
            raise ValueError("Non-finite training observations")
        if (gaps < 0).any():
            raise ValueError("The nonnegative extension requires nonnegative targets")
        _, singular, vh = np.linalg.svd(nuisance_rows, full_matrices=False)
        effective = int(np.sum(singular > max(nuisance_rows.shape) * np.finfo(float).eps
                               * (singular[0] if len(singular) else 0)))
        if rank > effective:
            raise ValueError("Requested nuisance rank exceeds observed rank")
        self.basis = vh[:rank].copy()
        self.labels = labels
        self.gaps = gaps
        self.rank = rank
        self.classes = np.unique(labels)
        self.anchors = self.project(hidden)
        all_hidden = np.vstack([hidden, negatives, np.zeros((1, hidden.shape[1]))])
        projected = self.project(all_hidden)
        all_labels = np.concatenate([labels, np.full(len(negatives) + 1, -1)])
        all_gaps = np.concatenate([gaps, np.zeros(len(negatives) + 1)])
        lipschitz = 0.0
        smallest = float("inf")
        for i in range(len(projected)):
            dist = np.linalg.norm(projected[:i] - projected[i], axis=1)
            delta = np.where(all_labels[:i] == all_labels[i],
                             np.abs(all_gaps[:i] - all_gaps[i]),
                             np.maximum(all_gaps[:i], all_gaps[i]))
            if ((dist <= 1e-12) & (delta > 1e-10)).any():
                raise ValueError("Conflicting correction targets in one quotient fiber")
            if len(dist):
                positive = dist > 1e-12
                if positive.any():
                    smallest = min(smallest, float(dist[positive].min()))
                    lipschitz = max(lipschitz, float(np.max(delta[positive] / dist[positive])))
        self.lipschitz = float(np.nextafter(lipschitz, np.inf))
        if not np.isfinite(self.lipschitz) or self.lipschitz <= 0:
            raise ValueError("Degenerate field scale")
        reconstructed = self.corrections(hidden)
        target = np.zeros_like(reconstructed)
        target[np.arange(len(labels)), np.searchsorted(self.classes, labels)] = gaps
        anchor_error = float(np.max(np.abs(reconstructed - target)))
        guard_error = float(np.max(np.abs(self.corrections(negatives))))
        if anchor_error > 1e-7 or guard_error > 1e-7:
            raise ValueError("Interpolation or negative-anchor numerical check failed")
        self.report = dict(rank=rank, observed_nuisance_rank=effective,
                           nuisance_singular_values=singular[:20].tolist(),
                           lipschitz=self.lipschitz, smallest_anchor_distance=smallest,
                           anchor_error=anchor_error, negative_anchor_error=guard_error,
                           basis_sha256=digest_array(self.basis),
                           anchors_sha256=digest_array(self.anchors),
                           targets_sha256=digest_array(np.column_stack([labels, gaps])),
                           parameter_bytes=sum(x.nbytes for x in
                                               [self.basis, self.anchors, labels, gaps]),
                           fit_seconds=time.perf_counter() - started)

    def project(self, hidden):
        hidden = np.asarray(hidden, dtype=np.float64)
        return hidden - (hidden @ self.basis.T) @ self.basis

    def corrections(self, hidden):
        projected = self.project(hidden)
        correction = np.zeros((len(projected), len(self.classes)))
        for row, q in enumerate(projected):
            cone = np.maximum(0, self.gaps - self.lipschitz
                              * np.linalg.norm(self.anchors - q, axis=1))
            np.maximum.at(correction[row], np.searchsorted(self.classes, self.labels), cone)
        return correction

    def apply(self, hidden, logits, first=False, center=None):
        correction = self.corrections(hidden)
        out = np.asarray(logits, dtype=np.float64).copy()
        out[:, self.classes] += correction
        out = out.astype(np.float32)
        return out, np.any(out != logits, axis=1)

    def arrays(self):
        return {"basis": self.basis, "anchors": self.anchors,
                "labels": self.labels, "gaps": self.gaps,
                "lipschitz": np.asarray(self.lipschitz)}


def trunc_div(values, divisor):
    return np.sign(values) * (np.abs(values) // divisor)


class FrozenQ24:
    """Archived action rows with checked signed-64-bit accumulation."""

    def __init__(self, fixtures):
        self.heads = {}
        for name in ["gate", "start", "start_alt", "next0", "next1"]:
            h = fixtures[name]
            values = np.asarray(h["weights"], dtype=np.int64)
            if hashlib.sha256(values.astype(">i8").tobytes()).hexdigest() != h["sha"]:
                raise ValueError("Archived head digest mismatch: " + name)
            rows = h["actions"] + 2
            w = values[:rows * h["cols"]].reshape(rows, h["cols"])
            b = values[rows * h["cols"]:]
            if len(b) != rows:
                raise ValueError("Invalid archived head layout")
            self.heads[name] = (w[:h["actions"]], b[:h["actions"]],
                                np.asarray(h["labels"]))
        self.preprocess = fixtures["preprocess"]
        self.start_center = np.asarray(self.preprocess[1]["mu"])
        self.radius = self.preprocess[0]["s"]

    def scores(self, name, hidden, center=None):
        first = name in ["start", "start_alt"]
        idx = 1 if first else (0 if name == "gate" else 2)
        mu = np.asarray(self.preprocess[idx]["mu"]) if center is None else center
        x = np.asarray(hidden, dtype=np.float64) - mu
        norm = np.full((len(x), 1), 16.0) if first else np.linalg.norm(x, axis=1)[:, None]
        if (norm <= 0).any():
            raise ValueError("Zero-norm native feature")
        scaled = x / norm * (1 << 24)
        u = (np.sign(scaled) * np.floor(np.abs(scaled) + 0.5)).astype(np.int64)
        if np.max(np.abs(u)) > 8 * (1 << 24):
            raise ValueError("Native Q24 input outside admitted feature range")
        w, bias, labels = self.heads[name]
        upper = (max(sum(abs(int(v)) for v in row) for row in w) * int(np.abs(u).max())
                 + max(abs(int(v)) for v in bias) * (1 << 24))
        if upper >= (1 << 63) - 1:
            raise OverflowError("Q24 accumulator lacks an i64 range certificate")
        raw = u @ w.T + bias * (1 << 24)
        scores = trunc_div(raw, 1 << 24)
        if np.max(np.abs(scores)) > 8 * (1 << 24):
            raise ValueError("Native Q24 output outside admitted score range")
        return scores, labels

    def apply(self, hidden, logits, first=False, center=None):
        out = np.asarray(logits, dtype=np.float64).copy()
        gate, gate_labels = self.scores("gate", hidden)
        valid = ((gate_labels[np.argmax(gate, axis=1)] == 1)
                 & (np.ptp(gate, axis=1) > 0))
        if first:
            valid &= np.linalg.norm(hidden - self.start_center, axis=1) <= self.radius
        eligible = np.flatnonzero(valid)
        changed = np.zeros(len(hidden), dtype=bool)
        if not len(eligible):
            return out.astype(np.float32), changed
        if first:
            scores, labels = self.scores("start", hidden[eligible], center)
        else:
            a, la = self.scores("next0", hidden[eligible])
            b, lb = self.scores("next1", hidden[eligible])
            scores, labels = np.column_stack([a, b]), np.concatenate([la, lb])
        winners = np.argmax(scores, axis=1)
        best = scores[np.arange(len(scores)), winners]
        unique = np.sum(scores == best[:, None], axis=1) == 1
        for local in np.flatnonzero(unique):
            i = eligible[local]
            token = int(labels[winners[local]])
            if token < 0 or token >= out.shape[1]:
                continue
            other = max(float(np.max(out[i, :token])) if token else -float("inf"),
                        float(np.max(out[i, token+1:])) if token+1 < out.shape[1] else -float("inf"))
            before = out[i, token]
            out[i, token] = max(before, float(np.float32(other + 1.0)))
            changed[i] = out[i, token] > before
        return out.astype(np.float32), changed
