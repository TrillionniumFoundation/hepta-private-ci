"""Configuration-bound reload and fixed-future-byte causal prefix probes."""
import argparse
import hashlib
import json
from pathlib import Path

import torch
from torch.nn import functional as F

from corpus import load_book
from decode import continuation
from memory_profiles import load_profile_checkpoint
from text_models import hcsn_types

LAGS = (0, 16, 32, 64, 128, 256)


def memory_probe(model, chapters):
    model.eval()
    prefix_a = chapters[1][512:576].tobytes()
    prefix_b = chapters[2][512:576].tobytes()
    future = chapters[1][576:576 + max(LAGS) + 17].tobytes()
    if len(prefix_a) != 64 or len(prefix_b) != 64 or len(future) != max(LAGS)+17:
        raise AssertionError("fixed training-only probe ranges unavailable")
    first = model(torch.tensor([list(prefix_a)], dtype=torch.long), return_edit_cache=True)
    state = tuple(value for pair in first["state"] for value in pair)
    embedded = first["cache"]["embedding"]
    tokens = torch.tensor([list(future[:-1])], dtype=torch.long)
    targets = torch.tensor([list(future[1:])], dtype=torch.long)
    outputs = model(tokens, state=first["state"], return_edit_cache=True)
    with torch.no_grad():
        alternate = model(torch.tensor([list(prefix_b)], dtype=torch.long))
        other = model(tokens, state=alternate["state"], return_edit_cache=True)
    initial_delta = [max(float((a-b).abs().max()) for a, b in zip(left, right))
                     for left, right in zip(first["state"], alternate["state"])]
    records = []
    for lag in LAGS:
        logits = outputs["logits"][:, lag:lag+16]
        loss = F.cross_entropy(logits.reshape(-1, 256), targets[:, lag:lag+16].reshape(-1))
        gradients = torch.autograd.grad(loss, (embedded,) + state, retain_graph=True)
        if not all(bool(torch.isfinite(g).all()) for g in gradients):
            raise FloatingPointError("nonfinite causal prefix derivative")
        deltas = []
        for layer in range(len(first["state"])):
            if lag == 0:
                deltas.append(initial_delta[layer])
            else:
                deltas.append(max(float((outputs["cache"]["blocks"][layer][key][:, lag-1] -
                                        other["cache"]["blocks"][layer][key][:, lag-1]).abs().max())
                                  for key in ("b", "ready")))
        records.append(dict(lag_tokens=lag, suffix_target_bytes=16, suffix_nll_nats=float(loss.detach()),
            prefix_embedding_gradient_squared_l2=float(gradients[0].double().square().sum()),
            initial_state_gradient_squared_l2=[float(g.double().square().sum()) for g in gradients[1:]],
            prefix_embedding_gradient_nonzero=bool((gradients[0] != 0).any()),
            state_difference_linf_by_layer=deltas,
            logit_difference_linf=float((logits-other["logits"][:, lag:lag+16]).abs().max())))
    return dict(schema="hepta.natural-text-causal-memory-probe.v1", lags=records,
        prefix_a_sha256=hashlib.sha256(prefix_a).hexdigest(), prefix_b_sha256=hashlib.sha256(prefix_b).hexdigest(),
        common_future_sha256=hashlib.sha256(future).hexdigest(), initial_state_difference_linf_by_layer=initial_delta,
        prefix_ranges="64 bytes at offset 512 of training chapters I and II",
        common_future_range="273 bytes at offset 576 of training chapter I",
        teacher_forced_common_future=True, prefix_graph_detached=False, all_lags_retained=True,
        state_decay_is_a_measurement_not_a_pass_fail_quality_threshold=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "source-sha256", "checkpoint", "checkpoint-sha256", "config", "config-sha256", "output", "repo"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    raw_config = Path(args.config).read_bytes()
    if hashlib.sha256(raw_config).hexdigest() != args.config_sha256:
        raise ValueError("exact checkpoint configuration file required")
    output, repo = Path(args.output).resolve(), Path(args.repo).resolve()
    if output == repo or repo in output.parents:
        raise ValueError("probe and generation artifacts must stay outside repository")
    output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    chapters, manifest = load_book(args.source, args.source_sha256)
    record = json.loads(raw_config)
    model = load_profile_checkpoint(hcsn_types(repo), record, args.checkpoint, args.checkpoint_sha256)
    result = memory_probe(model, chapters)
    result.update(source_sha256=manifest["original_sha256"], checkpoint_sha256=args.checkpoint_sha256,
                  config_file_sha256=args.config_sha256, configuration_sha256=record["configuration_sha256"],
                  configuration_bound_reload=True)
    generated = continuation(model, "A quiet lantern stood beside the window", 2943, new_bytes=64)
    (output/"GENERATION_PRIVATE.json").write_text(json.dumps(generated, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")
    result["generation"] = {key:value for key,value in generated.items()
                            if key not in ("generated_hex", "generated_text_utf8_replacement")}
    (output/"MEMORY_PROBE.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(dict(configuration_bound_reload=True, lag_count=len(result["lags"]),
                         configuration_sha256=record["configuration_sha256"])))


if __name__ == "__main__":
    main()
