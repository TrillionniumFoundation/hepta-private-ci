"""Cold-load an exactly bound model and consume one original Event+Metadata frame."""
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def main():
    request = json.load(sys.stdin)
    root = Path(request["root"])
    raw_bindings = (root / "BINDINGS.json").read_bytes()
    if hashlib.sha256(raw_bindings).hexdigest() != request["bindings_sha256"]:
        raise ValueError("retained runtime binding changed")
    bindings = json.loads(raw_bindings)
    sys.path.insert(0, bindings["frozen_repository"])
    import numpy as np
    from tools.hcsn.stem_cell_20261229.model import Event, ROLES
    from tools.hcsn.stem_cell_20261229.native import quantize
    from native_loader import PinnedNative, sha
    from provider import direct_rule_action, parse_envelope
    from runtime import load_chain
    for name, expected in bindings["implementation_sha256"].items():
        if sha(Path(__file__).parent / name) != expected:
            raise ValueError("runtime implementation changed: " + name)
    for name, expected in bindings["frozen_source_sha256"].items():
        if sha(Path(bindings["frozen_repository"]) / "tools/hcsn/stem_cell_20261229" / name) != expected:
            raise ValueError("frozen source changed: " + name)
    backend = PinnedNative(bindings["native_artifact"], request["log_dir"], bindings["native_sha256"])
    try:
        models = load_chain(root, bindings, request["scope"], backend)
        model = models[request["stage"]]
        expected = bindings["models"][request["stage"]]
        if (model.model_id, model.schema_id, model.encoder_digest) != (
                expected["runtime_model_id"], expected["feature_schema_id"], request["encoder_digest"]):
            raise ValueError("model/schema/encoder binding mismatch")
        values = request["encoded_input"]
        if (len(values) > 32768 or not values or
                any(type(v) is not int or v < 0 or v >= 1 << 24 or v % 65536 for v in values)):
            raise ValueError("invalid raw JSON byte frame")
        frame = json.loads(bytes(v // 65536 for v in values))
        if not isinstance(frame, dict) or set(frame) != {"event", "metadata"}:
            raise ValueError("Event plus Metadata frame required")
        if set(frame["event"]) != set(Event.__dataclass_fields__):
            raise ValueError("Event fields mismatch")
        event = Event(**frame["event"])
        event.values()
        metadata, _ = parse_envelope(frame["metadata"], model.stage)
        migration = request.get("migration")
        if migration is not None:
            if request.get("state_path"):
                raise ValueError("cannot migrate over an existing target lineage")
            source = models[migration["source_stage"]]
            source_state = source.load_state(migration["state_path"],
                                            expected_digest=migration["state_content_digest"])
            state = model.migrate(source_state, source)
        elif request.get("state_path"):
            state = model.load_state(request["state_path"], expected_digest=request["state_content_digest"])
        else:
            state = model.initial_state()
        before = model.state_value(state)
        result = model.step(event, state, frame["metadata"])
        state_digest = model.save_state(result.state, request["output_state_path"])
        response = dict(ok=True, runtime_model_id=model.model_id, feature_schema_id=model.schema_id,
            encoder_generation=model.encoder_generation, encoder_digest=model.encoder_digest,
            state_content_digest=state_digest, state_file_sha256=sha(request["output_state_path"]),
            state=model.state_value(result.state), before_state=before, frame=frame,
            features_q24=quantize(result.features).tolist(),
            heads_q24=quantize(np.stack([result.heads[r] for r in ROLES])).tolist(),
            action=result.action, base_action=result.base_action,
            same_information_rule_action=direct_rule_action(result.base_action, event.budget, metadata),
            native_calls=dict(backend.native_calls))
    except Exception as error:
        response = dict(ok=False, error=type(error).__name__ + ": " + str(error),
                        native_calls=dict(backend.native_calls))
    backend.write_observations()
    print(json.dumps(response, allow_nan=False))


if __name__ == "__main__":
    main()
