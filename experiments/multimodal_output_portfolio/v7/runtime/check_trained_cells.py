"""On-host replay of both frozen Process checkpoints. Only aggregates leave stdout."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prefix_train import configure, first, reveal
from portfolio import fit_portfolio, late_masks, read_pair, route, top, visible
from joint import Budget
import numpy as np
import torch

OUT = 4880
BLOCK = 32 + 2 * OUT


def peak(x):
    return float(x.abs().max())


def pack(m):
    # Compensate x_audio/2 and reduce all partial projection amplitudes by 4.
    w = m.encode[0].weight.clone() / 4
    w[:, 4:1028] *= 2
    pieces = [w, m.encode[0].bias / 4, m.encode[1].weight, m.encode[1].bias]
    for layer in (m.sense, m.drift, m.content):
        pieces.extend((layer.weight, layer.bias))
    pieces.extend(layer.weight / 4 for layer in m.heads)
    pieces.extend(layer.bias / 4 for layer in m.heads)
    pieces.extend((m.route.weight, m.route.bias, m.temp))
    payload = torch.cat([p.flatten() for p in pieces])
    if payload.numel() != 321654 or not peak(payload) <= 8:
        raise ValueError("invalid parameter profile")
    return payload.numpy().astype("<f8").tobytes()


def replay(binary, m, x):
    f, im, early, *late = x
    selected = int(bool(late))
    # The prefix job supplies the early law twice. It cannot read late input.
    p = late[0] if late else early
    s, quota = m.init(f, early)
    ref = m.emit(s, im, p, selected)
    latent = m.step(*s, p)[0]
    peaks = [peak(head(latent)) for head in m.heads]
    pre = m.encode[0](f)
    raw = [peak(f[:, a:b] @ m.encode[0].weight[:, a:b].T +
                (0 if a else m.encode[0].bias))
           for a, b in [(0, 4), (4, 1028), (1028, 1796), (1796, 4868)]]
    data = torch.column_stack((f, early, p))
    data[:, 4:1028] /= 2
    if not peak(data) <= 8 or max(raw) >= 32:
        raise ValueError("scale envelope exceeded")
    inputs = pack(m)
    records = []
    for block in data.split(32):
        payload = inputs + block.numpy().astype("<f8").tobytes()
        response = subprocess.run([binary, "--quarter-affine"], input=payload,
                                  capture_output=True, timeout=30)
        if response.returncode:
            raise RuntimeError("native replay rejected trained input " + response.stderr.decode()[:128])
        records.append(np.frombuffer(response.stdout, "<f8").reshape(32, 98 + 2 * BLOCK))
    rows = torch.from_numpy(np.concatenate(records))
    k = 98 + selected * BLOCK + 32 + OUT
    pred = tuple(a.reshape_as(b) for a, b in zip(
        rows[:, k:k+OUT].split([16, 1024, 768, 3072], dim=1), ref, strict=True))
    errors = [peak(a - b) for a, b in zip(pred, ref, strict=True)]
    if not torch.isfinite(rows).all() or max(errors) > 1e-4:
        raise ArithmeticError("decoder tolerance exceeded")
    return pred, rows[:, 64:96], {
        "rows": len(f),
        "input_max_abs": peak(f), "max_partial_before_rescaling": max(raw),
        "max_partial_after_rescaling": max(raw) / 4,
        "max_raw_heads_before_rescaling": peaks,
        "stem_max_error": peak(rows[:, :32] - pre),
        "latent_max_error": peak(rows[:, 64:96] - s[0]),
        "quota_max_error": peak(rows[:, 97] - quota),
        "decoder_max_error": errors,
        "text_choice_changes": int((pred[0].argmax(1) != ref[0].argmax(1)).sum()),
    }, ref


@torch.no_grad()
def check(root, prefix, binary, seed):
    configure()
    pair = read_pair(root, prefix, seed)
    _, post = fit_portfolio(root, prefix, pair)
    report = {"seed": seed, "torch": str(torch.__version__), "splits": {}}
    for split in ("evaluation", "external", "replica"):
        x = first(root, prefix, split)
        a, state, early, ref_a = replay(binary, pair[0], x)
        f, _, e = x
        h = visible(f, e)
        # Evaluate the frozen learned controller using the Rust hidden state.
        pp = pair[2]
        feat = torch.column_stack((h[:, 1:3], h[:, 0], state))
        logits = ((feat - pp["center"]) / pp["scale"]) @ pp["theta"]
        prob = Budget.apply(6 * torch.tanh(logits / 6))
        reference = route(pair[0], pp, f, e)
        buy = top(prob)
        # Both potential outcomes are compared offline, after the decision.
        b, _, late, ref_b = replay(binary, pair[1], reveal(root, split, range(len(f))))
        delta = late_masks(h, a, b, post) != late_masks(h, ref_a, ref_b, post)
        report["splits"][split] = {
            "prefix": early, "late": late,
            "policy_probability_max_error": peak(prob - reference),
            "purchase_changes": int((buy != top(reference)).sum()),
            "purchased_count": int(buy.sum()),
            "mask_changes": int(delta.sum()),
            "purchased_mask_changes": int(delta[buy.bool()].sum()),
        }
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required for upstream packet checks")
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--seed", type=int, default=19931)
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.prefix, args.binary.resolve(), args.seed),
                     allow_nan=False, sort_keys=True, indent=2))
