"""Fixed source-only runtime adapter for the combined DAG/paired invocation."""
from pathlib import Path
import source_loader
import carry_reference
import vectorized
import neural_media_model
import measurement_inputs

INPUT_NAME = "carry_mlp_train_inputs.private.zip"
INPUT_BYTES = 169517


def make_runtime(stage, mode, input_paths):
    stage = Path(stage)
    reference = source_loader.load_reference(stage / "core/reference")
    carry_engine = carry_reference.CarryReference(reference)
    if mode == "dag-checks":
        if input_paths is not None:
            raise ValueError("DAG connection checks do not receive the training bundle")
        return {"carry_engine": carry_engine}
    if mode != "paired-measurement":
        raise ValueError("Only the two frozen combined stages are admitted")
    if set(input_paths) != {INPUT_NAME, "manifest.json"}:
        raise ValueError("Exactly the selected train-only input bundle is required")
    with Path(input_paths[INPUT_NAME]).open("rb") as stream:
        raw = stream.read(INPUT_BYTES + 1)
    if len(raw) != INPUT_BYTES:
        raise ValueError("Exact bounded training bundle length required")
    bundle = measurement_inputs.read_inputs(raw)
    vector_engine = vectorized.VectorizedPhaseBridge(reference)
    return {"bundle": bundle, "neural_module": neural_media_model,
            "vector_engine": vector_engine, "carry_engine": carry_engine}
