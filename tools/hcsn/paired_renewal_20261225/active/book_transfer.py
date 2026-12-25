"""Transfer and post-pretraining edits on independent support/query passages from each work."""

import copy, hashlib, math, json, sys, zipfile
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from scipy.special import logsumexp
from byte_direct import learn, stamp
from byte_net import raw, split
from boundary_lm import serialize, CHECKPOINT
from longer import ARMS, Variant
from sparse_write import BYTE_CAP, COEFF_BYTES, compile_table, predict, Table

ARCHIVE = "2d3c3ab548c653944310f37f536443ec85d0a0ad855fcae217a0c9efdce2d611"


def as_panel(data):
    v = torch.tensor(list(data))
    return v[:-1].view(-1, 64), v[1:].view(-1, 64)


def books(path, train):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("archive")
    with zipfile.ZipFile(path) as file:
        texts = [n for n in file.namelist() if n.endswith(".txt")]
        if len(texts) != 18:
            raise ValueError("files")
        for name in sorted(texts):
            b = file.read(name)[:32770]
            if len(b) != 32770:
                raise ValueError("length")
            data = bytes(c if c < 128 else 63 for c in b)
            test = data[16385:]
            overlaps = [
                sum(test[i + 64 - size : i + 64] in train for i in range(1, 16385, 64))
                for size in (64, 16)
            ]
            yield (
                dict(
                    book=Path(name).stem,
                    author=Path(name).stem.split("-")[0],
                    overlap=overlaps,
                    edits=sum(c >= 128 for c in b),
                    sha256=hashlib.sha256(data).hexdigest(),
                ),
                as_panel(data[:16385]),
                as_panel(test),
            )


def restore(path):
    models = {}
    for arm in ARMS:
        m = Variant(arm)
        state = torch.load(
            Path(path) / ("1459-" + arm + ".pt"), weights_only=True, map_location="cpu"
        )
        m.load_state_dict(state)
        m.eval()
        models[arm] = m
    assert serialize(models["hybrid"]) == json.loads(CHECKPOINT.read_text())
    return models


def ids(panel):
    return panel[0].numpy().ravel()


def evaluate(logp, panel):
    y = panel[1].numpy().ravel()
    lp = logp[np.arange(len(y)), y]
    if (
        logp.shape != (len(y), 128)
        or not np.isfinite(logp).all()
        or np.max(abs(np.exp(logp).sum(1) - 1)) > 1.0e-6
    ):
        raise ArithmeticError("distribution")
    return dict(
        n=len(y),
        correct=int((logp.argmax(1) == y).sum()),
        bpb=-float(lp.mean()) / math.log(2),
    )


@torch.inference_mode()
def neural(net, panel):
    net.eval()
    start = stamp()
    v = (
        torch.cat([net(x) for x in panel[0].split(64)])
        .double()
        .reshape(-1, 128)
        .log_softmax(-1)
        .numpy()
    )
    cost = (stamp() - start).tolist()
    return v, dict(**evaluate(v, panel), infer=cost)


