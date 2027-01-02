"""Cold replay through the existing context owner and actual frozen models."""
from dataclasses import dataclass, asdict
import json
import os
from types import SimpleNamespace

from bundle_io import FROZEN, canonical, digest, document, modules, regular_bytes, validate_bundle


@dataclass(frozen=True)
class Prediction:
    probability_plus: float
    parent_probability: float
    proposal_probability: float
    component_probabilities: tuple
    context_probabilities: tuple


@dataclass(frozen=True)
class BundleView:
    raw: bytes
    model: object
    gate: object
    safety: object

    @property
    def identity(self):
        return digest(self.raw)

    def dumps(self):
        return self.raw

    def initial(self):
        return self.gate.initial() if self.gate is not None else self.model.initial()

    def observe(self, state, observation, sensor, elapsed):
        consumer = self.gate if self.gate is not None else self.model
        return consumer.observe(state, observation, sensor, elapsed)

    def checkpoint(self, state):
        consumer = self.gate if self.gate is not None else self.model
        return canonical(dict(bundle_id=self.identity, state=json.loads(consumer.checkpoint(state))))

    def forecast(self, state, elapsed, delay=0):
        if self.gate is None:
            value = self.model.forecast(state, elapsed, delay).probability_plus
            return Prediction(value, value, value, (value,), (1.,))
        proposal = self.gate.forecast(state, elapsed, delay)
        parent = proposal.component_probabilities[0]
        safe = self.safety.safe_binary_blend(parent, proposal.probability_plus)
        return Prediction(safe, parent, proposal.probability_plus,
                          proposal.component_probabilities, proposal.context_probabilities)


def cold_replay(store):
    snapshot, raw = store.read_active()
    item, cells, gate = validate_bundle(raw, store.protocol)
    _, _, safety, owner_module, rounding = modules()
    admission = rounding.require_rounding(document(regular_bytes(FROZEN / "QUALITY_PROTOCOL.json")))
    view = BundleView(raw, cells[0], gate, safety)
    runtime_id = digest(canonical(dict(schema="hepta.safe-composite-owner-runtime.v1",
                                      source_pins=item["source_pins"])))

    class ExactBundleLoader:
        @staticmethod
        def loads(value):
            if type(value) is not bytes or value != raw:
                raise ValueError("only this exact immutable bundle is admitted")
            return view

    facade = SimpleNamespace(RUNTIME_ID=runtime_id, Model=ExactBundleLoader)
    binding = owner_module.ContextBinding("explicit-research-context", digest(raw), view.identity,
                                           runtime_id, snapshot["revision"] + 1)
    owner = owner_module.PhaseContextOwner(facade, snapshot["store_id"], [(binding, raw)])
    histories = json.loads(regular_bytes(FROZEN / "HISTORIES.json"))
    store.assert_current(snapshot)
    outputs, last_token = [], None
    try:
        for row in histories:
            if set(row) != {"replay_id", "observations", "pending", "delay"}:
                raise ValueError("only frozen label-free ordinary histories are admitted")
            token = owner.open_stream(binding.context_id, row["replay_id"],
                                      expected_artifact_sha256=binding.artifact_sha256,
                                      epoch=binding.initial_epoch)
            for index, (observed, sensor, elapsed) in enumerate(row["observations"]):
                token = owner.observe(token, observed, sensor, elapsed,
                                      operation_id="event-" + str(index)).token
            value = owner.forecast(token, row["pending"], row["delay"])
            outputs.append(dict(replay_id=row["replay_id"], **asdict(value)))
            last_token = asdict(token)
        store.assert_current(snapshot)
    except BaseException as exc:
        exc.model_call_counts = owner.call_counts()
        exc.active_bundle_kind = item["kind"]
        raise
    owner_counts = owner.call_counts()
    width = len(cells)
    return dict(schema="hepta.composite-store.cold-replay.v1", pid=os.getpid(), parent_pid=os.getppid(),
                mode=snapshot["mode"], snapshot=snapshot, bundle_kind=item["kind"], bundle_id=digest(raw),
                cell_artifact_sha256=[entry["artifact_sha256"] for entry in item["ordered_cells"]],
                stored_f32_count=item["stored_f32_count"], runtime_id=runtime_id, rounding_admission=admission,
                counts=dict(episodes=len(histories), actual_model_initial=width * owner_counts["initial"],
                            actual_model_observe=width * owner_counts["observe_attempts"],
                            actual_model_forecast=width * owner_counts["forecast_attempts"],
                            safety_calls=len(histories) if gate is not None else 0),
                owner_counts=owner_counts, outputs=outputs, last_token=last_token,
                histories_sha256=store.protocol["frozen_inputs"]["frozen_v1/HISTORIES.json"],
                labels_read=False, new_independent_samples=0, checkpoint_imported=False,
                source_or_law_used_for_routing=False, production_model_modified=False,
                token_model_id_semantics="explicit bundle identity, not one edited F32 model identity")
