"""Check the trained HCSN prefix-state-decoder graph on natural bytes."""
import argparse
import hashlib
import json
from pathlib import Path

import torch
from torch.nn import functional as F

from corpus import load_book
from text_models import hcsn_types


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "source-sha256", "checkpoint", "checkpoint-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--layers", type=int, required=True)
    args = parser.parse_args()
    checkpoint_sha = hashlib.sha256(Path(args.checkpoint).read_bytes()).hexdigest()
    if checkpoint_sha != args.checkpoint_sha256:
        raise ValueError("exact selected checkpoint required")
    chapters, _ = load_book(args.source, args.source_sha256)
    config_type, model_type = hcsn_types(args.repo)
    model = model_type(config_type(width=args.width, layers=args.layers, vocab_size=256, scan_mode="parallel"))
    model.load_state_dict(torch.load(args.checkpoint, weights_only=True, map_location="cpu"), strict=True)
    model.eval()
    torch.set_num_threads(2)
    raw = chapters[1][:97].tobytes()
    tokens = torch.tensor([list(raw[:-1])], dtype=torch.long)
    targets = torch.tensor([list(raw[1:])], dtype=torch.long)
    parameters = tuple(model.parameters())
    full = model(tokens)["logits"][:, 48:]
    full_loss = F.cross_entropy(full.reshape(-1, 256), targets[:, 48:].reshape(-1))
    full_grad = torch.autograd.grad(full_loss, parameters)
    prefix = model(tokens[:, :48], return_edit_cache=True)
    state = tuple(value for pair in prefix["state"] for value in pair)
    embedded = prefix["cache"]["embedding"]
    suffix = model(tokens[:, 48:], state=prefix["state"])["logits"]
    suffix_loss = F.cross_entropy(suffix.reshape(-1, 256), targets[:, 48:].reshape(-1))
    grads = torch.autograd.grad(suffix_loss, (embedded,) + state + parameters)
    split_grad = grads[1 + len(state):]
    max_error = max(float((a - b).abs().max()) for a, b in zip(full_grad, split_grad))
    error_norm = sum(float((a - b).double().square().sum()) for a, b in zip(full_grad, split_grad)) ** .5
    reference_norm = sum(float(value.double().square().sum()) for value in full_grad) ** .5
    relative_error = error_norm / max(reference_norm, 1e-12)
    prefix_squared = float(grads[0].double().square().sum())
    state_squared = [float(value.double().square().sum()) for value in grads[1:1 + len(state)]]
    finite = all(bool(torch.isfinite(value).all()) for value in tuple(full_grad) + tuple(grads))
    logit_error = float((full - suffix).abs().max())
    passed = finite and prefix_squared > 0 and all(v > 0 for v in state_squared) and max_error <= 2e-4 and relative_error <= 1e-3 and logit_error <= 2e-4
    result = dict(schema="hepta.natural-text-prefix-graph.v1", passed=passed,
        checkpoint_sha256=checkpoint_sha, source_sha256=args.source_sha256,
        raw_train_byte_probe_sha256=hashlib.sha256(raw).hexdigest(), probe_split="train chapter I only",
        prefix_bytes=48, suffix_target_bytes=48, all_derivatives_finite=finite,
        prefix_embedding_gradient_squared_l2=prefix_squared,
        actual_initial_state_gradient_squared_l2=state_squared,
        actual_initial_state_tensor_shapes=[list(value.shape) for value in state],
        full_vs_split_parameter_gradient_max_abs_error=max_error,
        full_vs_split_parameter_gradient_relative_l2_error=relative_error,
        full_vs_split_suffix_logit_max_abs_error=logit_error,
        full_suffix_nll_nats=float(full_loss.detach()), split_suffix_nll_nats=float(suffix_loss.detach()),
        actual_state_from_prefix_passed_to_same_model=True, state_detached=False,
        limits="Teacher-forced suffix graph only; not a free-generation policy gradient or four-modality claim.")
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(result, allow_nan=False))
    if not passed:
        raise AssertionError("actual prefix-state-decoder gradient contract failed")


if __name__ == "__main__":
    main()
