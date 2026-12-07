"""Ordinary count memory that retains original credit across a public projection.

Identity and alpha arms use identical data, literal guards, count rule and
selection/calibration code. A projection never becomes an extra executed label.
"""

import json
from pathlib import Path
import re

from .model_protocol import canonical, digest, file_sha
from .software_alpha import alpha_public
from .software_memory_policy import key_for


REPRESENTATIONS = ("identity", "alpha")


def source_identity():
    names = ("source_key_memory.py", "software_alpha.py", "software_memory_policy.py", "software_literals.py")
    return dict(files={name: file_sha(Path(__file__).with_name(name)) for name in names},
        target="program-goal-error-under-independent-tests.v1", role="ordinary source-key memory", authority=False)


class SourceKeyMemory:
    def __init__(self, representation):
        if representation not in REPRESENTATIONS:
            raise ValueError("registered public representation required")
        self.mode = representation
        self.counts, self.records, self.projections, self.source_ids = {}, [], [], set()

    def project(self, public):
        projected, witness = alpha_public(public) if self.mode == "alpha" else (public, None)
        key = key_for(projected, "binding_guarded")
        return dict(**key, representation_public_sha256=digest(projected),
                    original_credit_public_sha256=digest(public), alpha_witness=witness)

    def observe(self, row):
        fields = {"public", "source_group", "task_id", "goal_error", "split", "outcome_sha256"}
        if (type(row) is not dict or set(row) != fields or row["split"] != "train"
                or type(row["goal_error"]) is not bool or row["task_id"] != digest(row["public"])
                or row["task_id"] in self.source_ids
                or not isinstance(row["outcome_sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", row["outcome_sha256"])):
            raise ValueError("distinct original actual TRAIN source credit required")
        projection = self.project(row["public"])
        cell = self.counts.setdefault(projection["key"], dict(errors=0, count=0, groups=[], task_ids=[]))
        cell["errors"] += int(row["goal_error"])
        cell["count"] += 1
        cell["groups"] = sorted(set(cell["groups"]+[row["source_group"]]))
        cell["task_ids"].append(row["task_id"])
        self.records.append(json.loads(canonical(row)))
        self.projections.append(dict(task_id=row["task_id"], projection=projection))
        self.source_ids.add(row["task_id"])

    def forecast(self, public):
        prior = (sum(row["goal_error"] for row in self.records)+1)/(len(self.records)+2)
        try:
            projection = self.project(public)
        except (ValueError, SyntaxError) as error:
            return dict(key=None, score=prior, known=False, conflicts=False,
                observed_program_labels=0, observed_source_groups=0, calibrated_risk=False,
                original_credit_public_sha256=digest(public), rejection=str(error), authority=False)
        cell = self.counts.get(projection["key"])
        count, errors = (cell["count"], cell["errors"]) if cell else (0, 0)
        return dict(key=projection["key"], normalized_key=projection["normalized_key"],
            representation_public_sha256=projection["representation_public_sha256"],
            original_credit_public_sha256=projection["original_credit_public_sha256"],
            binding_sha256=projection["binding_sha256"], binding_shapes=projection["binding_shapes"],
            projection_sha256=digest(projection), score=(errors+1)/(count+2) if cell else prior,
            known=bool(cell), conflicts=bool(cell and 0 < errors < count),
            observed_program_labels=count, observed_source_groups=len(cell["groups"]) if cell else 0,
            calibrated_risk=False, rejection=None, authority=False)

    def snapshot(self):
        return dict(schema="hepta.source-key-memory.v1", mode=self.mode, source_identity=source_identity(),
            training_records=self.records, projections=self.projections, counts=self.counts,
            parameters_sha256=digest(self.counts), training_sha256=digest(self.records),
            original_programs=len(self.records), added_execution_labels=0, adoption_status="NO_ADOPTION")

    @classmethod
    def restore(cls, checkpoint):
        if checkpoint.get("schema") != "hepta.source-key-memory.v1" or checkpoint.get("source_identity") != source_identity():
            raise ValueError("exact original credit and representation source required")
        memory = cls(checkpoint["mode"])
        for row in checkpoint["training_records"]:
            memory.observe(row)
        if memory.snapshot() != checkpoint:
            raise ValueError("checkpoint differs from original credit and projection replay")
        return memory
