"""Bind cumulative parameter-field constraints to actual differentiated heads."""

from dataclasses import dataclass
import threading
import numpy as np
from .field_edit import FieldProposal, HardConstraintField, shared_role_design, graph_metric
from .model import StemCell, ROLES, FAMILIES, FEATURE_NAMES, frozen


@dataclass(frozen=True)
class StemProposal:
    model: StemCell
    field_proposal: object
    parent_model_id: str
    preserved_roles: tuple
    maximum_role_drift: float


def _same_identity(actual, expected):
    return (isinstance(actual, StemCell) and actual.backend is expected.backend
            and all(getattr(actual, name) == getattr(expected, name) for name in (
                "scope", "role", "core_id", "arithmetic", "generation", "model_id")))


def _copy_model(model):
    copied = StemCell(model.weights, scope=model.scope, role=model.role,
                      backend=model.backend, generation=model.generation)
    if not _same_identity(model, copied):
        raise ValueError("source model identity does not match its actual parameters")
    return copied


class StemFieldEditor:
    """Fixed ancestor; common base plus eleven role increments; CPU only.

The fixed core permits explicit state migration within the same arithmetic
profile. This research editor does not authorize production Cell updates.
Model objects and arrays are copied; the trusted runtime backend is shared.
The editor lock protects in-process propose/accept/edit transactions only.
"""

    def __init__(self, model, *, editable_roles, coupling=0.25):
        if not isinstance(model, StemCell):
            raise ValueError("expected StemCell")
        self.editable = tuple(editable_roles)
        if not self.editable or len(set(self.editable)) != len(self.editable) or any(r not in ROLES for r in self.editable):
            raise ValueError("distinct known editable roles required")
        self._lock = threading.RLock()
        self.parent = _copy_model(model)
        self.current = _copy_model(self.parent)
        width = len(FEATURE_NAMES)
        base = self.parent.weights.mean(axis=0).T
        prior = np.vstack([base] + [(self.parent.weights[i].T - base) for i in range(len(ROLES))])
        edges = [(0, i + 1, 1.0) for i in range(len(ROLES))]
        for roles in FAMILIES.values():
            for left, right in zip(roles, roles[1:]):
                edges.append((ROLES.index(left) + 1, ROLES.index(right) + 1, 1.0))
        self.field = HardConstraintField(prior,
            graph_metric(len(ROLES) + 1, width, edges, coupling=coupling), atol=2e-10, rtol=2e-10)
        self.preserved = tuple(role for role in ROLES if role not in self.editable)
        if self.preserved:
            keys = np.tile(np.eye(width), (len(self.preserved), 1))
            ids = np.repeat([ROLES.index(role) for role in self.preserved], width)
            targets = np.vstack([self.parent.weights[ROLES.index(role)].T for role in self.preserved])
            self.field.edit(shared_role_design(keys, ids, len(ROLES)), targets)

    def propose(self, role, features, targets):
        with self._lock:
            if role not in self.editable:
                raise ValueError("role is outside this editor's construction profile")
            features = np.asarray(features)
            if features.ndim != 2 or features.shape[1] != len(FEATURE_NAMES):
                raise ValueError("fixed typed feature matrix required")
            design = shared_role_design(features, np.full(len(features), ROLES.index(role)), len(ROLES))
            proposal = self.field.propose(design, targets)
            blocks = proposal.weights.reshape(len(ROLES) + 1, len(FEATURE_NAMES), 4)
            weights = np.stack([(blocks[0] + blocks[i + 1]).T for i in range(len(ROLES))])
            candidate = self.current.with_weights(weights)
            actual = features @ candidate.weights[ROLES.index(role)].T
            if not np.allclose(actual, targets, atol=3e-10, rtol=3e-10):
                raise ValueError("materialized head does not satisfy supplied knowledge")
            indices = [ROLES.index(name) for name in self.preserved]
            drift = float(np.max(np.abs(candidate.weights[indices] - self.parent.weights[indices]), initial=0))
            if drift > 4e-10:
                raise ValueError("materialized model changes protected role operators")
            return StemProposal(candidate, proposal, self.current.model_id, self.preserved, drift)

    def accept(self, proposal):
        with self._lock:
            if not isinstance(proposal, StemProposal) or proposal.parent_model_id != self.current.model_id:
                raise ValueError("stale or invalid stem proposal")
            if not isinstance(proposal.field_proposal, FieldProposal):
                raise ValueError("expected a retained parameter-field proposal")
            blocks = proposal.field_proposal.weights.reshape(len(ROLES) + 1, len(FEATURE_NAMES), 4)
            weights = np.stack([(blocks[0] + blocks[i + 1]).T for i in range(len(ROLES))])
            # Construct and validate before field.accept can mutate the field.
            # Reusing proposal.model would let its caller later rebind weights,
            # scope or role and thereby change the editor's adopted model.
            candidate = self.current.with_weights(weights)
            if candidate.core_id != self.current.core_id or candidate.arithmetic != self.current.arithmetic:
                raise ValueError("current core or runtime arithmetic identity changed")
            if (not _same_identity(proposal.model, candidate)
                    or not np.array_equal(proposal.model.weights, candidate.weights)):
                raise ValueError("candidate model parameters or identity differ from the expected successor")
            self.field.accept(proposal.field_proposal)
            self.current = candidate
            return self.current

    def edit(self, role, features, targets):
        with self._lock:
            proposal = self.propose(role, features, targets)
            self.accept(proposal)
            return proposal

    @property
    def parameter_field(self):
        with self._lock:
            return frozen(self.field.weights)
