"""Train the source models only. The analytic editor receives observations, never these files."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
import torch

SEEDS = (11, 37, 83, 127, 211)


def split():
    x, y = load_digits(return_X_y=True)
    a, b, c, d = train_test_split(x, y, test_size=450, stratify=y, random_state=606)
    return (
        torch.from_numpy(a.reshape(-1, 8, 8) / 16),
        torch.from_numpy(b.reshape(-1, 8, 8) / 16),
        torch.from_numpy(c),
        torch.from_numpy(d),
    )


def train(root):
    import chart_device as m

    torch.set_num_threads(1)
    X, E, y, z = split()
    result = []
    for seed in SEEDS:
        torch.manual_seed(seed)
        start = time.perf_counter()
        net = m.Learnable(8).double()
        opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
        g = torch.Generator().manual_seed(seed + 333)
        for _ in range(12):
            for j in torch.randperm(len(y), generator=g).split(128):
                opt.zero_grad(set_to_none=True)
                loss = torch.nn.functional.cross_entropy(net(X[j]), y[j])
                if not loss.isfinite():
                    raise ArithmeticError("divergence")
                loss.backward()
                opt.step()
        elapsed = time.perf_counter() - start
        net.eval()
        with torch.no_grad():
            pred = net(E).argmax(1)
        theta = {k: v.detach().contiguous() for k, v in net.named_parameters()}
        torch.save(theta, root / f"source_{seed}.pt")
        h = sha256(b"".join(v.numpy().tobytes() for k, v in sorted(theta.items()))).hexdigest()
        r = dict(
            seed=seed,
            n=sum(a.numel() for a in theta.values()),
            fit=elapsed,
            weight_hash=h,
            correct=int((pred == z).sum()),
            prediction=sha256(pred.byte().numpy().tobytes()).hexdigest(),
        )
        result.append(r)
        print(r, flush=True)
    d = dict(
        device="cpu",
        torch=str(torch.__version__),
        dtype="double",
        chart=sha256(Path(m.__file__).read_bytes()).hexdigest(),
        results=result,
    )
    (root / "teachers.json").write_text(
        json.dumps(d, allow_nan=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    args.root.mkdir(parents=True, exist_ok=True)
    train(args.root)
