"""Research-only consumption of a source-bound gradient into a candidate copy."""
import copy
import json
import os
from pathlib import Path

import numpy as np

import diag_trace as trace

Model = trace.Model
APPLY = Model._apply_gradients
SAVE = Model.save
MAX_STEP = (1 << 63) - 1


def transition_identity(model):
    """The derivative identity is valid without moments; this transition is not."""
    trace.require(type(model) is Model, "MODEL_KIND")
    trace.require(type(model.steps) is int and 0 <= model.steps <= MAX_STEP, "STEP_PROFILE")
    derivative, _ = trace.identity(model)
    trace.require(sum(value.size for value in model.params.values()) <= 4096, "SIZE_PROFILE")
    trace.require(Model._apply_gradients is APPLY and Model.save is SAVE
                  and "_apply_gradients" not in vars(model) and "save" not in vars(model),
                  "OPTIMIZER_REBOUND")
    keys = tuple(model.params)
    groups = {}
    for name in ("params", "m", "v"):
        values = getattr(model, name)
        trace.require(set(values) == set(keys), "OPTIMIZER_LAYOUT")
        groups[name] = {key: trace.packed(trace.checked(values[key], model.params[key].shape))
                        for key in keys}
    trace.require(all((value >= 0).all() for value in model.v.values()), "SECOND_MOMENT_PROFILE")
    record = {"schema": "hepta.pred1-optimizer-state.v1", "derivative": derivative,
              "parameter_order": list(keys), "steps": model.steps, "groups": groups}
    return trace.digest(trace.canonical(record)), record


class ResearchCandidateTransition:
    """One in-process transition into a create-only research artifact.

    Commitments are caller-pinned bytes, not trusted custody or gradient truth.
    The live parent is never updated. There is no production owner, installation,
    crash-atomic multi-file transaction, global deduplication, EVAL or adoption.
    """

    def __init__(self, model, expected_parent, expected_proposal, expected_ticket, expected_objective,
                 *, learning_rate, gradient_cap, provenance):
        parent, _ = transition_identity(model)
        trace.require(trace.is_digest(expected_parent) and parent == expected_parent,
                      "OPTIMIZER_VERSION")
        trace.require(trace.is_digest(expected_proposal), "PROPOSAL_DIGEST")
        trace.require(trace.is_digest(expected_ticket), "TICKET_DIGEST")
        trace.require(set(expected_objective) == {
            "evidence_id", "loss", "action_digest", "body_digest"}, "OBJECTIVE_FIELDS")
        trace.require(expected_objective["loss"] == trace.LOSS, "OBJECTIVE_IDENTITY")
        trace.require(type(learning_rate) is float and type(gradient_cap) is float,
                      "CONTROL_PROFILE")
        trace.require(np.isfinite([learning_rate, gradient_cap]).all()
                      and learning_rate > 0 and gradient_cap > 0, "CONTROL_VALUES")
        trace.require(set(provenance) == {"mode", "history_digest", "parent_ticket_digest"}
                      and provenance["mode"] in ("FixedCheckpoint", "ReplayFromIndependentStart")
                      and trace.is_digest(provenance["history_digest"])
                      and trace.is_digest(provenance["parent_ticket_digest"]), "PROVENANCE")
        self._model, self._parent, self._proposal = model, expected_parent, expected_proposal
        self._ticket = expected_ticket
        self._objective = trace.canonical(expected_objective)
        self._provenance = trace.canonical(provenance)
        self._rate, self._cap, self._consumed = learning_rate, gradient_cap, False

    def stage(self, raw, directory):
        trace.require(not self._consumed, "PROPOSAL_ALREADY_CONSUMED")
        before, parent = transition_identity(self._model)
        trace.require(before == self._parent, "OPTIMIZER_VERSION")
        trace.require(isinstance(raw, bytes) and len(raw) <= 4 * 1024 * 1024, "PROPOSAL_BOUND")
        trace.require(trace.digest(raw) == self._proposal, "PROPOSAL_DIGEST")
        proposal = json.loads(raw)
        trace.require(trace.canonical(proposal) == raw and set(proposal) == {
            "schema", "identity", "sequence", "rows", "terminal_ordinal", "ticket_digest",
            "objective", "loss_hex", "gradients", "scope"}, "PROPOSAL_ENCODING")
        trace.require(proposal["schema"] == "hepta.raw-fixed-diag-gradient-proposal.v1",
                      "PROPOSAL_SCHEMA")
        trace.require(proposal["identity"] == parent["derivative"], "GRADIENT_VERSION")
        trace.require(trace.canonical(proposal["objective"]) == self._objective, "TARGET_IDENTITY")
        trace.require(proposal["ticket_digest"] == self._ticket, "TICKET_DIGEST")
        provenance = json.loads(self._provenance)
        if provenance["mode"] == "FixedCheckpoint":
            trace.require(provenance["parent_ticket_digest"] == self._ticket, "TICKET_PROVENANCE")
        trace.require(set(proposal["gradients"]) == set(self._model.params), "GRADIENT_LAYOUT")
        # Use the actual parameter iteration order of the source optimizer.
        grads = {key: trace.unpacked(proposal["gradients"][key], value.shape)
                 for key, value in self._model.params.items()}
        loss = float.fromhex(proposal["loss_hex"])
        trace.require(np.isfinite(loss), "LOSS_NONFINITE")
        has_signal = any(np.any(value != 0) for value in grads.values())
        trace.require(not has_signal or self._model.steps < MAX_STEP, "STEP_PROFILE")
        directory = Path(directory)
        trace.require(not directory.exists(), "CANDIDATE_EXISTS")
        child = copy.deepcopy(self._model)
        actual_loss = APPLY(child, loss, grads, self._rate, self._cap)
        after, output = transition_identity(child)
        trace.require(transition_identity(self._model)[0] == before, "PARENT_CHANGED")
        trace.require(child.steps == self._model.steps + int(has_signal), "STEP_TRANSITION")
        if not has_signal:
            trace.require(before == after, "ZERO_GRADIENT_MUTATION")
        directory.mkdir()
        checkpoint = directory / "model.npz"
        checkpoint_sha = SAVE(child, checkpoint)
        record = {"schema": "hepta.pred1-research-training-candidate.v1",
                  "subject": "PRED1DiagonalResearchModel", "parent_digest": before,
                  "parent": parent, "output_digest": after, "output": output,
                  "model_file": "model.npz", "model_sha256": checkpoint_sha,
                  "model_bytes": checkpoint.stat().st_size,
                  "proposal_sha256": self._proposal, "proposal_hex": raw.hex(),
                  "objective": json.loads(self._objective),
                  "provenance": json.loads(self._provenance),
                  "optimizer_controls": {"learning_rate_hex": self._rate.hex(),
                                         "gradient_cap_hex": self._cap.hex()},
                  "loss_hex": float(actual_loss).hex(),
                  "optimizer_steps_consumed": int(has_signal),
                  "scope": "Research candidate only; no installation, EVAL, custody or adoption"}
        body = trace.canonical(record)
        with (directory / "candidate.json").open("xb") as stream:
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
        self._consumed = True
        return body

