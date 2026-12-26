"""Rank-preserving local coding and validation-only ridge selection."""

from pathlib import Path
from hashlib import sha256
import torch, json, sys, math
from torch.nn.functional import one_hot
from hit_label import PAIRS, order, responses, linear, get, fit, exact
from hit_scale import quote, quantize
from dual_hit import DISCOUNT
from vocab_model import digest, timer
from soft_record import encode, decode

EXP = tuple(range(-14, 3, 2))
LAM = tuple(range(-12, 11, 2))
BITS = (None, 16, 24)


def slopes():
    d = 2 / 32
    s = 0.35 + 0.45 / 2
    g = math.acosh(1 + DISCOUNT * (d / s) ** 2)
    A = 16 * 1.1 * d / s**2
    B = 16 * math.tanh(16 * g) * 2 * DISCOUNT * d * d * 0.225 / (s**3 * math.sinh(g))
    with torch.enable_grad():
        z = torch.zeros(1, 2, dtype=torch.float64, requires_grad=True)
        J = torch.autograd.functional.jacobian(
            lambda x: responses(x, "physical"), z
        ).reshape(2, 2)
        assert (J - z.new_tensor([[A, B], [-A, B]])).abs().max() < 1e-10
    return A, B


def weight(idx, A, B):
    L = torch.eye(20, dtype=torch.float64)[:, idx]
    a = L[:, ::2]
    b = L[:, 1::2]
    return torch.stack([(a - b) / (2 * A), (a + b) / (2 * B)], -1).flatten(1)


def regularization(data, clock):
    (X, y), (V, t), _ = data
    with timer(clock, "spectrum"):
        x = X - X.mean(0)
        Y = one_hot(y, 20).double()
        m = Y.mean(0)
        rhs = x.T @ (Y - m) / len(x)
        G = x.T @ x / len(x)
        a, U = torch.linalg.eigh(G)
        v = U.T @ rhs
        tests = []
        for j in LAM:
            Z = U @ (v / (a[:, None] + 2.0**j))
            D = torch.cat([Z, (m - X.mean(0) @ Z)[None]])
            n = int((linear(V, D).argmax(1) == t).sum())
            tests.append((n, j, D))
        wins, j, Z = max(tests, key=lambda out: (out[0], out[1]))
    with timer(clock, "chol_check"):
        G.diagonal().add_(2.0**j)
        W = torch.cholesky_solve(rhs, torch.linalg.cholesky(G))
        H = torch.cat([W, (m - X.mean(0) @ W)[None]])
        gap = float((Z - H).abs().max())
        assert gap < 1e-9
    return H, dict(
        path=[[j, i] for i, j, _ in tests],
        winner=j,
        correct=wins,
        weight=digest(H),
        error=gap,
    )


def panel(W, batch, group, A, B):
    x, y, *sp = batch
    keep = (sp[0] == 4) | (sp[0] == 5) if sp else torch.ones_like(y, dtype=torch.bool)
    idx = order(group)
    arr = idx.argsort()
    true = linear(x, W)
    first = true.argmax(1)
    alt = linear(x, W @ weight(idx, A, B))
    assert float((alt - true @ weight(idx, A, B)).abs().max()) < 1e-10
    ref = first == y
    measures = dict(
        n=len(x),
        held=int((ref & keep).sum()),
        correct=int(ref.sum()),
        margin=float((-true.topk(2).values.diff(dim=1)).min()),
        peak=float(true.abs().max()),
        first=encode(first.numpy().astype("uint8")),
    )
    logs = {str(b): [] for b in BITS}
    for j in EXP:
        u = alt * 2.0**j
        speed = exact(u)
        silent = int((speed == 0).sum())
        h = responses(u, "physical")[:, arr]
        price = quote(h.exp())
        for b in BITS:
            p = quantize(price, b)
            top = p.argmax(1)
            q = p.topk(2).values
            change = top != first
            hit = y == top
            logs[str(b)].append(
                dict(
                    j=j,
                    silent=silent,
                    correct=int(hit.sum()),
                    held=int((hit & keep).sum()),
                    different=int(change.sum()),
                    tied=int((q[:, 0] == q[:, 1]).sum()),
                    paired=int(((arr[top] // 2 == arr[first] // 2) & change).sum()),
                    gain=int((hit & ~ref & keep).sum()),
                    loss=int((ref & ~hit & keep).sum()),
                    first=digest(top),
                )
            )
    return dict(reference=measures, results=logs)


def choose(r):
    return {
        k: min(v, key=lambda q: (q["different"], -q["j"]))["j"]
        for k, v in r["results"].items()
    }


def source():
    files = [
        "hit_order.py",
        "hit_label.py",
        "dual_hit.py",
        "contact_contract.py",
        "hit_scale.py",
        "hit_direct.json",
        "abandonment.py",
        "../quotes.py",
    ]
    return {p: sha256(Path(p).read_bytes()).hexdigest() for p in files}


@torch.no_grad()
def run(path, folder, valid=True):
    torch.set_num_threads(1)
    A, B = slopes()
    data = get(path)
    clock = {}
    raw = json.loads(Path("hit_direct.json").read_text())
    assert raw["input_hash"] == [[digest(v) for v in split] for split in data]
    if valid:
        plain, _ = fit(*data[0], torch.eye(20, dtype=torch.float64))
        assert digest(plain) == raw["direct"]["plain"]["weight"]
        alternate, reg = regularization(data, clock)
        rows = []
        with timer(clock, "validation"):
            for mode, W in [("fixed", plain), ("selected", alternate)]:
                for k in PAIRS:
                    r = panel(W, data[1], k, A, B)
                    rows.append(dict(mode=mode, group=k, valid=r, chosen=choose(r)))
        torch.save({"fixed": plain, "selected": alternate}, folder / "order.pt")
        return dict(
            source=source(),
            clock=clock,
            slopes=[A, B],
            weights=dict(fixed=digest(plain), selected=digest(alternate)),
            ridge=reg,
            models=rows,
        )
    lock = Path("hit_order_valid.json")
    earlier = json.loads(lock.read_text())
    assert earlier["source"] == source()
    stored = torch.load(folder / "order.pt", weights_only=True)
    assert {k: digest(v) for k, v in stored.items()} == earlier["weights"]
    out = []
    with timer(clock, "evaluate"):
        for r in earlier["models"]:
            assert choose(r["valid"]) == r["chosen"]
            W = stored[r["mode"]]
            check = panel(W, data[2], r["group"], A, B)
            if r["mode"] == "fixed":
                assert (
                    decode(check["reference"]["first"])
                    == decode(raw["direct"]["plain"]["test"]["first"])
                ).all()
            out.append(
                dict(mode=r["mode"], group=r["group"], chosen=r["chosen"], test=check)
            )
    return dict(
        source=source(),
        lock=sha256(lock.read_bytes()).hexdigest(),
        clock=clock,
        models=out,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] == "valid"),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
