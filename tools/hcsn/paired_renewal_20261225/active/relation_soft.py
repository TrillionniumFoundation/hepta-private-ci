"""Replay continuous gates at the pre-LN state and a matched one-score intervention."""

from pathlib import Path
import sys
import json
import torch
import numpy as np
from learned_routes import read_logits, SEEDS
from relation_tokens import prepare
from relation_data import Corpus, sha
from relation_results import decode, read, check
from relation_physical import inputs
from relation_select import dataset
from vocab_model import timer, digest, Backbone
from universal_output import smooth_gate, OutputGeometry
from amplitude import closed

GATES = ["binary", "pair", "sigmoid", "margin", "softmax"]
ACTIONS = ["full", "first", "override"]


def gates(c):
    names = []
    raw = []
    hard = []
    learned = read("learned_routes.json")
    for mode in ["full", "half"]:
        item, ix, _ = prepare(c, mode)
        check(learned[mode]["files"])
        for seed in SEEDS:
            for a in read(f"learn_{mode}_{seed}.json")["records"]:
                label = f"{seed}_" + a["model"]
                names.append(mode + "_" + label)
                scores = read_logits(a, len(item["queries"]))
                raw.append(scores[ix].reshape(192, 16, 34))
                hard.append(decode(learned[mode]["arms"][label]["triggers"]))
    x = torch.tensor(np.stack(raw), dtype=torch.float64)
    top, ix = x.topk(2, dim=-1)
    target = torch.as_tensor(c.relation)[None, :, None].expand(42, 192, 16)
    diff = top[..., 0] - top[..., 1]
    pair = torch.where(ix[..., 0] == target, diff, -diff)
    val = x.gather(-1, target[..., None]).squeeze(-1)
    x.scatter_(-1, target[..., None], -torch.inf)
    gap = val - x.amax(-1)
    logodds = val - x.logsumexp(-1)
    assert (gap.sign() == pair.sign()).all() and (diff > 0).all()
    support = torch.as_tensor(c.entity)
    template = torch.as_tensor(c.template)
    signed = torch.stack([pair, gap, logodds])
    codes, back = signed.unique(return_inverse=True)
    pos, neg = (smooth_gate(t, True).clamp(0, 1) for t in (codes, -codes))
    assert (pos + neg > 0.49).all()
    fraction = (pos / (pos + neg))[back]
    rates = torch.stack(
        [(pair > 0).double(), fraction[0], pair.sigmoid(), fraction[1], fraction[2]], 1
    )
    rates = torch.where(template, 1.0, rates * support)
    assert torch.equal(rates[:, 0], torch.tensor(hard).double())
    assert torch.isfinite(rates).all() and (rates[:, :, :, 0] == 1).all()
    return (
        names,
        rates.permute(2, 0, 1, 3).contiguous(),
        dict(distinct=len(codes), reverse_gap=float((gap - pair).abs().max())),
    )


