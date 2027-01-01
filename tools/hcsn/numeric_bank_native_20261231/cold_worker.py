"""Rebuild the same native image in a new process and continue exact weights/state."""
import argparse
import json
from pathlib import Path

from ..regime_belief_native_20261231.native_regime import NativeRegime
from .binding import BoundNumericBank, digest, runtime_identity
from .qualify import MAIN_NAME, retain_build, retained_buffers, save
from .reference import reference_step


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    expected_runtime = json.loads((args.output/"RUNTIME.json").read_text())["runtime_id"]
    with NativeRegime(args.hepta_root, args.work) as native:
        actual_runtime, _ = runtime_identity(native)
        if actual_runtime != expected_runtime:
            raise RuntimeError("cold native image/runtime identity mismatch; no relabeling")
        bound = BoundNumericBank((args.output/MAIN_NAME).read_bytes(), actual_runtime)
        state = bound.restore((args.output/(MAIN_NAME+".state.json")).read_bytes())
        status, expected = reference_step(bound.config, state.payload, 1)
        result, receipt = bound.step(native, 1, state)
        if status or result.payload != expected:
            raise AssertionError("cold native step differs from independent rational oracle")
        checkpoint = bound.checkpoint(result)
        (args.output/"cold.final.state.json").write_bytes(checkpoint)
        report = dict(status="passed", runtime_id=actual_runtime, model_id=bound.model_id,
            weights_id=bound.weights_id, config_id=bound.config_id,
            before_state_sha256=digest(state.payload), after_state_sha256=digest(result.payload),
            owned_native_calls=len(native.calls), native_image=native.receipt["native_image"],
            native_receipt=receipt, checkpoint_sha256=digest(checkpoint))
        save(args.output/"COLD_BUFFER_PAYLOADS.json", retained_buffers(native))
    retain_build(args.work, args.output/"native_cold")
    save(args.output/"COLD_RESULT.json", report)
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
