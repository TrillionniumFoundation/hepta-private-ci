"""Reuse original retained models for owner mechanics, without new training claims."""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import tarfile

import numpy as np

from joint_owner import JointCellOwner, proposal
from hepta_cells.component_types import Qualification, digest
from hepta_cells.population import PopulationPlan
from hepta_cells import population_closure as original


GROUP = "seven-role-group"
GRAPH = digest(["PERC", "MEM", "PRED", "fixed-sum-CTRL", "VERIFY", "ACT", "LEARN"])
ARTIFACTS = tuple(f"{name}-{tag}.{suffix}" for name in ("mem", "pred") for tag in ("parent", "candidate") for suffix in ("json", "npz")) + ("population.json",)


def prepare(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    package = Path(__file__).resolve().parents[1] / "cell-role-identifiability"
    manifest = json.loads((package / "EXECUTION_MANIFEST.json").read_text())
    expected = {Path(entry["path"]).name: entry["sha256"] for entry in manifest["artifacts"]}
    with tarfile.open(package / "closure_evidence.tar.gz") as archive:
        for name in ARTIFACTS:
            item = archive.getmember("closure/" + name)
            if not item.isfile():
                raise ValueError("model fixture member is not a regular file")
            raw = archive.extractfile(item).read()
            if hashlib.sha256(raw).hexdigest() != expected[name]:
                raise ValueError("retained fixture artifact changed")
            (root / name).write_bytes(raw)
    plan = PopulationPlan.from_record(json.loads((root / "population.json").read_text()))
    parents = original.components(root)
    owner = JointCellOwner(root / "owner.sqlite", population=plan)
    try:
        for name, component in parents.items():
            owner.create(original.partition(name), component, budget=original.BUDGET, total_work_units=original.TOTAL)
        for index, cue in enumerate(original.PROTOCOL["training_cues"]):
            owner.step(original.partition("mem"), parents["mem"], f"observe:{index}", {"inputs": [[cue, 0.0]]})
            run = f"train:{index}"
            component = original.load_model(root, "pred", "parent", run)
            if index:
                owner.create(original.partition("pred", run), component, budget=original.BUDGET, total_work_units=original.TOTAL)
            for cursor, value in enumerate(([cue, 0.0], [0.0, 1.0])):
                owner.step(original.partition("pred", run), component, f"observe:{cursor}", {"operation": "observe", "cursor": cursor, "observation": value})
        snapshot = owner.register_group(GROUP, [original.partition(name) for name in parents], GRAPH)
    finally:
        owner.close()
    (root / "initial_snapshot.json").write_text(json.dumps(snapshot, sort_keys=True, indent=2))
    return snapshot


def load_replacements(root, tag="candidate"):
    return {name: original.load_model(Path(root), name, tag) for name in ("mem", "pred")}


def joint_evaluation(root, snapshot, candidates, *, transition_state_digest=None):
    """Evaluate the composed actual readout, not two independent pass bits."""
    root = Path(root)
    cue_values = original.PROTOCOL["evaluation_cues"]
    labels = (np.asarray(cue_values) > 0).astype(int)
    losses = []
    for models in (load_replacements(root, "parent"), candidates):
        logits = []
        for cue in cue_values:
            semantic = models["mem"]._cell.head.predict(np.asarray([[cue, 0.0]]))[0]
            temporal = models["pred"].kernel
            state = temporal.initial_state("joint:evaluation")
            for cursor, value in enumerate(([cue, 0.0], [0.0, 1.0])):
                state = temporal.observe(state, value, episode_id="joint:evaluation", cursor=cursor)
            logits.append(semantic + temporal.predict(state, [0.0], episode_id="joint:evaluation"))
        values = np.asarray(logits)
        losses.append(float(np.logaddexp(0.0, values[np.arange(len(labels)), 1 - labels] - values[np.arange(len(labels)), labels]).mean()))
    bound = proposal(snapshot, candidates, transition_state_digest=transition_state_digest)
    report = {"proposal": bound, "panel_digest": digest(cue_values), "parent_joint_nll": losses[0], "candidate_joint_nll": losses[1], "accepted": bool(np.isfinite(losses).all() and losses[1] < losses[0]), "scope": "retained original models and already inspected cue panel; mechanics qualification only, no new generalization or RSI evidence"}
    approved = Qualification(bound["source_digest"], bound["candidate_digest"], digest(report))
    return report, approved


def open_qualified(root):
    root = Path(root)
    source = json.loads((root / "initial_snapshot.json").read_text())
    candidates = load_replacements(root)
    report, approved = joint_evaluation(root, source, candidates)
    owner = JointCellOwner(root / "owner.sqlite", qualify=lambda request: report["accepted"] and asdict(request) == asdict(approved))
    return owner, source, candidates, report


def inference_steps(root, run="successor:one"):
    root = Path(root)
    models = {name: original.load_model(root, name, "candidate", run) for name in ("mem", "pred")}
    return [
        (original.partition("mem", run), models["mem"], "mem:read", {"inputs": [[0.8, 0.0]]}),
        (original.partition("pred", run), models["pred"], "pred:observe:0", {"operation": "observe", "cursor": 0, "observation": [0.8, 0.0]}),
        (original.partition("pred", run), models["pred"], "pred:observe:1", {"operation": "observe", "cursor": 1, "observation": [0.0, 1.0]}),
        (original.partition("pred", run), models["pred"], "pred:predict", {"operation": "predict", "action": [0.0]}),
    ]


def create_inference_run(owner, root, run="successor:one"):
    steps = inference_steps(root, run)
    seen = set()
    for part, component, _, _ in steps:
        if part.digest not in seen:
            owner.create(part, component, budget=original.BUDGET, total_work_units=original.TOTAL)
            seen.add(part.digest)
    return steps
