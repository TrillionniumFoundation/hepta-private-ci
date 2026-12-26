"""Finite known-panel rule-migration fixture, not new algorithm efficacy data."""

from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path

import numpy as np

from policy_owner import PolicyCellOwner, PolicyQualification, migration_proposal
from fixture import GROUP, prepare as original_prepare, joint_evaluation
from joint_owner import proposal
from hepta_cells.component_types import Qualification, digest
from hepta_cells import population_closure as original


PROFILE = digest({"scope": "known six-cue mechanical rule-migration fixture", "steps": 64,
                  "baseline_learning_rate": 0.2, "candidate_learning_rate": 0.3})
ENVELOPE = {"evaluator_digest": digest("trusted-host-mechanical-policy-evaluator-v1"),
            "qualification_profile": PROFILE, "max_migrations": 2}
NO_AUX = digest("no auxiliary state registered in this explicitly inspected fixture")


def prepare(root):
    root = Path(root)
    original_prepare(root)
    owner = PolicyCellOwner(root / "owner.sqlite", envelope=ENVELOPE)
    try:
        parent = original.load_model(root, "mem", "parent")
        rows = original.source_rows(root, "mem", parent)
        inputs = [np.asarray(row["payload"]["inputs"][0], dtype=np.float64) for row in rows]
        labels = (np.asarray(inputs)[:, 0] > 0).astype(np.int64)
        candidates, receipts = {}, {}
        for tag, rate in (("baseline", 0.2), ("candidate", 0.3)):
            candidates[tag], produced = parent.propose(inputs, labels,
                artifact_id="artifact:mem:policy-" + tag, evaluation_profile=original.PROFILE,
                steps=64, learning_rate=rate)
            receipts[tag] = produced.training_receipt
            original.save_model(root, "mem", "policy-" + tag, candidates[tag])
        x = np.asarray([[cue, 0.0] for cue in original.PROTOCOL["evaluation_cues"]])
        y = (x[:, 0] > 0).astype(np.int64)
        losses = {name: candidate._cell.objective.loss_and_gradient(candidate._cell.head.predict(x), y)[0]
                  for name, candidate in candidates.items()}
        report = {"schema": "hepta.policy-rule-mechanical-comparison.v1", "profile": PROFILE,
            "source_rows": rows, "training_receipts": receipts, "panel": x.tolist(), "losses": losses,
            "rules": {tag: value.bundle.training_lineage["update_rule"] for tag, value in candidates.items()},
            "passed": bool(np.isfinite(list(losses.values())).all() and losses["candidate"] < losses["baseline"]),
            "same_examples_and_steps": True, "scope": "SGD configuration migration on a previously inspected panel; no novel algorithm, new holdout or RSI claim"}
        (root / "COMPARISON.json").write_text(json.dumps(report, sort_keys=True, indent=2))
        return report
    finally:
        owner.close()


def target_plan(owner, candidate):
    rule = candidate.bundle.training_lineage["update_rule"]
    cells = tuple(replace(cell, update_rule=rule) if cell.cell_id == "mem" else cell for cell in owner.population_plan.cells)
    return replace(owner.population_plan, cells=cells)


def contract_for(target):
    rule = next(cell.update_rule for cell in target.cells if cell.cell_id == "mem")
    implementation = Path(__import__("hepta_cells.semantic_component", fromlist=["x"]).__file__)
    return {"mem": {"update_rule": rule, "implementation_digest": hashlib.sha256(implementation.read_bytes()).hexdigest(),
                    "configuration_digest": digest({"update_rule": rule, "implementation": "original SemanticComponent.propose"})}}


def qualify_policy(owner, root, source, target, *, state_digest=NO_AUX):
    comparison = json.loads((Path(root) / "COMPARISON.json").read_text())
    bound = migration_proposal(source, target, contract_for(target), state_digest)
    rule = next(cell.update_rule for cell in target.cells if cell.cell_id == "mem")
    forward = rule == comparison["rules"]["candidate"]
    admitted = owner.db.execute("SELECT 1 FROM policy_versions_v1 WHERE plan_digest=?", (target.digest,)).fetchone() is not None
    decision = {"kind": "known-panel forward comparison" if forward else "explicit rollback to an admitted policy",
                "passed": bool(comparison["passed"] if forward else admitted), "target_rule": rule}
    evaluation = {"proposal": bound, "comparison": comparison, "decision": decision,
                  "scope": "trusted mechanical fixture decision; no independent evaluator credentials"}
    expected = PolicyQualification(bound["source_digest"], bound["migration_digest"], digest(evaluation), ENVELOPE["evaluator_digest"])
    owner.policy_qualify = lambda request: decision["passed"] and asdict(request) == asdict(expected)
    return evaluation


def no_auxiliary_state(conn, source, accepted, operation):
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name LIKE 'hia_cell_%' LIMIT 1").fetchone():
        raise ValueError("native auxiliary state requires an explicit migration")
    return {"decision": "no registered HIA state", "operation": operation,
            "source_epoch": source["policy_epoch"], "accepted_epoch": accepted["policy_epoch"]}


def qualify_model(owner, root, candidate):
    source = owner.snapshot(GROUP)
    report, _ = joint_evaluation(root, source, {"mem": candidate, "pred": original.load_model(Path(root), "pred", "parent")})
    bound = proposal(source, {"mem": candidate})
    report["proposal"] = bound
    expected = Qualification(bound["source_digest"], bound["candidate_digest"], digest(report))
    owner.qualify = lambda request: report["accepted"] and asdict(request) == asdict(expected)
    return source, report
