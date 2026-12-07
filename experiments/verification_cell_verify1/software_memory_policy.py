"""Source-bound ordinary count memory and explicit selected-risk abstention.

Both arms are ordinary dictionary learners. They test representation and
selection scope, not an advantage specific to a seven-cell architecture.
"""

import inspect
import hashlib
import json
import math
from pathlib import Path

from .model_protocol import canonical, digest, file_sha
from .software_literals import normalize
from .software_readouts import calibrate


MODES = ("normalized", "binding_guarded")


def value_shape(value):
    if type(value) in (int, float):
        if not math.isfinite(value):
            raise ValueError("finite literal binding required")
        category = str(value) if value in (-1, 0, 1) else ("negative_nonunit" if value < 0 else "positive_nonunit")
        return dict(kind=type(value).__name__, category=category)
    if type(value) is str:
        return dict(kind="str", length="empty" if not value else "one" if len(value) == 1 else "many",
                    leading_space=bool(value and value[0].isspace()),
                    trailing_space=bool(value and value[-1].isspace()))
    raise ValueError("registered public binding type required")


def key_for(public, mode):
    if mode not in MODES:
        raise ValueError("registered memory mode required")
    witness = normalize(public)
    shapes = [dict(symbol=row["symbol"], **value_shape(row["value"])) for row in witness["bindings"]]
    key = witness["normalized_public_sha256"] if mode == "normalized" else digest([witness["normalized_public_sha256"], shapes])
    return dict(key=key, normalized_key=witness["normalized_public_sha256"], binding_shapes=shapes,
                binding_sha256=digest(witness["bindings"]), original_public_sha256=digest(public))


def source_identity():
    return dict(normalizer_sha256=file_sha(Path(__file__).with_name("software_literals.py")),
                policy_sha256=file_sha(__file__), target="program-goal-error-under-independent-tests.v1",
                role="ordinary public-key memory", authority=False)


class BoundMemory:
    def __init__(self, mode):
        if mode not in MODES:
            raise ValueError("registered ordinary memory mode required")
        self.mode, self.counts, self.records = mode, {}, []
        self.source_ids = set()

    def observe(self, row):
        required = {"public", "source_group", "task_id", "goal_error", "split", "outcome_sha256"}
        if (type(row) is not dict or set(row) != required or row["split"] != "train"
                or type(row["goal_error"]) is not bool or row["task_id"] != digest(row["public"])
                or row["task_id"] in self.source_ids or len(row["outcome_sha256"]) != 64):
            raise ValueError("distinct source-bound actual TRAIN program feedback required")
        key = key_for(row["public"], self.mode)["key"]
        cell = self.counts.setdefault(key, dict(errors=0, count=0, groups=[], task_ids=[]))
        cell["errors"] += int(row["goal_error"])
        cell["count"] += 1
        cell["groups"] = sorted(set(cell["groups"]+[row["source_group"]]))
        cell["task_ids"].append(row["task_id"])
        self.records.append(json.loads(canonical(row)))
        self.source_ids.add(row["task_id"])

    def forecast(self, public):
        key = key_for(public, self.mode)
        cell = self.counts.get(key["key"])
        count, errors = (cell["count"], cell["errors"]) if cell else (0, 0)
        prior = (sum(row["goal_error"] for row in self.records)+1)/(len(self.records)+2)
        return dict(**key, score=(errors+1)/(count+2) if cell else prior, known=bool(cell),
                    conflicts=bool(cell and 0 < errors < count), observed_program_labels=count,
                    observed_source_groups=len(cell["groups"]) if cell else 0, calibrated_risk=False)

    def snapshot(self):
        return dict(schema="hepta.bound-public-memory.v1", mode=self.mode, source_identity=source_identity(),
                    training_records=self.records, counts=self.counts, parameters_sha256=digest(self.counts),
                    training_sha256=digest(self.records), adoption_status="NO_ADOPTION")

    @classmethod
    def restore(cls, artifact):
        if (artifact.get("schema") != "hepta.bound-public-memory.v1"
                or artifact.get("source_identity") != source_identity()):
            raise ValueError("exact source-bound memory codec required")
        restored = cls(artifact["mode"])
        for row in artifact["training_records"]:
            restored.observe(row)
        if restored.snapshot() != artifact:
            raise ValueError("stored memory differs from replayed actual source records")
        return restored


def select(memory, pair, mapping=None):
    if len(pair) != 2 or pair[0]["task_id"] == pair[1]["task_id"]:
        raise ValueError("two distinct public candidate observations required")
    forecasts = [memory.forecast(case["public"]) for case in pair]
    winner = min(range(2), key=lambda i: (forecasts[i]["score"], pair[i]["task_id"]))
    chosen = forecasts[winner]
    eligible = chosen["known"] and not chosen["conflicts"]
    risk = calibrate(mapping, chosen["score"]) if mapping is not None and eligible else None
    return dict(mode=memory.mode, task_ids=[case["task_id"] for case in pair], forecasts=forecasts,
        selected_index=winner, eligible=eligible, selected_risk=risk,
        decision="unqualified_defer" if not eligible else "uncalibrated" if risk is None else
            "propose_candidate" if risk <= .1 else "risk_defer",
        authority=False, parameter_sha256=digest(memory.counts))


def exact_observation(case, outcome):
    if (outcome["task_id"] != case["task_id"] or outcome["evidence_sha256"] != digest(case["public"])
            or outcome["tests_sha256"] != digest(case["inputs"])
            or outcome["operation_id"] != digest({k: v for k, v in outcome.items() if k != "operation_id"})):
        raise ValueError("outcome does not belong to the declared actual program")
    return dict(public=case["public"], source_group=case["source_group"], task_id=case["task_id"],
        goal_error=outcome["goal_error"], split=case["split"], outcome_sha256=digest(outcome))
