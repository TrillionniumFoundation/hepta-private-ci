"""Local trusted fitting and readout. No per-task artifacts written to disk."""
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import moments
from prefix import ACTIONS, Q, root


HEADS = ("reference", "after_user", "after_tool")


def require(value, reason):
    if not value:
        raise ValueError(reason)


def parts(data):
    return dict(reference=data, after_user=[s for s in data if s.x[0] == 0],
                after_tool=[s for s in data if s.x[0] == 1])


def validate(domain, data, roster):
    require(len(roster) == len(set(roster)) and 0 < len(data) <= 32767, "invalid roster or count")
    require(len(data) == len({s.sample for s in data}), "duplicate training row")
    allowed = set(roster)
    for s in data:
        require(s.source in allowed and s.teacher in ("gpt", "claude") and s.success is True,
                "unregistered or unsuccessful training row")
        require(type(s.x) is tuple and len(s.x) == 64 and all(type(x) is int and x in (0, 1)
                                                            for x in s.x), "nonbinary feature")
        require(type(s.y) is int and 0 <= s.y < len(ACTIONS[domain]), "action domain")


def matrices(gram, rhs):
    """Stack X'X and Y'X as unregularized counts."""
    return np.vstack((gram, rhs))


def solve(counts):
    require(counts.dtype == np.int64 and counts.shape[1] == 65
            and 0 < counts[64, 64] <= 32767 and 0 <= counts.min() <= counts.max() <= counts[64, 64],
            "invalid remaining counts")
    return moments.quantize(moments.solve(counts[:65], counts[65:].T))


def winners(logits):
    # An abstention is never treated as an action, including the reply action at index 0.
    tied = (logits == logits.max(1, keepdims=True)).sum(axis=1) != 1
    return np.where(tied, -1, logits.argmax(axis=1))


@dataclass
class Native:
    build: Path
    domain: str
    work: Counter = field(default_factory=Counter)

    def statistics(self, data, stage, expected=None):
        a = len(ACTIONS[self.domain])
        if not data:
            require(stage == "shard", "empty fit")
            return np.zeros((65+a, 65), dtype=np.int64)
        reply = moments.native(self.build / "head_contract_merge", [moments.shard(self.domain, data)])
        self.work[stage + "_stat_calls"] += 1
        self.work[stage + "_stat_rows"] += len(data)
        moments.verify_local(reply, self.domain, data)
        if expected is not None:
            require(root(reply) == expected["moments_root"], "full statistics changed")
        values = np.array(reply["gram_q48_decimal"] + reply["rhs_q48_decimal"], dtype=np.int64)
        require(0 <= values.min() and values.max() <= len(data)*Q**2 and not (values % Q**2).any(),
                "nonintegral statistic")
        return (values // Q**2).reshape(65+a, 65)

    def score(self, w, test, stage, expected=None):
        packet = dict(encoder=moments.contract(self.domain)["encoder_digest"], rows=w,
                      features=[[x*Q for x in s.x] for s in test])
        reply = moments.native(self.build / "replay", packet)
        self.work[stage + "_replay_calls"] += 1
        self.work[stage + "_replay_rows"] += len(test)
        x, _ = moments.matrix(test, len(ACTIONS[self.domain]))
        logits = np.asarray(reply["logits"])
        require(logits.dtype == np.int64 and np.array_equal(logits, x @ np.array(w).T),
                "native action scores changed")
        if expected is not None:
            require(reply["head"] == expected["head"], "original head changed")
        return winners(logits)

    def baseline(self, gpt, full, test, audit):
        statistics, weights, predictions = {}, {}, {}
        for role, data in dict(parent=gpt, **parts(full)).items():
            expected = audit["heads"][role]
            statistics[role] = self.statistics(data, "original", expected)
            weights[role] = solve(statistics[role])
            predictions[role] = self.score(weights[role], test, "original", expected)
        return statistics, weights, route(test, predictions)

    def remove(self, full, data, test, source, roster):
        require(source in roster, "unregistered removal")
        removed = [s for s in data if s.source == source]
        kept = [s for s in data if s.source != source]
        contribution = {key: self.statistics(batch, "shard")
                        for key, batch in parts(removed).items() if key != "reference"}
        contribution["reference"] = contribution["after_user"] + contribution["after_tool"]
        if not removed:
            self.work["no_training_rows"] += 1
        self.work["removed_rows"] += len(removed)
        predictions = {}
        for role, batch in parts(kept).items():
            dropped = full[role] - contribution[role]
            w = solve(dropped)
            # Independent full rebuild from retained binary rows in NumPy and Rust.
            x, y = moments.matrix(batch, len(ACTIONS[self.domain]))
            direct = matrices(x.T @ x, y.T @ x)
            rebuilt = self.statistics(batch, "retrained")
            require(np.array_equal(dropped, direct) and np.array_equal(direct, rebuilt),
                    "statistics disagree after removal")
            recomputed = solve(rebuilt)
            require(w == recomputed == solve(direct), "retrained Q24 head differs")
            predicted = self.score(w, test, "removed")
            require(np.array_equal(predicted, self.score(recomputed, test, "retrained")),
                    "retrained prediction differs")
            predictions[role] = predicted
            self.work["matching_retrained_heads"] += 1
        self.work["matching_retrained_tasks"] += 1
        return route(test, predictions)


def route(test, predictions):
    return dict(reference=predictions["reference"],
                candidate=np.where([s.x[0] for s in test],
                                   predictions["after_tool"], predictions["after_user"]),
                **({"parent": predictions["parent"]} if "parent" in predictions else {}))
