"""Run the fixed 1120-input direct write and independent 240-step gradient controls."""

from hashlib import sha256
from pathlib import Path
import sys, json, torch
from torch.nn import functional as F
from vocab_model import timer, digest
from hit_label import SEEDS, lookup, linear, responses, order, report, get, direct
from soft_record import encode

ARMS = ("linear", "physical", "write_bp", "sigmoid")


def stepwise(data, arm, idx, initial, co):
    (X, y), valid, test = data
    x = X.float()
    kind = "physical" if arm == "write_bp" else arm
    width = x.shape[1] + 1
    ix = order("bilingual")
    init = (
        initial.float()
        if arm == "write_bp"
        else torch.zeros((width, 20), dtype=x.dtype)
    )
    assert init.shape == (1121, 20)
    trace = []
    seconds = {}
    with timer(seconds, "train"):
        W = init.detach().clone().requires_grad_()
        opt = torch.optim.Adam([W], lr=0.001)
        for j, b in enumerate(idx):
            opt.zero_grad(set_to_none=True)
            u = linear(x[b], W)
            v = responses(u, kind, co)[:, ix.argsort()]
            loss = F.cross_entropy(4 * v, y[b])
            if j in [0, 59, 119, 179, 239]:
                trace.append(float(loss.detach()))
            loss.backward()
            opt.step()
    W = W.detach()
    with timer(seconds, "eval"):
        rows = [report(W, kind, ix, d, co) for d in (valid, test)]
    return dict(
        arm=arm,
        loss=trace,
        weight=digest(W),
        init=digest(init),
        seconds=seconds,
        valid=rows[0],
        test=rows[1],
    )


def main(path, action):
    torch.set_num_threads(1)
    paths = [
        "hit_label.py",
        "hit_train.py",
        "dual_hit.py",
        "contact_contract.py",
        "contract_table.py",
        "amount_pair.py",
        "hit_scale.py",
        "abandonment.py",
        "../quotes.py",
        "shd_reversible.py",
        "hear_search.py",
        "../clock.json",
        "vocab_model.py",
        "soft_record.py",
    ]
    profile = {}
    with timer(profile, "inputs"):
        data = get(path)
    summary = dict(
        source={p: sha256(Path(p).read_bytes()).hexdigest() for p in paths},
        input_hash=[[digest(v) for v in split] for split in data],
        cost=profile,
        torch=str(torch.__version__),
        action=action,
    )
    if action == "direct":
        initial, panel = direct(data)
        summary.update(direct=panel, initial=encode(initial.numpy()))
    else:
        ref = Path(sys.argv[3])
        from soft_record import decode

        prior = json.loads(ref.read_text())
        assert all(prior[k] == summary[k] for k in ["input_hash", "source", "torch"])
        initial = torch.from_numpy(decode(prior["initial"]).copy())
        assert prior["direct"]["rows"][0]["weight"] == digest(initial)
        with timer(profile, "coefficients"):
            co = lookup()
        seed = int(action)
        assert seed in SEEDS
        idx = torch.randint(
            len(data[0][1]),
            (240, 128),
            generator=torch.Generator().manual_seed(seed + 8511),
        )
        # Import and allocate the optimizer's one-time Python state outside all arms.
        with timer(profile, "warmup"):
            torch.optim.Adam([torch.ones(1, requires_grad=True)], lr=0.001)
        rows = [stepwise(data, k, idx, initial, co) for k in ARMS]
        summary.update(
            direct_hash=sha256(ref.read_bytes()).hexdigest(),
            stream=digest(idx),
            co=digest(co),
            records=rows,
        )
    return summary


if __name__ == "__main__":
    out = main(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(out, allow_nan=False, separators=(",", ":")))