def evaluate(m, bank, hidden, base, v, y, rate, clock):
    with timer(clock, "first"):
        frac, _, info = closed(bank, hidden, y, v)
    raw = base.double()
    base_word = base.argmax(1)
    best = raw[:, y].clone()
    rivals = raw.clone()
    rivals[:, y] = -torch.inf
    rival, other = rivals.max(1)
    offset = best - rival
    logs = torch.log_softmax(raw, 1)
    probs = logs.exp()
    amount = torch.stack([rate, rate * frac])
    flat = amount.reshape(-1, 16).numpy()
    # Per state a distinct effective coefficient needs just one normalized replay.
    positions = []
    values = []
    pointers = []
    for j in range(16):
        r, idx = np.unique(
            np.r_[flat[:, j], 0.0, 1.0, float(frac[j])], return_inverse=True
        )
        pointers.append(idx + len(values))
        values.extend(r.tolist())
        positions.extend([j] * len(r))
    ix = torch.tensor(positions)
    a = torch.tensor(values, dtype=torch.float64)
    ptr = torch.tensor(np.stack(pointers, axis=1))
    slots = []
    with timer(clock, "project"):
        for q, t in zip(ix.split(64), a.split(64), strict=True):
            z = bank.update(hidden[q], v, t)
            log = m.head(m.norm(z))
            top, who = log.topk(2, dim=1)
            gap = log[:, y] - torch.where(who[:, 0] == y, top[:, 1], top[:, 0])
            kl = (probs[q] * (logs[q] - torch.log_softmax(log.double(), 1))).sum(1)
            slots.append(torch.stack((log.argmax(1).double(), gap.double(), kl), 1))
    data = torch.cat(slots)[ptr]
    zero, one, least = data[-3:]
    assert torch.equal(zero[:, 0].long(), base_word) and (zero[:, 2].abs() < 1e-9).all()
    assert (one[:, 1] >= 0.25).all() and (least[:, 1] >= 0.25).all()
    assert torch.isfinite(data).all() and (data[:, :, 2] >= -1e-10).all()
    result = data[:-3].reshape(2, *rate.shape, 3)
    with timer(clock, "override"):
        change = rate * (0.251 - offset).clamp_min(0)
        end = offset + change
        word = torch.where(end > 0, y, other)
        # In a floating tie, argmax takes the lower vocabulary index.
        word = torch.where(end == 0, other.clamp_max(y), word)
        kl = torch.log1p(probs[:, y] * torch.expm1(change)) - probs[:, y] * change
        last = torch.stack((word.double(), end, kl), -1)
    all_arms = torch.cat([result, last[None]])
    word = all_arms[..., 0].long()
    assert torch.equal(
        word[:, :, 0],
        torch.where(rate[None, :, 0].bool(), y, base_word).expand(3, -1, -1),
    )
    # Keep primary top words and margins for post-hoc paired replay.
    return dict(
        top=word.numpy().astype("<u2"),
        gap=all_arms[..., 1].numpy().astype("<f4"),
        kl=all_arms[..., 2].numpy().astype("<f4"),
        rate=rate.numpy(),
        original=base_word.numpy().astype("<u2"),
        amplitude=frac.numpy(),
        report=np.array(
            [
                len(values),
                info["jumps"],
                info["min"],
                float(one[:, 1].min()),
                float(least[:, 1].min()),
            ],
            dtype="<f8",
        ),
    )


@torch.no_grad()
def run(small, path, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    init = {}
    with timer(init, "setup"):
        c = Corpus(small, path)
        pool = dataset(path)
        m = Backbone(small)
        bank = OutputGeometry(m)
        replay = read("relation_physical.json")
        assert digest(bank.weight) == replay["model"]
    with timer(init, "pricing"):
        names, all_rates, info = gates(c)
    files = [
        "relation_soft.py",
        "relation_ids.json",
        "relation_physical.json",
        "learned_routes.json",
        "relation_physical.py",
        "universal_output.py",
        "amplitude.py",
        "vocab_model.py",
        "relation_tokens.py",
        "learned_routes.py",
        "relation_data.py",
        "abandonment.py",
        "../quotes.py",
        "RELATION_SOFT_PLAN.md",
    ]
    fixed = dict(
        sources={k: sha(k) for k in files},
        torch=str(torch.__version__),
        gates=GATES,
        actions=ACTIONS,
        models=names,
        gate_report=info,
        rates=digest(all_rates),
    )
    meta = out / "header.json"
    if meta.exists():
        assert read(meta)["fixed"] == fixed
    else:
        meta.write_text(json.dumps(dict(fixed=fixed, setup=init), allow_nan=False))
    for i, rec in enumerate(c.records):
        dest = out / f"row_{i:03d}.npz"
        if dest.exists():
            with np.load(dest, allow_pickle=False) as a:
                assert int(a["id"]) == rec[0] and np.array_equal(
                    a["rate"], all_rates[i].numpy()
                )
            continue
        _, _, y, _ = rec
        _, _, prompts = inputs(pool, rec)
        idx = (
            torch.arange(len(prompts)),
            torch.tensor([len(m.encode(p)) - 1 for p in prompts]),
        )
        state = []

        def save(module, args):
            state.append(args[0][idx].clone())

        clock = {}
        with timer(clock, "capture"):
            hook = m.norm.register_forward_pre_hook(save)
            try:
                base = m.run(prompts, last_only=True)[-1]
            finally:
                hook.remove()
            assert len(state) == 1 and torch.equal(base, m.head(m.norm(state[0])))
            assert torch.equal(base.argmax(1), torch.as_tensor(c.base[i]))
        with timer(clock, "solve"):
            v, summary = bank.solve(y)
            assert summary["feasible"] and digest(v) == replay["rows"][i]["vector"]
        row = evaluate(m, bank, state[0], base, v, y, all_rates[i], clock)
        tmp = dest.with_suffix(".tmp.npz")
        np.savez_compressed(tmp, **row, id=rec[0], times=json.dumps(clock))
        tmp.replace(dest)
        if i % 8 == 0 or i == 191:
            print(i, row["report"], clock["project"], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
