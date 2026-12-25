"""CPU replica of every first AdamW step and every selected frozen GPU candidate."""

import json, sys
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from boundary_lm import AgeModel, ORDER
from byte_net import assess, causal, split, raw
from cuda_learn import TRIALS, initialize, digest, CURVE_HASH, SOURCE, P, TEXT


def upload(flat):
    if flat.dtype != np.dtype("f4") or flat.size != P or not np.isfinite(flat).all():
        raise ValueError("layout")
    model = AgeModel()
    ps = dict(model.named_parameters())
    pos = 0
    with torch.no_grad():
        for name in ORDER:
            p = ps[name]
            p.copy_(torch.from_numpy(flat[pos : pos + p.numel()]).view_as(p))
            pos += p.numel()
    if pos != P:
        raise ValueError("weights")
    return model


def flatten(net, grad=False):
    p = dict(net.named_parameters())
    return np.concatenate(
        [(p[name].grad if grad else p[name]).detach().numpy().ravel() for name in ORDER]
    )


def first(train, seed):
    init, positions = initialize(seed)
    net = upload(init)
    if not np.array_equal(init, flatten(net)):
        raise ValueError("flatten")
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=0.01)
    idx = torch.tensor(positions[0], dtype=torch.long)[:, None] + torch.arange(64)[None]
    z = net(train[idx])
    ce = F.cross_entropy(z.flatten(0, 1), train[idx + 1].flatten())
    ce.backward()
    dw = flatten(net, True)
    norm = torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
    opt.step()
    return dict(
        seed=seed,
        start=digest(init.tobytes()),
        index=digest(positions.tobytes()),
        loss=float(ce.detach()),
        norm=norm.item(),
    ), dict(logits=z.detach().numpy().ravel(), grad=dw, after=flatten(net))


def err(a, b):
    d = np.array(a, dtype=float) - b
    return dict(
        max=float(abs(d).max()),
        rms=float(np.sqrt(np.mean(d * d))),
        above1e5=int((abs(d) > 1.0e-5).sum()),
    )


def run(text, archive=None):
    torch.set_num_threads(1)
    train, val, test = split(raw(text), "cpu")
    if archive is None:
        return [first(train, k)[0] for k in TRIALS]
    with np.load(archive, allow_pickle=False) as a:
        meta = json.loads(a["meta"].tobytes())
        if (
            meta["source"] != SOURCE
            or meta["text"] != TEXT
            or meta["table"] != CURVE_HASH
        ):
            raise ValueError("binding")
        assert (
            meta["arch"] in [75, 89] and [z["seed"] for z in meta["records"]] == TRIALS
        )
        meta["archive_sha256"] = digest(Path(archive).read_bytes())
        for gpu in meta["records"]:
            i = gpu["seed"]
            cpu, arrays = first(train, i)
            assert cpu["index"] == gpu["index"] and cpu["start"] == gpu["start"]
            checks = {k: err(a[k + str(i)], v) for k, v in arrays.items()}
            checks.update(
                loss=abs(cpu["loss"] - gpu["loss"]), norm=abs(cpu["norm"] - gpu["norm"])
            )
            chosen = a["chosen" + str(i)]
            assert digest(chosen.tobytes()) == gpu["params"]
            if min(gpu["history"], key=lambda r: r[1])[0] != gpu["at"]:
                raise ValueError("validation")
            net = upload(chosen).eval()
            pred = []
            for k, panel in [("val", val), ("test", test)]:
                s = assess(net, panel)
                with torch.no_grad():
                    arg = torch.cat(
                        [net(q).argmax(-1) for q in panel[0].split(64)]
                    ).flatten()
                pred.extend(arg.tolist())
                checks[k] = dict(
                    bpb=s["bpb"],
                    correct=s["correct"],
                    difference=abs(s["bpb"] - gpu[k]),
                )
            checks["causal"] = causal(net, test)
            arg_gpu = a["argmax" + str(i)]
            assert len(arg_gpu) == 65536 and gpu["correct"] == [
                int((p == y.numpy().ravel()).sum())
                for p, (_, y) in zip(np.split(arg_gpu, 2), (val, test), strict=True)
            ]
            checks["changed"] = int((arg_gpu != np.array(pred)).sum())
            checks["pass"] = (
                all(checks[k]["max"] < 0.001 for k in arrays)
                and checks["loss"] < 0.0001
                and max(checks[k]["difference"] for k in ["val", "test"]) < 0.001
            )
            gpu["cpu"] = checks
        meta["pass"] = all(m["cpu"]["pass"] for m in meta["records"])
        return meta


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=1, allow_nan=False))
