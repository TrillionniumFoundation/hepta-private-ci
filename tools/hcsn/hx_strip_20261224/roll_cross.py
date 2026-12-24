"""Subject rotation and a separate interleaved, one-process timing replay."""

from copy import deepcopy
import argparse
import io
import json
import os
from pathlib import Path
import random
from time import process_time as clock
import zipfile

import numpy as np
import torch
from torch.nn import functional as F

from quality import sensors, SEEDS
from roll_har import load, output, info, BATCH, EPOCHS
from roll_log import LogEncoder, ARMS
from roll_native import binary, parameters
from roll_spatial import one, filters, readout


def warm():
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    torch.manual_seed(8991)
    binary()
    x = torch.randn(64, 128, 6)
    y = torch.arange(len(x)) % 6
    for arm in (*ARMS, "ssm", "noqueue", "linearized", "call", "put"):
        if arm != "transformer":
            parameters(arm)
        net = LogEncoder(arm)
        if arm in ARMS:
            net(x).sum().backward()
            torch.optim.AdamW(net.parameters()).step()
        f = output(net, x, features=True)
        readout(f, y, f, y)
    filters(x, y)


def whole():
    raw = Path(os.environ["HAR"]).read_bytes()
    x, y, u, z, key, _ = sensors(raw=raw, raw_frames=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as src:

        def groups(tag):
            name = f"UCI HAR Dataset/{tag}/subject_{tag}.txt"
            return np.fromstring(src.read(name).decode(), sep=" ", dtype=np.int64)

        g = np.r_[groups("train"), groups("test")]
    assert np.array_equal(np.unique(g), np.arange(1, 31))
    return torch.cat([x, u]), torch.cat([y, z]), g, key


def division(data, k):
    x, y, g, key = data
    groups = np.random.default_rng(824912).permutation(np.arange(1, 31)).reshape(10, 3)
    test = np.isin(g, groups[k])
    val = np.isin(g, groups[(k + 1) % 10])
    train = ~(test | val)
    mu = x[train].mean((0, 1))
    sd = x[train].std((0, 1), correction=0)
    normalized = (x - mu) / sd
    parts = tuple((normalized[m], y[m]) for m in (train, val, test))
    meta = dict(
        test=groups[k].tolist(),
        validation=groups[(k + 1) % 10].tolist(),
        person=g[test].tolist(),
        truth="".join(map(str, y[test].tolist())),
        sizes=[len(z[0]) for z in parts],
        source=key,
    )
    return parts, meta


def bp(data, seed, arm):
    train, val, test = data
    torch.manual_seed(seed)
    start = clock()
    net = LogEncoder(arm)
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    g = torch.Generator().manual_seed(seed + 333)
    best = -1
    history = []
    for epoch in range(EPOCHS):
        net.train()
        for idx in torch.randperm(len(train[0]), generator=g).split(BATCH):
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(net(train[0][idx]), train[1][idx]).backward()
            opt.step()
        net.eval()
        right = int((output(net, val[0]).argmax(1) == val[1]).sum())
        if right > best:
            save = deepcopy(net.state_dict())
            best = right
            chosen = epoch + 1
        history.append([right, clock() - start])
    net.load_state_dict(save)
    begin = clock()
    y = output(net, test[0])
    return dict(history=history, query=clock() - begin, chosen=chosen, **info(y, test[1]))


def direct(data, arm):
    row = one(arm, 1, "log", data)
    return dict(
        history=[[row["validation"], row["seconds"]]],
        query=row["query"],
        chosen=1,
        guesses=row["guesses"],
        right=row["right"],
        ridge=row["ridge"],
    )


def rotate(all_data, k):
    data, meta = division(all_data, k)
    seed = SEEDS[k % len(SEEDS)]
    rows = {}
    order = [("bp", a) for a in ARMS] + [
        ("write", a) for a in ("roll", "noqueue", "linearized", "call", "put", "ssm", "tanh", "lif")
    ]
    random.Random(7510 + k).shuffle(order)
    for kind, arm in order:
        record = bp(data, seed, arm) if kind == "bp" else direct(data, arm)
        rows[kind + "_" + arm] = record
        print(k, kind, arm, record["right"], record["history"][-1][1], flush=True)
    return dict(fold=k, seed=seed, meta=meta, rows=rows)


def serial():
    train, val, test, key = load()
    data = (train, val, test)
    ref = json.loads(Path("roll_spatial_roll_1_log.json").read_text())
    rows = []
    for j, seed in enumerate(SEEDS):
        order = ["bp", "write"] if j % 2 == 0 else ["write", "bp"]
        for kind in order:
            if kind == "write":
                row = direct(data, "roll")
                assert (
                    row["guesses"] == ref["guesses"] and row["history"][0][0] == ref["validation"]
                )
            else:
                row = bp(data, seed, "roll")
                known = json.loads(Path(f"roll_log_{seed}.json").read_text())["arms"]["roll"]
                assert row["guesses"] == known["guesses"]
                assert [z[0] for z in row["history"]] == [z[0] for z in known["history"]]
            rows.append(
                dict(
                    seed=seed,
                    kind=kind,
                    cost=row["history"],
                    right=row["right"],
                    query=row["query"],
                )
            )
            print(rows[-1], flush=True)
    return dict(rows=rows, source=key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--serial", action="store_true")
    parser.add_argument("--fold", nargs="+", type=int, choices=range(10))
    opts = parser.parse_args()
    warm()
    if opts.serial:
        Path("roll_serial.json").write_text(json.dumps(serial(), allow_nan=False) + "\n")
    if opts.fold:
        data = whole()
        for k in opts.fold:
            Path(f"roll_cross_{k}.json").write_text(
                json.dumps(rotate(data, k), allow_nan=False) + "\n"
            )
