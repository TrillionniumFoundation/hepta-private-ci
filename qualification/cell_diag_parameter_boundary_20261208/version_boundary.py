"""Research-only parameter boundaries; every mode states its gradient objective."""
from enum import Enum
import json

import numpy as np

import diag_trace as trace


class BoundaryMode(Enum):
    REPLAY = "ReplayFromIndependentStart"
    DETACH = "CarryStateStopGradient"
    READOUT_ONLY = "RebindReadoutOnly"


def encoder_record(model):
    """Actual recurrent parameter bytes, not a claimed optimizer-group mask."""
    return {"source": trace.SOURCE_SHA, "config": model.config,
            "parameters": {name: trace.packed(model.params[name])
                           for name in ("Wx", "bx", "decay")}}


class ParameterBoundaryTrace:
    """One explicit cutover from an ordinary zero-origin fixed-version trace.

    Caller-pinned hashes remain byte commitments, not custody or update authority.
    A pending old teaching ticket must be handled with its old checkpoint first.
    This research interface does not implement chained cutovers or owner recovery.
    """

    @classmethod
    def cutover(cls, old, new_model, expected_new_identity, mode,
                expected_origin_digest, *, history=None, expected_history_digest=None):
        trace.require(type(old) is trace.DiagonalDerivativeTrace, "ORIGIN_TYPE")
        trace.require(type(mode) is BoundaryMode, "BOUNDARY_MODE")
        origin_bytes = old.snapshot()
        trace.require(trace.is_digest(expected_origin_digest)
                      and trace.digest(origin_bytes) == expected_origin_digest, "ORIGIN_COMMITMENT")
        origin = json.loads(origin_bytes)
        trace.require(origin["phase"] == "running" and origin["ordinal"] > 0, "ORIGIN_PHASE")
        new_identity = trace.identity(new_model)[0]
        trace.require(new_identity == expected_new_identity, "MODEL_VERSION")
        trace.require(old._model.config == new_model.config
                      and new_identity["layout_digest"] == origin["identity"]["layout_digest"], "BOUNDARY_LAYOUT")
        old_encoder, new_encoder = encoder_record(old._model), encoder_record(new_model)
        same_encoder = old_encoder == new_encoder
        if mode is BoundaryMode.READOUT_ONLY:
            trace.require(same_encoder, "ENCODER_CHANGED")
        rows, cutoff = origin["rows"], origin["ordinal"]
        history_digest = None
        if mode is BoundaryMode.REPLAY:
            trace.require(history is not None and expected_history_digest is not None, "HISTORY_REQUIRED")
            history = trace.checked(history, (len(rows), cutoff, new_model.d))
            history_digest = trace.digest(trace.canonical(trace.packed(history)))
            trace.require(history_digest == expected_history_digest, "HISTORY_COMMITMENT")
            prefix = trace.digest(trace.canonical([origin["identity"], origin["sequence"], rows,
                                                   "zero-independent-initial-state"]))
            for ordinal in range(cutoff):
                prefix = trace.digest(trace.canonical([prefix, ordinal, rows,
                                                       trace.packed(history[:, ordinal])]))
            trace.require(prefix == origin["prefix"], "HISTORY_PREFIX")
        else:
            trace.require(history is None and expected_history_digest is None, "UNUSED_HISTORY")
        descriptor = {
            "schema": "hepta.diag-parameter-boundary.v1", "mode": mode.value,
            "old_identity": origin["identity"], "new_identity": new_identity,
            "origin_snapshot_digest": expected_origin_digest, "old_sequence": origin["sequence"],
            "old_prefix": origin["prefix"], "rows": rows, "global_cutoff": cutoff,
            "old_encoder_digest": trace.digest(trace.canonical(old_encoder)),
            "new_encoder_digest": trace.digest(trace.canonical(new_encoder)),
            "encoder_bytes_equal": same_encoder, "replay_history_digest": history_digest,
            "objective": {
                BoundaryMode.REPLAY: "one fixed new checkpoint on the complete recorded history",
                BoundaryMode.DETACH: "new checkpoint on suffix; old h is a fixed external initial condition",
                BoundaryMode.READOUT_ONLY: "complete recorded history with unchanged encoder and current readout",
            }[mode],
        }
        boundary_bytes = trace.canonical(descriptor)
        sequence = "boundary:" + trace.digest(boundary_bytes)
        inner = trace.DiagonalDerivativeTrace(new_model, new_identity, sequence, rows)
        if mode is BoundaryMode.REPLAY:
            for ordinal in range(cutoff):
                inner.advance(sequence, ordinal, rows, history[:, ordinal])
            offset = 0
        else:
            inner._h = trace.unpacked(origin["h"], inner.h.shape)
            if mode is BoundaryMode.READOUT_ONLY:
                inner._e = trace.unpacked(origin["e"], inner.e.shape)
            else:
                inner._e = np.zeros_like(inner.e)
            # Do not label a retained nonzero origin as the base zero-state genesis.
            inner._prefix = trace.digest(trace.canonical([
                "explicit-parameter-boundary-origin", descriptor,
                trace.packed(inner._h), trace.packed(inner._e)]))
            offset = cutoff
        result = cls()
        result._trace, result._boundary, result._offset = inner, boundary_bytes, offset
        return result

    @property
    def global_ordinal(self):
        return self._offset + self._trace.ordinal

    @property
    def h(self):
        return self._trace.h

    @property
    def e(self):
        return self._trace.e

    def snapshot(self):
        return trace.canonical({"schema": "hepta.diag-parameter-boundary-state.v1",
                                "boundary_hex": self._boundary.hex(), "offset": self._offset,
                                "global_ordinal": self.global_ordinal,
                                "state_hex": self._trace.snapshot().hex()})

    def advance(self, global_ordinal, row_ids, observation):
        trace.require(type(global_ordinal) is int and global_ordinal == self.global_ordinal, "SEGMENT_ORDER")
        self._trace.advance(self._trace._sequence, self._trace.ordinal, row_ids, observation)

    def freeze_terminal(self, objective, action):
        return self._trace.freeze_terminal(objective, action)

    def teach(self, ticket_digest, target):
        proposal = self._trace.teach(ticket_digest, target)
        if proposal is None:
            return None
        inner = json.loads(proposal)
        return trace.canonical({"schema": "hepta.diag-boundary-raw-gradient.v1",
                                "boundary_hex": self._boundary.hex(),
                                "boundary_digest": trace.digest(self._boundary),
                                "global_terminal_ordinal": self._offset + inner["terminal_ordinal"],
                                "raw_gradient_proposal_hex": proposal.hex(),
                                "scope": "declared local objective only; no update, EVAL or custody authority"})
