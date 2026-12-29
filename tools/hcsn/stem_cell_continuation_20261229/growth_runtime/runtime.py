"""Explicit schema generations around the unmodified 26-coordinate HCSN core."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path

import numpy as np
from tools.hcsn.stem_cell_20261229.model import ACTIONS, FEATURE_NAMES, ROLES, State, StemCell, frozen

from provider import PROVIDER_ID, canonical, digest, parse_envelope

EXTENSIONS = ("stale_observation", "insufficient_execution_time")
STATE_SCHEMA = "hepta.hcsn.growth-runtime.state.v1"


@dataclass(frozen=True)
class RuntimeState:
    base_state: State
    model_id: str
    schema_id: str
    encoder_generation: int


@dataclass(frozen=True)
class RuntimeResult:
    state: RuntimeState
    features: np.ndarray
    heads: dict
    action: str
    base_action: str


class GrowthRuntime:
    def __init__(self, weights, *, scope, stem_generation, stage, source_model_id,
                 source_schema_id, parent_runtime_id, implementation_digest, backend=None):
        weights = np.asarray(weights, dtype=np.float64)
        if stage not in (0, 1, 2) or weights.shape != (11, 4, 26 + stage):
            raise ValueError("growth tensor shape/stage mismatch")
        if not np.isfinite(weights).all() or np.max(np.abs(weights)) > 8:
            raise ValueError("finite bounded weights required")
        self.base = StemCell(weights[:, :, :26], scope=scope, generation=stem_generation, backend=backend)
        self.weights = frozen(weights)
        self.stage = stage
        self.encoder_generation = stage + 1
        self.source_model_id = source_model_id
        self.parent_runtime_id = parent_runtime_id
        self.schema_id = digest(dict(schema="hepta.hcsn.growth-runtime.features.v1",
            core=self.base.core_id, source_schema_id=source_schema_id, provider_id=PROVIDER_ID,
            features=FEATURE_NAMES + EXTENSIONS[:stage], generation=self.encoder_generation,
            legacy_support="all new coordinates exactly zero; same physical core"))
        self.model_id = digest(dict(schema="hepta.hcsn.growth-runtime.model.v1",
            source_model_id=source_model_id, base_model_id=self.base.model_id,
            schema_id=self.schema_id, weights_sha256=hashlib.sha256(self.weights.tobytes()).hexdigest(),
            arithmetic=self.base.arithmetic, parent_runtime_id=parent_runtime_id))
        self.encoder_digest = digest(dict(schema="hepta.hcsn.growth-runtime.encoder.v1",
            model_id=self.model_id, schema_id=self.schema_id, provider_id=PROVIDER_ID,
            implementation_digest=implementation_digest, encoder_generation=self.encoder_generation,
            raw_input="UTF-8 JSON bytes multiplied by 65536; Event plus Metadata envelope"))

    def initial_state(self):
        return RuntimeState(self.base.initial_state(), self.model_id, self.schema_id, self.encoder_generation)

    def check_state(self, state):
        if not isinstance(state, RuntimeState) or (state.model_id, state.schema_id, state.encoder_generation) != (
                self.model_id, self.schema_id, self.encoder_generation):
            raise ValueError("state model/schema/generation mismatch; explicit migration required")
        self.base._check_state(state.base_state)

    def migrate(self, state, source):
        source.check_state(state)
        if source.model_id != self.parent_runtime_id or self.stage != source.stage + 1:
            raise ValueError("migration requires the exact immediate predecessor")
        if source.base.model_id != self.base.model_id or source.base.scope != self.base.scope:
            raise ValueError("growth migration may not change core, base weights, arithmetic or scope")
        if self.weights[:, :, :source.weights.shape[-1]].tobytes() != source.weights.tobytes():
            raise ValueError("growth migration changed protected coefficients")
        copied = self.base.migrate_state(state.base_state, source.base)
        return RuntimeState(copied, self.model_id, self.schema_id, self.encoder_generation)

    def step(self, event, state, envelope):
        self.check_state(state)
        _, extension = parse_envelope(envelope, self.stage)
        base = self.base.step(event, state.base_state)
        features = frozen(np.r_[base.features, extension])
        if self.base.backend is None:
            # Preserve the original F64 reduction whenever new coordinates are zero.
            heads = dict(base.heads)
            for j, value in enumerate(extension):
                if value:
                    for i, role in enumerate(ROLES):
                        column = self.weights[i, :, 26+j]
                        if np.any(column):
                            heads[role] = frozen(heads[role] + column * value)
        elif self.stage:
            # The preceding base readout is an explicit same-state counterfactual.
            output = self.base.backend.readout(features, self.weights.reshape(44, -1), np.zeros(44))
            heads = {role: frozen(output.reshape(11, 4)[i]) for i, role in enumerate(ROLES)}
        else:
            heads = base.heads
        action = "WAIT" if event.budget == 0 else ACTIONS[int(np.argmax(heads["Decision"]))]
        return RuntimeResult(RuntimeState(base.state, self.model_id, self.schema_id, self.encoder_generation),
                             features, heads, action, base.action)

    def state_value(self, state):
        self.check_state(state)
        b = state.base_state
        return dict(schema=STATE_SCHEMA, model_id=self.model_id, feature_schema_id=self.schema_id,
            encoder_generation=self.encoder_generation, encoder_digest=self.encoder_digest,
            base=dict(b=b.b.tolist(), ready=b.ready.tolist(), memory=b.memory.tolist(),
                      clock=b.clock, scope=b.scope, model_id=b.model_id))

    def save_state(self, state, path):
        value = self.state_value(state)
        value["content_digest"] = digest(value)
        with Path(path).open("xb") as handle:
            handle.write(canonical(value))
            handle.flush()
            os.fsync(handle.fileno())
        return value["content_digest"]

    def load_state(self, path, *, expected_digest):
        value = json.loads(Path(path).read_text())
        content = value.pop("content_digest")
        if digest(value) != content or content != expected_digest:
            raise ValueError("state content digest mismatch")
        if (value["schema"], value["model_id"], value["feature_schema_id"],
                value["encoder_generation"], value["encoder_digest"]) != (
                STATE_SCHEMA, self.model_id, self.schema_id, self.encoder_generation, self.encoder_digest):
            raise ValueError("state version, model, schema or encoder mismatch")
        b = value["base"]
        base = State(frozen(b["b"]), frozen(b["ready"]), frozen(b["memory"]),
                     b["clock"], b["scope"], b["model_id"])
        state = RuntimeState(base, self.model_id, self.schema_id, self.encoder_generation)
        self.check_state(state)
        return state


def load_chain(root, bindings, scope, backend):
    root = Path(root)
    models = []
    for item in bindings["models"]:
        path = root / item["weights_path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["weights_file_sha256"]:
            raise ValueError("model weights changed")
        model = GrowthRuntime(np.load(path, allow_pickle=False), scope=scope, stem_generation=2,
            stage=item["stage"], source_model_id=item["source_model_id"], source_schema_id=item["source_schema_id"],
            parent_runtime_id=None if not models else models[-1].model_id,
            implementation_digest=bindings["implementation_digest"], backend=backend)
        models.append(model)
    return models
