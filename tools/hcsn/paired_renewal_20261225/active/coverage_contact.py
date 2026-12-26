"""Reproduce selected warm speech fits before measuring net-drive onset coverage."""

from pathlib import Path
import sys
import torch
from torch.nn import functional as F
from cold_contact import net_drive, onset
from abandonment import rate
from quotes import GAMMA, Q0
from shd_reversible import inputs, STEPS, save, SEEDS, test
from shd_stochastic import Classifier
from vocab_model import digest
from relation_results import read, check
from relation_data import sha
from soft_record import decode


@torch.no_grad()
def coverage(m, x):
    samples = []
    for v in x.split(192):
        u = m.enc(v).transpose(1, 2)
        z = GAMMA * (0.08 * u.tanh() - 0.18)
        samples.append(net_drive(z, torch.tensor(Q0)))
    h = torch.cat(samples)
    c = rate(h)
    assert h.min() > 0
    r = {}
    for tau in (0.125, 0.25, 0.5, 1.0):
        changed = h < tau
        diff = c - onset(h, tau)
        r[str(tau)] = dict(
            points=int(changed.sum()),
            utterances=int(changed.flatten(1).any(1).sum()),
            peak=float(diff.max()),
            average=float(diff.mean()),
        )
    return dict(
        net=digest(h),
        points=h.numel(),
        utterances=len(h),
        minimum=float(h.min()),
        maximum=float(h.max()),
        changes=r,
    )


def run(path, out, seed):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    assert seed in SEEDS
    log = f"counts_{seed}.json"
    d = read(log)
    check(d["fixed"]["sources"])
    prior = next(a for a in d["rows"] if a["arm"] == "ages")
    data = inputs(path)
    x, y = data[0]
    torch.manual_seed(seed)
    m = Classifier("ages")
    ix = torch.randint(
        len(y), (STEPS, 128), generator=torch.Generator().manual_seed(seed + 8511)
    )
    assert digest(ix) == prior["order"]
    opt = torch.optim.AdamW(m.parameters(), lr=0.01, weight_decay=0.01)
    for j in ix[: prior["selected"]]:
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(m(x[j]), y[j])
        loss.backward()
        opt.step()
    valid, _ = test(m, *data[1])
    ev, pred = test(m, *data[2][:2])
    assert (
        ev["hits"] == prior["test"]["hits"]
        and (pred.numpy() == decode(prior["test"]["prediction"])).all()
    )
    assert valid["hits"] == max(a["valid"]["hits"] for a in prior["trace"])
    result = {k: coverage(m, v[0]) for k, v in zip(("train", "valid", "test"), data)}
    src = {
        p: sha(p)
        for p in [
            log,
            "coverage_contact.py",
            "cold_contact.py",
            "CONTACT_PLAN.md",
            "shd_stochastic.py",
            "shd_reversible.py",
        ]
    }
    out.mkdir(exist_ok=True)
    save(
        out / f"contact_{seed}.json",
        dict(
            seed=seed,
            source=src,
            steps=prior["selected"],
            hits=ev["hits"],
            valid=valid["hits"],
            result=result,
        ),
    )
    print(
        seed,
        [(k, q["changes"]["0.25"]["points"], q["points"]) for k, q in result.items()],
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
