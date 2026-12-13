"""Research-only fixed-checkpoint diagonal derivative trace; no update authority."""

import hashlib
import json
from pathlib import Path

import numpy as np
from hepta_pred1 import models as kernel

Model = kernel.Model
SOURCE_SHA = "bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b"
LOSS = "hepta_pred1.Model.coarsened_nll@" + SOURCE_SHA
METHODS = {name: getattr(Model, name) for name in (
    "initial_state", "_step", "_head", "_coarsened_loss_and_gradient")}
SIGMOID = kernel.sigmoid


class Refusal(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise Refusal(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def packed(array):
    array = np.ascontiguousarray(array)
    return {"shape": list(array.shape), "dtype": array.dtype.str, "hex": array.tobytes().hex()}


def checked(value, shape, dtype="<f8"):
    array = np.asarray(value)
    require(array.shape == shape and array.dtype == np.dtype(dtype), "ARRAY_LAYOUT")
    require(np.isfinite(array).all(), "ARRAY_NONFINITE")
    return array.copy()


def unpacked(value, shape, dtype="<f8"):
    require(set(value) == {"shape", "dtype", "hex"}, "ARRAY_ENCODING")
    require(value["shape"] == list(shape) and value["dtype"] == np.dtype(dtype).str, "ARRAY_LAYOUT")
    require(len(value["hex"]) == int(np.prod(shape)) * np.dtype(dtype).itemsize * 2, "ARRAY_BYTES")
    return checked(np.frombuffer(bytes.fromhex(value["hex"]), dtype=dtype).reshape(shape), shape, dtype)


def is_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def identity(model):
    require(type(model) is Model and model.kind == "diag_ssm", "MODEL_KIND")
    require(digest(Path(kernel.__file__).read_bytes()) == SOURCE_SHA, "OPERATOR_SOURCE")
    require(kernel.sigmoid is SIGMOID and all(
        name not in vars(model) and getattr(Model, name) is method for name, method in METHODS.items()
    ), "OPERATOR_REBOUND")
    shapes = {"Wx": (model.d, model.h), "bx": (model.h,), "decay": (model.h,),
              "Wh": (model.h + model.a, model.h), "bh": (model.h,),
              "Wy": (model.h, model.k), "by": (model.k,)}
    require(set(model.params) == set(shapes), "PARAMETER_LAYOUT")
    require(all(model.params[k].shape == v for k, v in shapes.items()), "PARAMETER_LAYOUT")
    parameters = {k: packed(checked(model.params[k], v)) for k, v in shapes.items()}
    keys = ("Wx", "bx", "decay")
    owners = [index[-1] for k in keys for index in np.ndindex(shapes[k])]
    layout = {"keys": list(keys), "shapes": [list(shapes[k]) for k in keys], "owners": owners}
    descriptor = {"source_sha256": SOURCE_SHA, "config": model.config,
                  "runtime_dimensions": [model.d, model.a, model.k, model.h],
                  "optimizer_steps": model.steps, "parameters": parameters}
    return {"source_sha256": SOURCE_SHA, "model_digest": digest(canonical(descriptor)),
            "layout_digest": digest(canonical(layout))}, np.array(owners, dtype=int)


class DiagonalDerivativeTrace:
    """Two or more independent state rows may share one ordered batch stream.

    Caller-pinned checkpoint/snapshot hashes establish byte commitments only.
    They do not establish external custody, authenticity, freshness or anti-rollback.
    One terminal ticket per stream; a taught checkpoint refuses local reuse.
    """

    def __init__(self, model, expected_identity, sequence_id, row_ids):
        actual, self._owners = identity(model)
        require(actual == expected_identity, "MODEL_VERSION")
        require(isinstance(sequence_id, str) and 0 < len(sequence_id) <= 256, "SEQUENCE_ID")
        require(1 <= len(row_ids) <= 32 and len(set(row_ids)) == len(row_ids), "ROW_IDENTITIES")
        require(all(isinstance(x, str) and 0 < len(x) <= 256 for x in row_ids), "ROW_IDENTITIES")
        require(len(self._owners) <= 4096, "TRACE_BOUND")
        self._model, self._expected = model, dict(expected_identity)
        self._sequence, self._rows = sequence_id, tuple(row_ids)
        self._h = Model.initial_state(model, len(row_ids))["fast"]
        self._e = np.zeros((len(row_ids), len(self._owners)))
        self._ordinal, self._phase, self._ticket, self._proposal_digest = 0, "running", None, None
        self._prefix = digest(canonical([actual, sequence_id, row_ids, "zero-independent-initial-state"]))

    @property
    def h(self):
        return self._h.copy()

    @property
    def e(self):
        return self._e.copy()

    @property
    def ordinal(self):
        return self._ordinal

    def _current(self):
        require(identity(self._model)[0] == self._expected, "MODEL_VERSION")

    def snapshot(self):
        self._current()
        return canonical({"schema": "hepta.diag-derivative-state.v1", "identity": self._expected,
                          "sequence": self._sequence, "rows": self._rows, "ordinal": self._ordinal,
                          "prefix": self._prefix, "h": packed(self._h), "e": packed(self._e),
                          "phase": self._phase, "ticket_hex": self._ticket.hex() if self._ticket else None,
                          "proposal_digest": self._proposal_digest})

    @classmethod
    def restore(cls, model, expected_identity, sequence_id, row_ids, raw, expected_snapshot_digest):
        require(isinstance(raw, bytes) and len(raw) <= 4 * 1024 * 1024, "SNAPSHOT_BOUND")
        require(is_digest(expected_snapshot_digest) and digest(raw) == expected_snapshot_digest, "SNAPSHOT_DIGEST")
        data = json.loads(raw)
        require(canonical(data) == raw and set(data) == {"schema", "identity", "sequence", "rows",
                "ordinal", "prefix", "h", "e", "phase", "ticket_hex", "proposal_digest"}, "SNAPSHOT_ENCODING")
        require(data["schema"] == "hepta.diag-derivative-state.v1", "SNAPSHOT_SCHEMA")
        require(data["sequence"] == sequence_id and data["rows"] == list(row_ids), "SNAPSHOT_SEQUENCE")
        require(data["identity"] == expected_identity and identity(model)[0] == expected_identity, "MODEL_VERSION")
        require(type(data["ordinal"]) is int and 0 <= data["ordinal"] <= 10000, "ORDINAL_BOUND")
        require(is_digest(data["prefix"]), "PREFIX_ENCODING")
        require(data["phase"] in ("running", "pending", "taught"), "PHASE")
        state = cls(model, expected_identity, sequence_id, row_ids)
        state._h = unpacked(data["h"], state._h.shape)
        state._e = unpacked(data["e"], state._e.shape)
        state._ordinal, state._prefix, state._phase = data["ordinal"], data["prefix"], data["phase"]
        state._ticket = bytes.fromhex(data["ticket_hex"]) if data["ticket_hex"] is not None else None
        state._proposal_digest = data["proposal_digest"]
        require((state._ticket is None) == (state._phase == "running"), "PHASE_TICKET")
        require((state._proposal_digest is not None) == (state._phase == "taught"), "PHASE_PROPOSAL")
        if state._proposal_digest is not None:
            require(is_digest(state._proposal_digest), "PROPOSAL_DIGEST")
        if state._ticket is not None:
            state._ticket_data()
        return state

    def advance(self, sequence_id, ordinal, row_ids, observation):
        self._current()
        require(self._phase != "taught", "PHASE")
        require(sequence_id == self._sequence and tuple(row_ids) == self._rows, "SEQUENCE_ROWS")
        require(type(ordinal) is int and ordinal == self._ordinal and ordinal < 10000, "OBSERVATION_ORDER")
        x = checked(observation, (len(self._rows), self._model.d))
        state, (_, previous, n, alpha) = Model._step(self._model, x, {"fast": self._h})
        gate = (1 - alpha) * (1 - n**2)
        direct = np.concatenate(((gate[:, None, :] * x[:, :, None]).reshape(len(x), -1),
                                 gate, (previous - n) * alpha * (1 - alpha)), axis=1)
        eligibility = self._e * alpha[self._owners] + direct
        require(np.isfinite(state["fast"]).all() and np.isfinite(eligibility).all(), "NONFINITE_DERIVATIVE")
        self._h, self._e = state["fast"].copy(), eligibility
        self._prefix = digest(canonical([self._prefix, ordinal, self._rows, packed(x)]))
        self._ordinal += 1

    def freeze_terminal(self, objective, action):
        self._current()
        require(self._phase == "running" and self._ordinal > 0, "PHASE")
        require(set(objective) == {"evidence_id", "loss", "action_digest", "body_digest"}, "OBJECTIVE_FIELDS")
        require(objective["loss"] == LOSS and isinstance(objective["evidence_id"], str)
                and 0 < len(objective["evidence_id"]) <= 256, "OBJECTIVE_IDENTITY")
        require(is_digest(objective["body_digest"]) and is_digest(objective["action_digest"]), "OBJECTIVE_DIGEST")
        action = checked(action, (len(self._rows), self._model.a))
        require(digest(canonical(packed(action))) == objective["action_digest"], "ACTION_BINDING")
        self._ticket = canonical({"identity": self._expected, "sequence": self._sequence,
                                 "rows": self._rows, "ordinal": self._ordinal, "prefix": self._prefix,
                                 "h": packed(self._h), "e": packed(self._e), "action": packed(action),
                                 "objective": objective})
        self._phase = "pending"
        return digest(self._ticket)

    def _ticket_data(self):
        data = json.loads(self._ticket)
        require(canonical(data) == self._ticket and set(data) == {
            "identity", "sequence", "rows", "ordinal", "prefix", "h", "e", "action", "objective"}, "TICKET_ENCODING")
        require(data["identity"] == self._expected and data["sequence"] == self._sequence
                and data["rows"] == list(self._rows), "TICKET_BINDING")
        require(type(data["ordinal"]) is int and 0 < data["ordinal"] <= self._ordinal
                and is_digest(data["prefix"]), "TICKET_ORDER")
        objective = data["objective"]
        require(set(objective) == {"evidence_id", "loss", "action_digest", "body_digest"}, "OBJECTIVE_FIELDS")
        require(objective["loss"] == LOSS and isinstance(objective["evidence_id"], str)
                and 0 < len(objective["evidence_id"]) <= 256, "OBJECTIVE_IDENTITY")
        require(is_digest(objective["body_digest"]) and is_digest(objective["action_digest"]), "OBJECTIVE_DIGEST")
        h, e = unpacked(data["h"], self._h.shape), unpacked(data["e"], self._e.shape)
        action = unpacked(data["action"], (len(self._rows), self._model.a))
        require(digest(canonical(data["action"])) == data["objective"]["action_digest"], "ACTION_BINDING")
        return data, h, e, action

    def teach(self, expected_ticket_digest, target):
        self._current()
        require(self._phase == "pending", "PHASE")
        require(digest(self._ticket) == expected_ticket_digest, "TICKET_DIGEST")
        if target is None:
            return None
        data, h, e, action = self._ticket_data()
        objective = data["objective"]
        require(set(target) == {"evidence_id", "allowed", "weights"}
                and target["evidence_id"] == objective["evidence_id"], "TARGET_IDENTITY")
        if target["allowed"] is None:
            return None
        allowed = checked(target["allowed"], (len(self._rows), self._model.k), "|b1")
        weights = checked(target["weights"], (len(self._rows),))
        require(allowed.any(axis=1).all() and (weights >= 0).all() and (weights > 0).any(), "TARGET_VALUES")
        if np.any(allowed.all(axis=1) & (weights > 0)):
            return None  # Incomplete labels remain pending; do not mint a zero-loss teaching event.
        body = {"allowed": packed(allowed), "weights": packed(weights)}
        require(digest(canonical(body)) == objective["body_digest"], "TARGET_BODY")
        logits, (features, hidden) = Model._head(self._model, {"fast": h}, action)
        loss, dl = Model._coarsened_loss_and_gradient(logits, allowed, weights)
        p = self._model.params
        dh = (dl @ p["Wy"].T) * (1 - hidden**2)
        teacher = (dh @ p["Wh"].T)[:, :self._model.h]
        encoder = (teacher[:, self._owners] * e).sum(axis=0)
        gradients = {"Wy": hidden.T @ dl, "by": dl.sum(axis=0),
                     "Wh": features.T @ dh, "bh": dh.sum(axis=0)}
        start = 0
        for key in ("Wx", "bx", "decay"):
            end = start + p[key].size
            gradients[key] = encoder[start:end].reshape(p[key].shape)
            start = end
        require(np.isfinite(loss) and all(np.isfinite(v).all() for v in gradients.values()), "NONFINITE_GRADIENT")
        proposal = canonical({"schema": "hepta.raw-fixed-diag-gradient-proposal.v1",
                              "identity": self._expected, "sequence": self._sequence, "rows": self._rows,
                              "terminal_ordinal": data["ordinal"], "ticket_digest": expected_ticket_digest,
                              "objective": objective, "loss_hex": loss.hex(),
                              "gradients": {k: packed(v) for k, v in gradients.items()},
                              "scope": "raw local derivative; no update, EVAL, custody or adoption authority"})
        self._phase, self._proposal_digest = "taught", digest(proposal)
        return proposal