def sparse(table, panel):
    start = stamp()
    v = np.vstack(
        [predict(table, x) for x in np.split(ids(panel), panel[0].numel() // 4096)]
    )
    cost = (stamp() - start).tolist()
    return v, dict(**evaluate(v, panel), infer=cost)


def update(model, support, head):
    net = copy.deepcopy(model)
    x, y = support
    t = stamp()
    if head:
        net.eval()
        with torch.no_grad():
            features = torch.cat([net.features(u) for u in x.split(64)])
        layer = net.head
    else:
        features = x
        layer = net
    params = sum(p.numel() for p in layer.parameters())
    opt = torch.optim.AdamW(layer.parameters(), lr=0.003, weight_decay=0.01)
    layer.train()
    for item, tag in zip(features.split(16), y.split(16), strict=True):
        opt.zero_grad(set_to_none=True)
        scores = layer(item).flatten(0, 1)
        loss = F.cross_entropy(scores, tag.flatten())
        loss.backward()
        torch.nn.utils.clip_grad_norm_(layer.parameters(), 1.0)
        opt.step()
    return net.eval(), dict(fit=(stamp() - t).tolist(), updated=params, updates=16)


def adapt(support):
    start = stamp()
    base = learn(ids(support), support[1].numpy().ravel(), order=2)
    full = compile_table(base)
    blob = full.pack()
    net = Table.unpack(blob)
    return net, dict(
        fit=(stamp() - start).tolist(),
        updated=len(net.values) + 128,
        bytes=len(blob),
        sha256=hashlib.sha256(blob).hexdigest(),
    )


def posterior(left, right, panel):
    start = stamp()
    mix = np.logaddexp(left, right) - math.log(2)
    base = (stamp() - start).tolist()
    out = dict(half=dict(**evaluate(mix, panel), extra=base))
    y = panel[1].numpy().ravel()
    target = np.stack([v[np.arange(len(y)), y] for v in (left, right, mix)], 1)
    for size, name in [(64, "window"), (len(y), "whole")]:
        start = stamp()
        paths = target.reshape(-1, size, 3).cumsum(1)
        pre = np.zeros_like(paths)
        pre[:, 1:] = paths[:, :-1]
        w = np.exp(pre - logsumexp(pre, axis=2, keepdims=True)).reshape(-1, 3)
        # Priors are measurable before seeing the current target.
        a = w[:, 0] + 0.5 * w[:, 2]
        pred = np.log(
            a[:, None] * np.exp(left)
            + (w[:, 1] + 0.5 * w[:, 2])[:, None] * np.exp(right)
        )
        elapsed = (stamp() - start).tolist()
        g = pred[np.arange(len(y)), y].reshape(-1, size).sum(1)
        oracle = paths[:, -1]
        regret = (oracle.max(1) - g) / math.log(2)
        err = float(abs(g - logsumexp(oracle, axis=1) + math.log(3)).max())
        if err > 1.0e-7 or regret.max() > math.log2(3) + 1e-7 or regret.min() < -1.0e-7:
            raise ArithmeticError((name, err, regret.max()))
        out[name] = dict(
            **evaluate(pred, panel),
            extra=elapsed,
            regret_bits=float(regret.max()),
            error=err,
            avg_old=float(a.mean()),
            blocks=len(g),
        )
    return out


def run(rawpath, bookpath, folder):
    torch.set_num_threads(1)
    torch.manual_seed(40400)
    tr, _, old = split(raw(rawpath), "cpu")
    train = bytes(tr.tolist())
    nets = restore(folder)
    base = nets["hybrid"]
    # Warm up the optimizer using the original corpus only.
    update(base, as_panel(train[:16385]), True)
    table = compile_table(
        learn(np.frombuffer(train[:-1], "u1"), np.frombuffer(train[1:], "u1"))
    )
    counts = {
        "two": table.truncate(2),
        "four": table,
        "small": Table.unpack(table.under(BYTE_CAP - COEFF_BYTES, "yield").pack()),
    }
    frozen, oldscore = neural(base, old)
    result = dict(
        clock=["wall", "process"],
        archive=ARCHIVE,
        seed=1459,
        source=oldscore,
        records=[],
    )
    for row, support, test in books(bookpath, train):
        saved = {}
        row["frozen"] = {}
        for k, net in nets.items():
            v, r = neural(net, test)
            row["frozen"][k] = r
            if k == "hybrid":
                saved["test"] = v
        for k, obj in counts.items():
            row["frozen"][k] = sparse(obj, test)[1]
        row["updates"] = {}
        for head in (True, False):
            net, meta = update(base, support, head)
            meta.update(test=neural(net, test)[1], old=neural(net, old)[1])
            row["updates"]["head" if head else "full"] = meta
        tab, edit = adapt(support)
        for name, data, baseline in [
            ("test", test, saved["test"]),
            ("old", old, frozen),
        ]:
            expert, summary = sparse(tab, data)
            edit[name] = dict(expert=summary, **posterior(baseline, expert, data))
        rollback, _ = neural(base, old)
        edit["restored_max"] = float(np.max(abs(rollback - frozen)))
        if edit["restored_max"] != 0:
            raise ArithmeticError("retention")
        row["updates"]["direct"] = edit
        result["records"].append(row)
        print(
            row["book"],
            *[round(row["frozen"][k]["bpb"], 3) for k in ["hybrid", "local", "small"]],
            *[round(edit["test"][k]["bpb"], 3) for k in ["expert", "whole"]],
            flush=True,
        )
    return result


if __name__ == "__main__":
    data = run(*sys.argv[1:])
    Path("book_transfer.json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"
    )
