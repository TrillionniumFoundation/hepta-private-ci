"""Reopen best checkpoint by content digest. Check physical prices at learned activations."""

from pathlib import Path
import json
import sys
from time import perf_counter
import hashlib
import torch
from torch.nn import functional as F

from contract_sequence import Market, packet, deliver, communicate, DIGEST, HOST, ARMS
from contract_table import START, END
from contract_host import schedule, check, assess, save
from byte_net import raw, split


def probe(model, x, y):
    name = model.arm
    raw_z = model.preact(x).detach().requires_grad_(True)
    v = packet(raw_z, model.co, model.amt, name)
    result = model.head(model.body[2](communicate(v, name)))
    cls = F.cross_entropy(result.flatten(0, 1), y.flatten())
    fast_gradient = torch.autograd.grad(cls, raw_z)[0].double()
    model = model.double()
    z = model.preact(x).detach().requires_grad_(True)

    def definition(a):
        return packet(a, None, None, name, truth=True)

    def read(t):
        return model.head(model.body[2](t))

    exact = definition(z)
    analytic = communicate(exact, name)
    loss = F.cross_entropy(read(analytic).flatten(0, 1), y.flatten())
    g = torch.autograd.grad(loss, z)[0]
    with torch.no_grad():

        def physical(b):
            inp, wire = deliver(definition(b), name)
            score = read(inp)
            ce = F.cross_entropy(score.flatten(0, 1), y.flatten())
            return ce, score, inp, wire

        start = perf_counter()
        full, score, inp, wire = physical(z)
        seconds = perf_counter() - start
        delta = (result - score).abs()
        u = z.chunk(2, -1)[0]
        bounds = dict(
            min=float(u.min()),
            max=float(u.max()),
            clip_silent=int((u < START).sum()),
            clip_upper=int((u > END).sum()),
            silent=int((exact == 0).sum()),
            n=exact.numel(),
        )
        # Test both voltage and contract coordinates with independent Rademacher directions.
        gen = torch.Generator().manual_seed(1725)
        checks = []
        for index in range(2):
            direction = torch.randint(2, z.shape, generator=gen).double() * 2 - 1
            direction.chunk(2, -1)[1 - index].zero_()
            slope = float((g * direction).sum())
            eps = 2.0e-5
            numerical = float(
                (physical(z + eps * direction)[0] - physical(z - eps * direction)[0])
                / (2 * eps)
            )
            checks.append(
                dict(analytic=slope, difference=numerical, error=abs(slope - numerical))
            )
        return dict(
            prices=wire.numel(),
            min_price=float(wire.min()),
            max_price=float(wire.max()),
            physical_seconds=seconds,
            bounds=bounds,
            loss_error=abs(float(cls - full)),
            roundtrip=float((analytic - inp).abs().max()),
            velocity_error=float((v - exact).abs().max()),
            logit_error=float(delta.max()),
            top_changes=int((result.argmax(-1) != score.argmax(-1)).sum()),
            gradient_error=float((fast_gradient - g).abs().max()),
            gradient=float(g.abs().max()),
            directions=checks,
        )


def replay(text, root, dest):
    torch.set_num_threads(1)
    meta = json.loads((root / "contract_cpu.json").read_text())
    assert len(meta["records"]) == 36
    prefix = raw(text)
    second = Path(text).read_bytes()[700000:831073]
    assert hashlib.sha256(second).hexdigest() == DIGEST
    data = torch.tensor(list(second)).long()
    test = split(prefix, "cpu")[-1]
    extra = data[:-1].view(-1, 64), data[1:].view(-1, 64)
    sample = tuple(x[::256] for x in extra)
    rows = []
    for i, (row, pair) in enumerate(zip(meta["records"], schedule(HOST), strict=True)):
        check(row, *pair)
        file = root / f"{i}.pt"
        assert hashlib.sha256(file.read_bytes()).hexdigest() == row["file"]
        m = Market(row["method"])
        m.load_state_dict(
            torch.load(file, map_location="cpu", weights_only=True), strict=True
        )
        m.eval()
        repeat = assess(m, test)
        assert repeat == {k: row["test"][k] for k in repeat}
        assert assess(m, extra) == row["test"]["confirmation"]
        item = dict(
            seed=row["seed"],
            method=row["method"],
            byte_scores_equal=True,
            file=row["file"],
        )
        if row["method"] in ARMS[:5]:
            item["physical"] = probe(m, *sample)
        rows.append(item)
        save(
            dest,
            dict(
                rows=rows, stride=256, examples=len(sample[0]), tokens=sample[0].numel()
            ),
        )
        print(i, row["method"], item.get("physical", {}).get("logit_error"), flush=True)


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
