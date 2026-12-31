"""Fit one untied EOS row on healthy replies and audit token prefixes (§6.2)."""

import argparse
from collections import defaultdict
from copy import deepcopy
import math
from pathlib import Path
from statistics import fmean

if not __package__:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from theory.verify_envelopes import prefix_related
from wsp_bench.common import chat_ids, load_model, read_rows, report, save_checkpoint


def fit_ridge(keys, targets, penalty=1., weights=None):
    """FP64 dual ridge v = Kᵀ(KKᵀ + λI)⁻¹d, using a small Cholesky factor.

    This implementation also runs without numerical packages. Weights multiply
    squared errors, so both the keys and targets receive the square root.
    """
    if not math.isfinite(penalty) or penalty <= 0 or not len(keys) or len(keys) != len(targets):
        raise ValueError("Expected paired keys and targets and positive penalty")
    n, d = len(keys), len(keys[0])
    if not d or any(len(k) != d for k in keys):
        raise ValueError("Ragged or empty hidden states")
    scales = [math.sqrt(w) for w in weights] if weights is not None else [1.] * n
    x = [[float(a) * w for a in row] for row, w in zip(keys, scales, strict=True)]
    rhs = [float(t) * w for t, w in zip(targets, scales)]

    def dot(a, b):
        return math.fsum(i * j for i, j in zip(a, b, strict=True))

    lower = []
    for i in range(n):
        row = []
        for j in range(i):
            row.append((dot(x[i], x[j]) - dot(row, lower[j][:j])) / lower[j][j])
        diagonal = math.sqrt(dot(x[i], x[i]) + penalty - dot(row, row))
        rhs[i] = (rhs[i] - dot(row, rhs[:i])) / diagonal
        lower.append(row + [diagonal])
    for i in reversed(range(n)):
        rhs[i] = (rhs[i] - math.fsum(lower[j][i] * rhs[j] for j in range(i+1, n))) / lower[i][i]
    return [dot(col, rhs) for col in zip(*x)]


def fit_eos_row(earlier, final, gaps, penalty=1., scale=1.1):
    """Use nine zero-change constraints per reply and double weight at the answer."""
    keys, targets, weights = [], [], []
    for previous, last, gap in zip(earlier, final, gaps, strict=True):
        if len(previous) != 9:
            raise ValueError("Nine earlier positions are required per reply")
        keys.extend([*previous, last])
        targets.extend([0.] * 9 + [float(gap) + 1.])
        weights.extend([1.] * 9 + [2.])
    return [scale * a for a in fit_ridge(keys, targets, penalty, weights)]


def greedy_path(states, head, eos, update=None):
    """Synthetic greedy decoder on a fixed EOS-free trajectory for checking Theorem A."""
    tokens = []
    for state in states:
        logits = [math.fsum(a*b for a, b in zip(row, state, strict=True)) for row in head]
        if update is not None:
            logits[eos] += math.fsum(a*b for a, b in zip(update, state, strict=True))
        token = max(range(len(logits)), key=logits.__getitem__)
        if token == eos:
            break
        tokens.append(token)
    return tokens


def _pooled(records, eos):
    unique = [r for r in records if r["bad_correct"] and not r["good_correct"]]
    kept = sum(bool(r["edited_correct"]) for r in unique)
    related = [prefix_related(r["bad_tokens"], r["edited_tokens"], eos) for r in records]
    result = {"n": len(records), "prefix_rate": fmean(related), "unique": len(unique),
              "kept": kept, "retention": kept / len(unique) if unique else None,
              "accuracy": fmean(r["edited_correct"] for r in records)}
    if all("restart" in r for r in records):
        result["restart_rate"] = fmean(r["restart"] for r in records)
    return result


def retention(records, eos=None):
    """Return pooled counts and, for labelled runs, equal-weight seed means."""
    result = _pooled(records, eos)
    if any("seed" in r for r in records):
        groups = defaultdict(list)
        for row in records:
            if "seed" not in row:
                raise ValueError("Provide seed IDs for all records or for none")
            groups[row["seed"]].append(row)
        per_seed = {key: _pooled(rows, eos) for key, rows in groups.items()}
        result["by_seed"] = per_seed
        result["seed_mean"] = {
            key: fmean(row[key] for row in per_seed.values())
            for key in ("retention", "accuracy", "prefix_rate", "restart_rate")
            if all(row.get(key) is not None for row in per_seed.values())
        }
    return result


def collect_fit(model, tok, rows, eos, penalty, scale):
    """Teacher-force GOOD reply tokens through BAD, ending before the EOS token."""
    import torch

    earlier, final, gaps = [], [], []
    for row in rows:
        context = row.get("prompt_ids") or chat_ids(tok, row["prompt"])
        reply = row.get("reply_ids") or tok.encode(row["reply"], add_special_tokens=False)
        if reply and reply[-1] == eos:
            reply = reply[:-1]
        if not reply or eos in reply:
            raise ValueError("Expected one nonempty healthy reply without internal EOS")
        x = torch.tensor([context + reply], device=model.device)
        h = model.model(x, use_cache=False).last_hidden_state[0]
        ix = torch.linspace(len(context)-1, len(h)-2, 9, device=h.device).round().long()
        logits = model.lm_head(h[-1]).float()
        earlier.append(h[ix].double().tolist())
        final.append(h[-1].double().tolist())
        gaps.append((logits.max() - logits[eos]).item())
    return fit_eos_row(earlier, final, gaps, penalty, scale)


def apply_patch(model, eos, update):
    """Clone the output projection before writing so the input embedding stays fixed."""
    import torch

    head = model.get_output_embeddings()
    if head.weight.data_ptr() == model.get_input_embeddings().weight.data_ptr():
        model.set_output_embeddings(deepcopy(head))
    model.config.tie_word_embeddings = False
    row = model.get_output_embeddings().weight[eos]
    v = torch.as_tensor(update, device=row.device, dtype=torch.float64)
    if v.shape != row.shape or not torch.isfinite(v).all():
        raise ValueError("Invalid EOS update")
    with torch.no_grad():
        row.copy_((row.double() + v).to(row.dtype))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model-path", type=Path, default=Path("models/bad"))
    ap.add_argument("--data-path", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, default=Path("outputs/eos"))
    ap.add_argument("--evaluate", action="store_true", help="Score paired token and correctness records")
    ap.add_argument("--eos-id", type=int, help="End-of-turn row, defaults to tokenizer EOS")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--penalty", type=float, default=1.)
    ap.add_argument("--scale", type=float, default=1.1)
    ap.add_argument("--replies", type=int, default=13)
    args = ap.parse_args()
    rows = read_rows(args.data_path)
    if args.evaluate:
        report(retention(rows, args.eos_id))
        return
    if len(rows) < args.replies or args.replies <= 0:
        ap.error("Insufficient healthy replies for the requested fit")
    import torch

    tok, model = load_model(args.model_path, args.device, "bfloat16")
    eos = tok.eos_token_id if args.eos_id is None else args.eos_id
    with torch.no_grad():
        update = collect_fit(model, tok, rows[:args.replies], eos, args.penalty, args.scale)
        apply_patch(model, eos, update)
        save_checkpoint(model, args.model_path, args.output_dir, untie=True)
    report({"row": eos, "parameters": len(update), "fit_replies": args.replies})


if __name__ == "__main__":
    main()
