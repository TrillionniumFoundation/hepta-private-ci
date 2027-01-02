"""Bind an explicit two-cell gate artifact to the frozen context owner.

The owner's legacy token field named model_id carries a COMPOSITE predictor
identity in this bridge. It is never represented as one edited F32 model.
"""
from dataclasses import dataclass
import json
from pathlib import Path
from types import SimpleNamespace

import context_owner
from context_owner import ContextBinding, PhaseContextOwner, canonical, digest

BRIDGE_RUNTIME_ID = digest(Path(__file__).read_bytes())
IDENTITY_KIND = "two-cell Bayesian composite predictor, not a 25-F32 weight artifact"


@dataclass(frozen=True)
class _GateView:
    """Private method-shape adapter; identity explicitly means gate_id."""
    gate: object

    @property
    def identity(self):
        return self.gate.gate_id

    def dumps(self):
        return self.gate.composite_artifact()

    def initial(self):
        return self.gate.initial()

    def observe(self, state, observation, sensor, elapsed):
        return self.gate.observe(state, observation, sensor, elapsed)

    def forecast(self, state, elapsed, delay=0):
        return self.gate.forecast(state, elapsed, delay)

    def checkpoint(self, state):
        return self.gate.checkpoint(state)


@dataclass(frozen=True)
class CompositeOwnerHandle:
    owner: PhaseContextOwner
    bindings: tuple
    gate: object
    composite_artifact_sha256: str
    composite_runtime_id: str
    identity_kind: str = IDENTITY_KIND


def make_composite_owner(model_module, gate_module, owner_id, contexts, composite_artifact,
                         cell_artifacts, *, expected_gate_source_sha256,
                         expected_owner_source_sha256, initial_epoch=1):
    """Cold-load exactly two ordered F32 artifacts and a neutral-prior gate.

    Inputs are explicit immutable source/artifact identities. No observations,
    context labels for latent-cell selection, teacher or terminal label enters
    this constructor. Only the frozen neutral-prior profile is admitted here.
    """
    if (type(composite_artifact) is not bytes or not 0 < len(composite_artifact) <= 8192
            or len(cell_artifacts) != 2 or any(type(raw) is not bytes for raw in cell_artifacts)):
        raise ValueError("bounded explicit composite and two artifact bytes required")
    if (digest(Path(gate_module.__file__).read_bytes()) != expected_gate_source_sha256
            or gate_module.GATE_RUNTIME_ID != expected_gate_source_sha256
            or digest(Path(context_owner.__file__).read_bytes()) != expected_owner_source_sha256):
        raise ValueError("gate or owner source identity mismatch")
    document = json.loads(composite_artifact)
    if (not isinstance(document, dict) or canonical(document) != composite_artifact
            or document.get("prior_exact") != ["1/2", "1/2"]
            or document.get("source_context_used_as_cell_label") is not False):
        raise ValueError("only canonical neutral-prior composite artifacts are admitted")
    cells = tuple(model_module.Model.loads(raw) for raw in cell_artifacts)
    gate = gate_module.PhaseContextGate(model_module, cells, prior=(.5, .5))
    if gate.composite_artifact() != composite_artifact:
        raise ValueError("ordered cell artifacts or composite/source identity differ")
    composite_runtime = digest(canonical({
        "schema": "hepta.phase-context.composite-runtime.v1",
        "model_runtime_id": gate.model_runtime_id,
        "gate_runtime_id": gate.gate_runtime_id,
        "owner_source_sha256": expected_owner_source_sha256,
        "bridge_source_sha256": BRIDGE_RUNTIME_ID,
    }))

    class ExactCompositeLoader:
        @staticmethod
        def loads(raw):
            if type(raw) is not bytes or raw != composite_artifact:
                raise ValueError("only the exact cold-loaded composite is admitted")
            return _GateView(gate)

    facade = SimpleNamespace(RUNTIME_ID=composite_runtime, Model=ExactCompositeLoader)
    artifact_sha = digest(composite_artifact)
    bindings = tuple(ContextBinding(context, artifact_sha, gate.gate_id,
                                    composite_runtime, initial_epoch) for context in contexts)
    owner = PhaseContextOwner(facade, owner_id, [(binding, composite_artifact) for binding in bindings])
    return CompositeOwnerHandle(owner, bindings, gate, artifact_sha, composite_runtime)
