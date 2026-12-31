"""Compile the same image in a cold process and consume a prior native state."""
import argparse
import json
from pathlib import Path

from .binding import BoundRegime, digest, runtime_identity
from .native_regime import NativeRegime, integer_reference
from .qualify import retain_build, save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    name = "regime_rho_1_128.npz"
    expected = json.loads((args.output/"RUNTIME.json").read_text())["runtime_id"]
    with NativeRegime(args.hepta_root, args.work) as native:
        actual, _ = runtime_identity(native)
        if actual != expected:
            raise RuntimeError("cold rebuilt runtime differs; state relabeling forbidden")
        bound = BoundRegime((args.output/name).read_bytes(), actual)
        state = bound.restore((args.output/(name+".state.json")).read_bytes())
        code, wanted = integer_reference(bound.config, state.payload, 1)
        result, receipt = bound.step(native, 1, state)
        if code or result.payload != wanted:
            raise AssertionError("cold native continuation/reference mismatch")
        checkpoint = bound.checkpoint(result)
        (args.output/"cold.final.state.json").write_bytes(checkpoint)
        report = dict(status="passed", runtime_id=actual, model_id=bound.model_id,
            before_state_sha256=digest(state.payload), after_state_sha256=digest(result.payload),
            owned_native_calls=len(native.calls), native_image=native.receipt["native_image"],
            native_receipt=receipt, checkpoint_sha256=digest(checkpoint))
    retain_build(args.work, args.output/"native_cold")
    save(args.output/"COLD_RESULT.json", report)
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
