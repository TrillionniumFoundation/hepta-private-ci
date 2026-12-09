"""Three declared training algorithms; only released labels enter update()."""
import copy
import json
from pathlib import Path

import numpy as np

import diag_trace as trace
from original_pred1.models import Model as Original
from optimizer_transition import Model, ResearchCandidateTransition, transition_identity
from records import COST, canonical, full_state, packed, sha, write_bytes, write_json

ARMS = ("bptt_replay", "trace_replay", "stale_trace")
ORIGINAL_SHA = "bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b"
CANDIDATE_SHA = "b7cad5906b9ef808c300b5477bdddacc56730e898226722f41384aa467deb57e"


class Learner:
    def __init__(self, arm, config, controls, directory, audit):
        assert arm in ARMS
        self.arm, self.controls, self.directory, self.audit = arm, controls, Path(directory), audit
        self.label = self.directory.parent.name + ":" + arm
        self.directory.mkdir(parents=True, exist_ok=False)
        self.cls = Original if arm == "bptt_replay" else Model
        self.source_sha = ORIGINAL_SHA if arm == "bptt_replay" else CANDIDATE_SHA
        self.model = self.cls(**config)
        self.pending, self.forecasts, self.updates = {}, {}, []
        self.last_checkpoint = None

    def predict(self, view):
        state = full_state(self.model, self.source_sha)
        state_digest = sha(canonical(state))
        action = np.zeros((1, 1), dtype=np.float64)
        with self.audit.scope(self.label + ":predict:" + str(view.episode), "predict", history=view.history):
            if self.arm == "stale_trace":
                old = copy.deepcopy(self.model)
                COST["state_clones"] += 1
                sequence = view.evidence_id + ":stale-prediction"
                stream = trace.DiagonalDerivativeTrace(old, trace.identity(old)[0], sequence, [sequence + ":row"])
                for ordinal in range(view.history.shape[1]):
                    stream.advance(sequence, ordinal, [sequence + ":row"], view.history[:, ordinal])
                snapshot = stream.snapshot()
                write_bytes(self.directory / "running-states" / (str(view.episode) + ".snapshot"), snapshot)
                logits = Model._head(old, {"fast": stream.h}, action)[0]
                self.pending[view.episode] = {"stream": stream, "old_steps": old.steps,
                                              "snapshot_sha256": sha(snapshot), "history_digest": view.history_digest}
            else:
                logits = self.model.forward(view.history, action)
        self.forecasts[view.episode] = {"history_digest": view.history_digest, "checkpoint_digest": state_digest}
        return logits, state, state_digest

    def update(self, view, label, forecast_digest):
        assert view.episode == label.episode and view.evidence_id == label.evidence_id
        assert view.history_digest == label.history_digest == self.forecasts[view.episode]["history_digest"]
        assert sha(canonical(packed(view.history))) == label.history_digest
        assert type(label.value) is int and label.value in (0, 1)
        action = np.zeros((1, 1), dtype=np.float64)
        allowed = np.zeros((1, 2), dtype=bool)
        allowed[0, label.value] = True
        weights = np.ones(1, dtype=np.float64)
        directory = self.directory / "updates" / str(view.episode).zfill(3)
        # The consumer creates only the candidate leaf, not its parent directory.
        directory.parent.mkdir(parents=True, exist_ok=True)
        before = full_state(self.model, self.source_sha)
        before_digest = sha(canonical(before))
        record = {"arm": self.arm, "episode": view.episode, "released_tick": label.released_tick,
                  "forecast_sha256": forecast_digest, "history_digest": label.history_digest,
                  "target_value": label.value, "target_time": view.history.shape[1]+1,
                  "current_before": before_digest, "steps_before": self.model.steps,
                  "completed": False, "algorithm": self.arm}
        self.updates.append(record)
        history = None if self.arm == "stale_trace" else view.history
        with self.audit.scope(self.label + ":update:" + str(view.episode), "update", history=history, allowed=allowed):
            if self.arm == "bptt_replay":
                loss = self.model.fit_step(view.history, action, allowed, sample_weights=weights,
                                          lr=self.controls["learning_rate"], clip=self.controls["gradient_cap"])
                directory.mkdir(parents=True, exist_ok=False)
                self.model.save(directory / "model.npz")
                record["gradient_checkpoint"] = before_digest
            else:
                objective = {"evidence_id": label.evidence_id, "loss": trace.LOSS,
                             "action_digest": sha(canonical(packed(action))),
                             "body_digest": sha(canonical({"allowed": packed(allowed), "weights": packed(weights)}))}
                target = {"evidence_id": label.evidence_id, "allowed": allowed, "weights": weights}
                if self.arm == "trace_replay":
                    parent_digest, _ = transition_identity(self.model)
                    sequence = label.evidence_id + ":current-replay"
                    stream = trace.DiagonalDerivativeTrace(self.model, trace.identity(self.model)[0], sequence, [sequence + ":row"])
                    for ordinal in range(view.history.shape[1]):
                        stream.advance(sequence, ordinal, [sequence + ":row"], view.history[:, ordinal])
                    snapshot = stream.snapshot()
                    write_bytes(self.directory / "replay-states" / (str(view.episode) + ".snapshot"), snapshot)
                else:
                    pending = self.pending.pop(view.episode)
                    assert pending["history_digest"] == label.history_digest
                    stream = pending["stream"]
                    parent_digest, _ = transition_identity(self.model)
                    record["gradient_age_in_updates"] = self.model.steps - pending["old_steps"]
                    record["old_running_snapshot_sha256"] = pending["snapshot_sha256"]
                # The target body did not exist at forecast time; only now is it bound.
                ticket = stream.freeze_terminal(objective, action)
                raw = stream.teach(ticket, target)
                assert raw is not None
                proposal = json.loads(raw)
                record.update(gradient_checkpoint=proposal["identity"], proposal_sha256=sha(raw),
                              ticket_digest=ticket, objective=objective, current_transition_before=parent_digest)
                loss = float.fromhex(proposal["loss_hex"])
                if self.arm == "trace_replay":
                    consumer = ResearchCandidateTransition(self.model, parent_digest, sha(raw), ticket, objective,
                        learning_rate=self.controls["learning_rate"], gradient_cap=self.controls["gradient_cap"],
                        provenance={"mode": "FixedCheckpoint", "history_digest": label.history_digest,
                                    "parent_ticket_digest": ticket})
                    # A fresh current-checkpoint trace is linked to the committed forecast separately.
                    # Do not invent a prediction-time target ticket or relabel a forecast hash as one.
                    candidate = json.loads(consumer.stage(raw, directory))
                    COST["state_clones"] += 1
                    record["current_transition_after"] = candidate["output_digest"]
                else:
                    grads = {key: trace.unpacked(proposal["gradients"][key], value.shape)
                             for key, value in self.model.params.items()}
                    # Explicit asynchronous algorithm: old theta gradient, current optimizer state.
                    Model._apply_gradients(self.model, loss, grads, self.controls["learning_rate"], self.controls["gradient_cap"])
                    record["current_transition_after"] = transition_identity(self.model)[0]
                    directory.mkdir(parents=True, exist_ok=False)
                    self.model.save(directory / "model.npz")
                write_bytes(directory / "raw-proposal.json", raw)
            checkpoint = directory / "model.npz"
            restored = self.cls.load(checkpoint)
            if self.arm != "bptt_replay":
                assert transition_identity(restored)[0] == record["current_transition_after"]
            else:
                assert full_state(self.model, self.source_sha) == full_state(restored, self.source_sha)
            # This assignment belongs to the research training harness, not a production owner.
            self.model = restored
        after = full_state(self.model, self.source_sha)
        assert self.model.steps == record["steps_before"] + 1
        record.update(completed=True, steps_after=self.model.steps, loss_hex=float(loss).hex(),
                      current_after=sha(canonical(after)), checkpoint_sha256=sha(checkpoint.read_bytes()),
                      checkpoint_bytes=checkpoint.stat().st_size)
        write_json(directory / "transition.json", record)
        self.last_checkpoint = checkpoint
        return record

    def predict_evaluation(self, observed):
        action = np.zeros((len(observed), 1), dtype=np.float64)
        with self.audit.scope(self.label + ":evaluation", "evaluation_prediction", history=observed):
            logits = self.model.forward(observed, action)
        return logits, full_state(self.model, self.source_sha)

    def score_archived_logits(self, label, logits, targets):
        allowed = np.zeros(logits.shape, dtype=bool)
        allowed[np.arange(len(targets)), targets] = True
        with self.audit.scope(self.label + ":score:" + label, "score_after_archive", allowed=allowed):
            return self.cls._coarsened_loss_and_gradient(logits, allowed, np.ones(len(targets)))[0]
