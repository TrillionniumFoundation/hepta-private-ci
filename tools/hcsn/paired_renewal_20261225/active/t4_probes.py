"""Paired table and exact quote replay on a trained model. No task labels returned."""

import torch
from pathlib import Path
import json, hashlib, sys
import relation_net as net
from contract_table import physical, fast, pair
from abandonment import transmit, quotes_to_coordinates

PIN = "57032e7d8266a86a82f09e1eb112e78fb8cff799cf9b6f0feea41ef8ddc6a5ca"


def delta(a, b):
    return float((a.double() - b.double()).abs().max())


def record(t):
    values, indices = t.topk(2, 1)
    return dict(
        digest=net.digest(t),
        first=t.argmax(1).tolist(),
        second=indices[:, 1].tolist(),
        gap=(values[:, 0] - values[:, 1]).tolist(),
    )


def mix(v, rho):
    if not rho:
        return v
    d = 2 * net.math.pi * v
    a = net.lag(d)
    b = a + net.lag(a)
    s = (
        torch.sin(d)
        + (torch.sin(a + d) - torch.sin(a))
        + (torch.sin(b + d) - torch.sin(b))
    )
    return v + s * (rho / (6 * net.math.pi)) * v.new_tensor([1.0, -1.0])


@torch.no_grad()
def inspect(m, tokens, tables):
    a = m.cell(m.word(tokens))
    v, t = a.chunk(2, -1)
    rho = net.RHO if m.arm == "phase" else 0.0
    h, g = physical(v.double(), t.double().tanh())
    cp, cm = physical(v.cpu().double(), t.cpu().double().tanh())
    exact = torch.stack(pair(h, g), -1)
    ref = mix(exact, rho)
    bound, _ = transmit(exact, rho=rho)
    z = quotes_to_coordinates(bound)
    back = z - 0.5 * net.lag(z) + 0.5
    old = m.tables
    truth = m(tokens, True)
    result = dict(
        physical=record(truth),
        voltage=[float(v.min()), float(v.max())],
        cpu_value=delta(h.cpu(), cp),
        cpu_amount=delta(g.cpu(), cm),
        wire=delta(ref, back),
    )
    for kind, table in tables.items():
        m.tables = table
        score = m(tokens)
        x, b = fast(v, t.tanh(), *table)
        speed = torch.stack(pair(x, b), -1)
        flux = mix(speed, rho)
        change = score.argmax(1) != truth.argmax(1)
        result[kind] = dict(
            sample=record(score),
            value=delta(x, h),
            gain=delta(b, g),
            speed=delta(speed, exact),
            flux=delta(flux, ref),
            logit=delta(score, truth),
            changed=change.nonzero().flatten().tolist(),
        )
    m.tables = old
    return result


def run(payload, raw, device="cuda", short=False):
    assert (
        hashlib.sha256(payload).hexdigest() == net.INPUT
        and hashlib.sha256(raw).hexdigest() == PIN
    )
    torch.set_num_threads(1)
    if device == "cuda":
        model = torch.cuda.get_device_name(0)
        assert "T4" in model
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
    else:
        assert device == "cpu" and short
        model = "CPU smoke"
    serial = int(torch.arange(811, device=device, dtype=torch.int64).square().sum())
    assert serial == sum(i * i for i in range(811))
    generated = net.coefficients()
    values = torch.frombuffer(bytearray(raw), dtype=torch.float32)
    pinned = (values[:-5].reshape(1024, 5, 4), values[-5:])
    comparison = [
        dict(
            changed=int((u != v).sum()),
            max_abs=delta(u, v),
            local=net.digest(u),
            pinned=net.digest(v),
        )
        for u, v in zip(generated, pinned, strict=True)
    ]
    tables = {
        k: tuple(t.to(device) for t in vv)
        for k, vv in [("local", generated), ("pinned", pinned)]
    }
    records = []
    base = net.Model

    class InspectModel(base):
        def __init__(self, *args):
            super().__init__(*args)
            saved.append(self)

    net.Model = InspectModel
    steps = 2 if short else 192
    try:
        for mode, item in json.loads(payload).items():
            for seed in net.SEEDS[:1] if short else net.SEEDS:
                for arm in ("phase", "plain"):
                    for kind, table in tables.items():
                        saved = []
                        r = net.train(item, seed, arm, steps, device, table, short)
                        assert len(saved) == 1
                        q = net.matrix(item["queries"], device)
                        if short:
                            q = q[:24]
                        stamp = net.clock(device)
                        panel = inspect(saved[0], q, tables)
                        seconds = net.clock(device) - stamp
                        assert r["first"] == panel[kind]["sample"]["first"]
                        assert r["physical"]["changed"] == len(panel[kind]["changed"])
                        rec = dict(
                            mode=mode,
                            seed=seed,
                            arm=arm,
                            kind=kind,
                            stream=r["stream"],
                            train=r["train"],
                            elapsed=seconds,
                            history=r["history"],
                            panel=panel,
                        )
                        records.append(rec)
                        print(
                            mode,
                            seed,
                            arm,
                            kind,
                            len(panel[kind]["changed"]),
                            flush=True,
                        )
    finally:
        net.Model = base
    return dict(
        source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        inputs=net.INPUT,
        pin=PIN,
        model=model,
        check=serial,
        torch=str(torch.__version__),
        steps=steps,
        tables=comparison,
        records=records,
        peak=torch.cuda.max_memory_allocated() if device == "cuda" else 0,
    )


if __name__ == "__main__":
    data = Path(sys.argv[1]).read_bytes()
    raw = Path(sys.argv[2]).read_bytes()
    result = run(data, raw, "cpu", True)
    print(len(result["records"]))
