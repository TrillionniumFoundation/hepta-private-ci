"""Read-only numerical audit of the already frozen shared HCSN readout.

No fitting, label access, held split, checkpoint replacement, or adoption occurs.
The real-number identity is not a promise of bitwise floating-point identity.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
import time

sys.dont_write_bytecode = True


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def metric_scores(x, text, metric, eps):
    # Match F.normalize's *separate* norm floors, including exact zero rows.
    xm, tm = x @ metric, text @ metric
    xnorm = ((xm * x).sum(dim=1).clamp_min(0)).sqrt().clamp_min(eps)
    tnorm = ((tm * text).sum(dim=1).clamp_min(0)).sqrt().clamp_min(eps)
    return 12 * ((xm @ text.T) / xnorm[:, None] / tnorm[None, :])


def metric_direction(x, text, metric, direction):
    """Exact directional Jacobian only where both norms exceed epsilon."""
    xm, tm = x @ metric, text @ metric
    xd, td = x @ direction, text @ direction
    qx, qt = (xm * x).sum(1), (tm * text).sum(1)
    norm_product = qx.sqrt()[:, None] * qt.sqrt()[None, :]
    cosine = (xm @ text.T) / norm_product
    return 12 * (
        (xd @ text.T) / norm_product
        - 0.5 * cosine * ((xd * x).sum(1) / qx)[:, None]
        - 0.5 * cosine * ((td * text).sum(1) / qt)[None, :]
    )


def comparison(actual, expected):
    delta = (actual.double() - expected.double()).abs()
    return {
        "shape": list(actual.shape),
        "max_abs_error": float(delta.max()),
        "rms_error": float(delta.square().mean().sqrt()),
        "argmax_disagreements": int((actual.argmax(1) != expected.argmax(1)).sum()),
        "bitwise_equal_elements": int((actual == expected).sum()),
        "elements": actual.numel(),
    }


def synthetic_boundaries(core, eps):
    generator = torch.Generator(device="cpu").manual_seed(481716)
    w = torch.randn(5, 9, generator=generator, dtype=torch.float64)
    metric = w @ w.T
    x = torch.randn(13, 5, generator=generator, dtype=torch.float64)
    text = torch.randn(7, 5, generator=generator, dtype=torch.float64)
    direction = torch.randn(5, 5, generator=generator, dtype=torch.float64)
    direction = (direction + direction.T) / 2
    analytic = metric_direction(x, text, metric, direction)
    derivatives = []
    for step in (1e-4, 1e-5, 1e-6):
        plus = metric_scores(x, text, metric + step * direction, eps)
        minus = metric_scores(x, text, metric - step * direction, eps)
        finite = (plus - minus) / (2 * step)
        row = comparison(analytic, finite)
        row["step"] = step
        row["relative_frobenius_error"] = float(
            (analytic - finite).norm() / analytic.norm()
        )
        derivatives.append(row)
    assert min(row["relative_frobenius_error"] for row in derivatives) < 1e-8

    zero_x = torch.zeros(3, 5, dtype=torch.float64)
    zero_text = torch.cat((text, torch.zeros(1, 5, dtype=torch.float64)))
    exact_zero = comparison(
        metric_scores(zero_x, zero_text, metric, eps),
        core.projected(zero_x, zero_text, w),
    )
    assert exact_zero["max_abs_error"] == 0

    # The positive-scale symmetry explicitly excludes the epsilon-clipped region.
    identity = torch.eye(2, dtype=torch.float64)
    tiny = torch.tensor([[eps / 10, 0.0]], dtype=torch.float64)
    scaled_before = core.projected(tiny, identity, identity)
    scaled_after = core.projected(tiny, identity, identity * 2)
    clipped_scale = {
        "before": scaled_before.tolist(),
        "after": scaled_after.tolist(),
        "invariant": bool(torch.equal(scaled_before, scaled_after)),
    }
    assert not clipped_scale["invariant"]

    # A rank-deficient near-null direction exposes cancellation in a Gram formula.
    # It is retained as a counterexample to unconditional numerical substitution.
    rank_two = torch.randn(5, 2, generator=generator, dtype=torch.float64)
    rank_two = rank_two @ torch.randn(2, 9, generator=generator, dtype=torch.float64)
    left, _, _ = torch.linalg.svd(rank_two, full_matrices=True)
    near_null = left[:, -1].reshape(1, -1)
    null_native = core.projected(near_null, text, rank_two)
    null_metric = metric_scores(near_null, text, rank_two @ rank_two.T, eps)
    return {
        "fixture_scope": "Synthetic numerical controls only; not model quality evaluation",
        "directional_derivative": derivatives,
        "zero_norm": exact_zero,
        "epsilon_breaks_positive_scale_symmetry": clipped_scale,
        "rank_deficient_near_null": comparison(null_metric, null_native),
        "rank_deficient_native_output_norm": float((near_null @ rank_two).norm()),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    launch = time.perf_counter()
    if sha(args.protocol) != args.protocol_sha256:
        raise ValueError("protocol identity")
    protocol = json.loads(args.protocol.read_text())
    if sha(__file__) != protocol["runner_sha256"]:
        raise ValueError("runner identity")
    args.out.mkdir(mode=0o700, exist_ok=False)
    write_json(
        args.out / "STARTED.json",
        {
            "pid": os.getpid(),
            "protocol_sha256": args.protocol_sha256,
            "runner_sha256": protocol["runner_sha256"],
            "training_executed": False,
            "held_read": False,
            "checkpoint_modified": False,
        },
    )
    result = {
        "schema": "hepta.shared-head-metric-numerical-audit.v1",
        "completed": False,
    }
    try:
        global torch
        import numpy as np
        import torch

        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_default_device("cpu")
        torch.set_grad_enabled(False)
        source = Path(protocol["native_readout"]["path"])
        if sha(source) != protocol["native_readout"]["sha256"]:
            raise ValueError("native readout changed")
        spec = importlib.util.spec_from_file_location(
            "metric_probe_original_readout", source
        )
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        result["runtime"] = {
            "executable": sys.executable,
            "python": sys.version,
            "numpy": np.__version__,
            "torch": torch.__version__,
            "platform": platform.platform(),
            "threads": torch.get_num_threads(),
            "interop_threads": torch.get_num_interop_threads(),
            "device": "cpu",
            "grad_enabled": torch.is_grad_enabled(),
        }
        result["scope"] = protocol["scope"]
        result["protocol_sha256"] = args.protocol_sha256
        result["runner_sha256"] = protocol["runner_sha256"]
        result["native_readout"] = protocol["native_readout"]
        result["basis_results"] = {}
        eps = protocol["normalizer_eps"]
        for seed, entry in protocol["basis"].items():
            path = Path(entry["path"])
            if sha(path) != entry["sha256"]:
                raise ValueError((seed, "basis identity"))
            with np.load(path, allow_pickle=False) as archive:
                # Labels and held data are deliberately not selected or loaded.
                arrays = {
                    key: archive[key].copy() for key in ("train", "dev", "text", "W0")
                }
            assert arrays["train"].shape == (4984, 96)
            assert arrays["dev"].shape == (1147, 96)
            assert arrays["text"].shape == (72, 96)
            assert arrays["W0"].shape == (96, 256)
            text = torch.from_numpy(arrays["text"])
            original = torch.from_numpy(arrays["W0"])
            assert original.dtype == torch.float32 and text.dtype == torch.float32
            w64 = original.double()
            metric = w64 @ w64.T
            _, triangular = torch.linalg.qr(w64.T, mode="reduced")
            compact64 = triangular.T.contiguous()
            compact32 = compact64.float()
            eigenvalues = torch.linalg.eigvalsh(metric)
            entry_result = {
                "input": entry,
                "original_shape": [96, 256],
                "metric_shape": [96, 96],
                "symmetric_parameters": 4656,
                "metric_eigenvalue_min": float(eigenvalues.min()),
                "metric_eigenvalue_max": float(eigenvalues.max()),
                "splits": {},
                "factor_gram_max_abs_error": float(
                    (compact64 @ compact64.T - metric).abs().max()
                ),
            }
            text_norms = (text.double() @ w64).norm(dim=1)
            entry_result["text_native_norm_min"] = float(text_norms.min())
            entry_result["text_native_norm_at_or_below_epsilon"] = int(
                (text_norms <= eps).sum()
            )
            for split in ("train", "dev"):
                x = torch.from_numpy(arrays[split])
                assert x.dtype == torch.float32
                original32 = core.projected(x, text, original)
                direct64 = core.projected(x.double(), text.double(), w64)
                metric64 = metric_scores(x.double(), text.double(), metric, eps)
                qr64 = core.projected(x.double(), text.double(), compact64)
                qr32 = core.projected(x, text, compact32)
                comparisons = {
                    "gram64_vs_direct64": comparison(metric64, direct64),
                    "qr64_vs_direct64": comparison(qr64, direct64),
                    "gram64_vs_original32": comparison(metric64, original32),
                    "compact_qr32_vs_original32": comparison(qr32, original32),
                }
                row_norms = (x.double() @ w64).norm(dim=1)
                comparisons["native_norm_min"] = float(row_norms.min())
                comparisons["native_norm_at_or_below_epsilon"] = int(
                    (row_norms <= eps).sum()
                )
                assert comparisons["gram64_vs_direct64"]["max_abs_error"] < 1e-10
                assert comparisons["qr64_vs_direct64"]["max_abs_error"] < 1e-10
                entry_result["splits"][split] = comparisons
            if sha(path) != entry["sha256"]:
                raise ValueError((seed, "basis changed during read-only audit"))
            result["basis_results"][seed] = entry_result
            print(
                json.dumps({"seed": seed, "completed_splits": ["train", "dev"]}),
                flush=True,
            )
        result["boundaries"] = synthetic_boundaries(core, eps)
        if sha(source) != protocol["native_readout"]["sha256"]:
            raise ValueError("native source changed during audit")
        result.update(
            completed=True,
            training_executed=False,
            held_read=False,
            labels_used=False,
            full_native_encoder_executed=False,
            checkpoint_modified=False,
            adoption_authorized=False,
            same_quality_speedup_established=False,
            replaces_general_bp=False,
            unconditional_floating_point_substitution_qualified=False,
        )
    except BaseException as error:
        result["error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        result["wall_seconds_including_import_and_input_checks"] = (
            time.perf_counter() - launch
        )
        write_json(args.out / "RESULT.json", result)
    print(
        json.dumps({"completed": True, "result": str(args.out / "RESULT.json")}),
        flush=True,
    )


if __name__ == "__main__":
    main()
