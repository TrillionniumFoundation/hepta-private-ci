"""Full two-event HIA numerical path with verified Q24 matrices and renewal."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from tools.hcsn.renewal_evidence_20261228 import runtime, evaluate, native_dense, native_renewal
from tools.hcsn.renewal_evidence_20261228.qualify_hia import require
if __package__:
    from . import native_fields
else:
    import native_fields


def compare(path, x, core, gemv, recurrence):
    gemv.reset()
    count, lanes = recurrence.steps, recurrence.lanes
    start = perf_counter()
    with runtime.Reader(path) as model:
        loaded = perf_counter()
        hidden, reference, end = model.forward(x)
        model.used.clear()
        before = perf_counter()
        h, outputs, terminal, extrema = core.forward(model, x, gemv, recurrence)
        elapsed = perf_counter()-before
        n = x.shape[1]
        width, layers = model.cfg.width, model.cfg.layers
        steps = recurrence.steps-count
        state_pairs = recurrence.lanes-lanes
        require(steps == layers*n and state_pairs == steps*width and len(terminal) == layers
                and gemv.once == model.manifest["counts"]["parameter_scalars"]
                and gemv.macs+gemv.rows == n*gemv.once
                and gemv.rows == n*(width*(4*layers+1)+28)
                and set(outputs) == set(runtime.FAMILIES)
                and model.used == set(model.tensors), "incomplete path")
        head_errors = {k: float(np.max(abs(outputs[k]-reference[k]))) for k in runtime.FAMILIES}
        hidden_error = float(np.max(abs(h-hidden)))
        state_error = max(float(np.max(abs(a-b))) for u,v in zip(end,terminal) for a,b in zip(u,v))
        errors = np.array(list(head_errors.values())+[hidden_error,state_error])
        require(errors.max() < 1e-4, "trajectory error")

        def decide(scores):
            allowed = x[0,:,12:16].astype(bool)
            legal = np.where(allowed, scores[0], -np.inf)
            return np.argmax(np.column_stack((np.zeros(n), legal)), axis=1)

        actions = decide(outputs["ACT"])
        require(np.array_equal(actions, decide(reference["ACT"])), "action mismatch")
        return dict(preset=model.size, manifest=model.identity, layers=layers, width=width,
                    coefficients=gemv.once, tensor_count=len(model.used),
                    verified_affine_rows=gemv.rows, weight_products=gemv.macs,
                    affine_calls=gemv.calls, verified_state_pairs=state_pairs,
                    native_calls_each_rms_channels_renewal_mix_residual=steps,
                    max_abs_drive_clock_gate=extrema.tolist(),
                    max_state_error=state_error, max_hidden_error=hidden_error,
                    head_max_errors=head_errors, action_ids=actions.tolist(),
                    preds=outputs["PRED"][0].tolist(), reference_preds=reference["PRED"][0].tolist(),
                    verified_load_seconds=loaded-start, baseline_seconds=before-loaded,
                    candidate_with_integer_checks_seconds=elapsed)


def qualify(models, sizes):
    x = evaluate.scenarios()[1][-1:, :2].copy()
    require(x.shape == (1, 2, 32), "event shape")
    with tempfile.TemporaryDirectory(prefix="hia-fields-") as tmp:
        core = native_fields.Fields(tmp)
        gemv = native_dense.NativeAffine(tmp)
        renewal = native_renewal.NativeRenewal(tmp)
        pins = {p.name: sha256(p.read_bytes()).hexdigest() for p in
                [Path(__file__)]+[Path(m.__file__) for m in
                (runtime, evaluate, native_fields, native_dense, native_renewal)]}
        return dict(scope="Two synthetic events, HIA numerical kernels. Host packing, "
                    "quantization, transfer, scheduling, integer checks and action selection.",
                    sequence="evaluate.scenarios()[1][-1:, :2]", x_sha256=sha256(x.tobytes()).hexdigest(),
                    numpy=np.__version__, sources=pins, maxima_tolerance=1e-4,
                    builds=dict(core.reports, q24_gemv=gemv.report, q24_renewal=renewal.report),
                    sizes=[compare(models / size, x, core, gemv, renewal) for size in sizes])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("sizes", nargs="+", choices=("smoke", "0.1B", "0.5B", "1B"))
    args = parser.parse_args()
    print(json.dumps(qualify(args.models, args.sizes), indent=2, allow_nan=False))
