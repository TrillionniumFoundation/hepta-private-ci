"""Raw 128-step HAR windows. Frozen features with matched readout and pooling."""

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import time
import zipfile

import numpy as np
import torch
from torch.nn import functional as F

from model import Encoder, flow, lif
from quality import sensors
from write import solve


def pool(signal):
    # Accumulate first and second moments in FP64. A column is invariant to order.
    v = signal.double()
    return torch.cat((v.mean(1), v.std(1, correction=0)), 1)


@torch.inference_mode()
def run(seed):
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, y, e, z, key, _ = sensors(raw_frames=True)
    n = len(y)
    mean = x.mean((0, 1))
    scale = x.std((0, 1), correction=0).clamp_min(1e-4)
    inputs = (torch.cat([x, e]) - mean) / scale
    net = Encoder(6, steps=128, width=24).eval()
    first = net.blocks[0]
    perm = torch.randperm(128, generator=torch.Generator().manual_seed(seed + 711))
    heads = torch.nn.TransformerEncoderLayer(
        24, 3, dim_feedforward=48, dropout=0.0, batch_first=True, activation="gelu"
    ).eval()
    pos = torch.randn(1, 128, 24) * 0.1
    # Boolean causal mask, including the current frame.
    mask = torch.triu(torch.ones(128, 128, dtype=torch.bool), diagonal=1)
    saved = defaultdict(list)
    tanh = Encoder(6, steps=128, width=24, mode="tanh").eval()

    with zipfile.ZipFile(Path(os.environ["HAR"])) as archive:
        ids = torch.tensor(
            np.fromstring(
                archive.read("UCI HAR Dataset/test/subject_test.txt").decode("ascii"), sep=" "
            ),
            dtype=torch.long,
        )
    if len(ids.unique()) != 9 or len(ids) != len(z):
        raise ValueError("test subjects")
    seconds = defaultdict(float)

    def record(name, f):
        tic = time.process_time()
        v = f()
        saved[name].append(pool(v))
        seconds[name] += time.process_time() - tic
        return v

    def attention(d):
        return heads(d + pos, src_mask=mask)

    def margin(d):
        boundary, _, gap = flow(net.fields, d)
        return boundary, gap

    # Keep the batch size bounded. All arms share the exact same 6x24 projection.
    for sample in inputs.split(256):
        d = first(sample)
        record("raw", lambda: sample)
        record("projection", lambda: d)
        tic = time.process_time()
        b, xm = margin(d)
        saved["boundary"].append(pool(b))
        seconds["boundary"] += time.process_time() - tic
        stopped = xm <= 0
        event = stopped.clone()
        event[:, 1:] &= ~stopped[:, :-1]
        saved["downcross"].append(pool(event))
        saved["below"].append(pool(stopped))
        saved["margin"].append(pool(xm))
        record("static", lambda: margin(d.flatten(0, 1)[:, None])[0].reshape_as(d))
        record("shuffle", lambda: margin(d[:, perm])[0])
        record("put", lambda: flow(net.fields, d, "put")[0])
        record("tangent", lambda: flow(net.fields, d, "tangent")[0])
        record("acc_only", lambda: margin(F.linear(sample[:, :, :3], first.weight[:, :3]))[0])
        record("gyro_only", lambda: margin(F.linear(sample[:, :, 3:], first.weight[:, 3:]))[0])
        record("tanh", lambda: tanh.layer(d))
        record("lif", lambda: lif(d))
        record("attention", lambda: attention(d))
        if len(saved["raw"]) == 1:
            control = d[:4].clone()
            control[:, 64:] += 1
            torch.testing.assert_close(
                attention(control)[:, :64], attention(d[:4])[:, :64], atol=1e-6, rtol=0
            )
            torch.testing.assert_close(pool(d), pool(d[:, perm]), rtol=0, atol=1e-12)
            u = saved["static"][-1][:4]
            test = margin(d[:4, perm].reshape(-1, 1, 24))[0].reshape(4, 128, 24)
            torch.testing.assert_close(u, pool(test), rtol=0, atol=1e-10)

    labels = F.one_hot(y, 6).double()
    result = dict(seed=seed, source=key, arms={})
    for name, blocks in saved.items():
        v = torch.cat(blocks)
        std = v[:n].std(0, correction=0).clamp_min(1e-4)
        w, bias = solve(v[:n] / std, labels, 0.02)
        scores = v[n:] / std @ w + bias
        if not torch.isfinite(scores).all():
            raise ArithmeticError(name)
        good = scores.argmax(1) == z
        folds = [[int(good[ids == j].sum()), int((ids == j).sum())] for j in ids.unique()]
        result["arms"][name] = dict(
            d=v.shape[1], correct=int(good.sum()), by_subject=folds, feature_cpu=seconds.get(name)
        )
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("seed", type=int)
    print(json.dumps(run(ap.parse_args().seed), allow_nan=False))
