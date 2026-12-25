"""Same CPU AdamW update via its functional API. Checkpoint optimizer and model every 100 steps."""

import copy
import json
import resource
from time import process_time, perf_counter
import sys
import hashlib
from pathlib import Path

import torch
from torch.nn.functional import cross_entropy
from torch.optim.adamw import adamw

import byte_net as core
from contract_table import digest, coefficients
from contract_sequence import Market, HOST, DIGEST
from contract_host import check, assess, schedule, save


def init(net):
    def buffers():
        return [torch.zeros_like(p) for p in net.parameters()]

    return buffers(), buffers(), [torch.tensor(0.0) for _ in net.parameters()]


@torch.no_grad()
def advance(net, state):
    p = list(net.parameters())
    adamw(
        p,
        [w.grad for w in p],
        state[0],
        state[1],
        [],
        state[2],
        amsgrad=False,
        beta1=0.9,
        beta2=0.999,
        lr=0.003,
        weight_decay=0.01,
        eps=1.0e-8,
        maximize=False,
    )


def gradient(net, x, y):
    net.train()
    net.zero_grad(set_to_none=True)
    loss = cross_entropy(net(x).flatten(0, 1), y.flatten())
    loss.backward()
    torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
    return loss.detach()


def compare():
    torch.set_num_threads(1)
    torch.manual_seed(338)
    response = {}
    for arm in ["amount", "reset", "gru", "recency", "local"]:
        net = Market(arm)
        ref = copy.deepcopy(net)
        state = init(net)
        opt = torch.optim.AdamW(ref.parameters(), lr=0.003, weight_decay=0.01)
        for it in range(11):
            data = torch.randint(128, (4, 65))
            x, y = data[:, :-1], data[:, 1:]
            assert gradient(net, x, y) == gradient(ref, x, y)
            advance(net, state)
            opt.step()
            for i, (p, q) in enumerate(
                zip(net.parameters(), ref.parameters(), strict=True)
            ):
                assert torch.equal(p, q)
                for j, tag in enumerate(["exp_avg", "exp_avg_sq", "step"]):
                    assert torch.equal(state[j][i], opt.state[q][tag])
        response[arm] = dict(
            steps=it + 1, n=sum(p.numel() for p in net.parameters()), exact=True
        )
    return response


def store(dst, payload):
    file = dst.with_suffix(".tmp")
    torch.save(payload, file)
    file.replace(dst)


def resume(text, root):
    torch.set_num_threads(1)
    root.mkdir(exist_ok=True)
    meta = root / "contract_cpu.json"
    started = perf_counter()
    data = Path(text).read_bytes()
    assert hashlib.sha256(data).hexdigest() == core.FULL
    train, val, test = core.split(core.raw(text), "cpu")
    second = data[700000:831073]
    assert hashlib.sha256(second).hexdigest() == DIGEST
    x = torch.tensor(list(second), dtype=torch.long)
    extra = x[:-1].view(-1, 64), x[1:].view(-1, 64)
    base = dict(
        device="cpu",
        gpu=None,
        torch=str(torch.__version__),
        text=core.PREFIX,
        confirmation_text=DIGEST,
        check_device="cpu",
        check_sum=int(extra[0].sum()),
        cuda_reduction=sum(i * i for i in range(117)),
        coefficients=list(map(digest, coefficients())),
    )
    panel = (
        json.loads(meta.read_text())
        if meta.exists()
        else {**base, "starts": [], "records": []}
    )
    if any(panel[k] != v for k, v in base.items()):
        raise ValueError("metadata differs")
    rows, order = panel["records"], schedule(HOST)
    for i, r in enumerate(rows):
        check(r, *order[i])
        assert hashlib.sha256((root / f"{i}.pt").read_bytes()).hexdigest() == r["file"]
    if len(rows) == len(order):
        return
    prep = perf_counter() - started
    start = perf_counter()
    for name in dict.fromkeys(name for seed, name in order):
        torch.manual_seed(53)
        m = Market(name)
        gradient(m, *tuple(z[:8] for z in val))
        advance(m, init(m))
        del m
    panel["starts"].append(
        dict(
            resumed=len(rows), prep=prep, warmup=perf_counter() - start, functional=True
        )
    )
    save(meta, panel)
    for i in range(len(rows), len(order)):
        seed, name = order[i]
        temp = root / f"progress_{i}.pt"
        print("start", i, seed, name, flush=True)
        torch.manual_seed(seed)
        model = Market(name)
        before = core.causal(model, val)
        pos = torch.randint(
            len(train) - 64,
            (900, 16),
            generator=torch.Generator().manual_seed(seed + 3900),
        )
        offsets = torch.arange(64)
        identity = (i, seed, name, digest(pos), base)
        if temp.exists():
            b = torch.load(temp, map_location="cpu", weights_only=True)
            assert b["identity"] == identity
            model.load_state_dict(b["model"])
            opt, hist, best, secs, cpu = (
                b["opt"],
                b["hist"],
                b["best"],
                b["wall"],
                b["cpu"],
            )
            print("restore", i, 100 * len(hist), flush=True)
        else:
            opt, hist, best, secs, cpu = init(model), [], None, 0.0, 0.0
        elapsed = 0.0
        for j in range(len(hist), 9):
            t0, c0 = perf_counter(), process_time()
            for at in pos[j * 100 : (j + 1) * 100]:
                ids = at[:, None] + offsets
                gradient(model, train[ids], train[ids + 1])
                advance(model, opt)
            model.eval()
            value = assess(model, val)["bpb"]
            if not hist or value < min(v[1] for v in hist):
                best = copy.deepcopy(model.state_dict())
            secs += perf_counter() - t0
            cpu += process_time() - c0
            hist.append([(j + 1) * 100, value, secs])
            start = perf_counter()
            store(
                temp,
                dict(
                    identity=identity,
                    model=model.state_dict(),
                    opt=opt,
                    hist=hist,
                    best=best,
                    wall=secs,
                    cpu=cpu,
                ),
            )
            elapsed += perf_counter() - start
            print(
                "at",
                i,
                (j + 1) * 100,
                round(secs, 2),
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                flush=True,
            )
        model.load_state_dict(best)
        model.eval()
        step, loss, _ = min(hist, key=lambda x: x[1])
        assert abs(assess(model, val)["bpb"] - loss) < 1e-5
        raw = assess(model, test)
        t = perf_counter()
        raw["confirmation"] = assess(model, extra)
        raw["confirmation_time"] = perf_counter() - t
        r = dict(
            seed=seed,
            method=name,
            parameters=sum(p.numel() for p in model.parameters()),
            steps=900,
            history=hist,
            best=step,
            validation=loss,
            wall=secs,
            process=cpu,
            peak_bytes=None,
            test=raw,
            causal_before=before,
            causal_after=core.causal(model, test),
            index_digest=digest(pos),
            functional=True,
            last_session_checkpoint_seconds=elapsed,
        )
        check(r, seed, name)
        final = root / f"{i}.pt"
        store(final, best)
        r["file"] = hashlib.sha256(final.read_bytes()).hexdigest()
        rows.append(r)
        save(meta, panel)
        if temp.exists():
            temp.unlink()
        print("complete", i, seed, name, flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(compare(), allow_nan=False, indent=1))
    else:
        resume(sys.argv[1], Path(sys.argv[2]))
