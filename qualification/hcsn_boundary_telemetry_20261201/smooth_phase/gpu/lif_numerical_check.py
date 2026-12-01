"""Post-fit LIF branch sensitivity using frozen weights, with no label access.

Do not change the original GPU run or replay gate. Arithmetic variants diagnose
rounding sensitivity; selecting one does not retroactively make replay pass.
"""

import hashlib
import json
from pathlib import Path
import platform

import numpy as np
from threadpoolctl import threadpool_limits

from replay import unpack

HERE = Path(__file__).resolve().parent
VARIANTS = (("replay32", np.float32, False, False),
            ("sigmoid_then_scale32", np.float32, True, False),
            ("add_bias_last32", np.float32, True, True),
            ("float64", np.float64, True, False))


def predict(x, weights, dtype, multiply, bias_last, force=None):
    x = x.astype(dtype)
    weights = {key: value.astype(dtype) for key, value in weights.items()}
    state = np.zeros((len(x), 24), dtype=dtype)
    total, voltage, trace = state.copy(), state.copy(), state.copy()
    hits, margins = [], []
    decay = dtype(np.exp(-0.05))
    for token_index, token in enumerate(x.transpose(1, 0, 2)):
        inp = token @ weights["input.weight"].T
        rec = state @ weights["recurrent.weight"].T
        p = (inp + rec) + weights["input.bias"] if bias_last else (inp + weights["input.bias"]) + rec
        denominator = dtype(1) + np.exp(-p)
        sigmoid_part = dtype(1.4) * (dtype(1) / denominator) if multiply else dtype(1.4) / denominator
        drive = sigmoid_part - dtype(0.2)
        current = dtype(0.5) + drive
        for substep in range(4):
            free = current + (voltage - current) * decay
            hit = free >= dtype(0.5)
            if force is not None and token_index * 4 + substep == force[0]:
                hit[force[1], force[2]] = force[3]
            margins.append(free - dtype(0.5))
            hits.append(hit)
            voltage = free * (1 - hit.astype(dtype))
            trace = trace * decay + hit.astype(dtype)
        state = (trace + dtype(2) * voltage) / dtype(3.4)
        total += state
    feature = np.concatenate((total / dtype(8), state), axis=1)
    mean = feature.mean(1, keepdims=True)
    variance = ((feature - mean) ** 2).mean(1, keepdims=True)
    feature = (feature - mean) / np.sqrt(variance + dtype(1e-5))
    logits = feature @ weights["head.weight"].T + weights["head.bias"]
    return logits, np.stack(hits), np.stack(margins)


def main():
    archive = json.loads((HERE / "result.json").read_text())
    row = next(row for row in archive["rows"] if row["seed"] == 64019 and row["arm"] == "lif_surrogate")
    weights = unpack(row["checkpoints"][-1]["parameter_state"])
    fixture = np.load(HERE / "fixture.npz", allow_pickle=False)
    x = (fixture["test_raw"].astype(np.float32).reshape(-1, 8, 2) -
         fixture["mean"].astype(np.float32)) / fixture["std"].astype(np.float32)
    gold = np.load(HERE / "predictions.npz", allow_pickle=False)["64019_lif_surrogate_128_test_logits"]
    rows = []
    base_hits = base_margins = None
    with threadpool_limits(limits=1):
        for name, dtype, multiply, bias_last in VARIANTS:
            pieces = [predict(part, weights, dtype, multiply, bias_last) for part in np.array_split(x, 7)]
            logits = np.concatenate([piece[0] for piece in pieces])
            hits = np.concatenate([piece[1] for piece in pieces], axis=1)
            margins = np.concatenate([piece[2] for piece in pieces], axis=1)
            delta = np.abs(logits - gold)
            sample_error = delta.max(1)
            record = dict(name=name, dtype=np.dtype(dtype).name,
                          max_logits_error=float(delta.max()), rms_logits_error=float(np.sqrt(np.mean(delta**2))),
                          class_disagreements=int(np.sum(logits.argmax(1) != gold.argmax(1))),
                          logits_above_original_2e_4_screen=np.flatnonzero(sample_error >= 2e-4).tolist(),
                          minimum_absolute_threshold_margin=float(np.min(np.abs(margins))),
                          exactly_zero_threshold_margins=int(np.sum(margins == 0)))
            if base_hits is None:
                base_hits, base_margins = hits, margins
            changed_examples = np.flatnonzero(np.any(hits != base_hits, axis=(0, 2)))
            first_changes = []
            for sample in changed_examples:
                positions = np.argwhere(hits[:, sample] != base_hits[:, sample])
                step, neuron = map(int, positions[0])
                first_changes.append(dict(sample=int(sample), token=step // 4, substep=step % 4,
                    neuron=neuron, baseline_margin=float(base_margins[step, sample, neuron]),
                    variant_margin=float(margins[step, sample, neuron]),
                    baseline_hit=bool(base_hits[step, sample, neuron]), variant_hit=bool(hits[step, sample, neuron])))
            record["first_branch_changes_from_replay32"] = first_changes
            closest = np.unravel_index(np.argmin(np.abs(margins)), margins.shape)
            record["closest_threshold"] = dict(step=int(closest[0]), token=int(closest[0] // 4),
                substep=int(closest[0] % 4), sample=int(closest[1]), neuron=int(closest[2]),
                signed_margin=float(margins[closest]), hit=bool(hits[closest]))
            reference_closest = np.unravel_index(np.argmin(np.abs(base_margins)), base_margins.shape)
            record["margin_at_replay32_closest_decision"] = float(margins[reference_closest])
            rows.append(record)
        closest = np.unravel_index(np.argmin(np.abs(base_margins)), base_margins.shape)
        step, sample, neuron = map(int, closest)
        forced_parts = []
        offset = 0
        for part in np.array_split(x, 7):
            force = (step, sample - offset, neuron, not bool(base_hits[closest])) if offset <= sample < offset + len(part) else None
            forced_parts.append(predict(part, weights, np.float32, False, False, force)[0])
            offset += len(part)
        forced_logits = np.concatenate(forced_parts)
        forced_delta = np.abs(forced_logits - gold)
        counterfactual = dict(description="Diagnostic only: reverse the single closest-threshold decision; not a replacement model or replay repair.",
            step=step, token=step // 4, substep=step % 4, sample=sample, neuron=neuron,
            original_margin=float(base_margins[closest]), original_hit=bool(base_hits[closest]),
            forced_hit=not bool(base_hits[closest]), max_logits_error=float(forced_delta.max()),
            affected_row_max_logits_error=float(forced_delta[sample].max()),
            class_disagreements=int(np.sum(forced_logits.argmax(1) != gold.argmax(1))))
    result = dict(seed=64019, arm="lif_surrogate", checkpoint=128, n=len(x),
                  use="Post-fit same-weight branch sensitivity only; no labels, optimization, model selection, or modified gate.",
                  inputs="FP32 normalized raw coordinates frozen, then promoted for float64 variant.",
                  variants=rows, one_branch_counterfactual=counterfactual,
                  numerical_limit="No GPU intermediate states archived; branch attribution is indirect.",
                  environment=dict(python=platform.python_version(), numpy=np.__version__),
                  source_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in (Path(__file__), HERE / "replay.py", HERE / "result.json", HERE / "predictions.npz")})
    (HERE / "lif_numerical_results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
