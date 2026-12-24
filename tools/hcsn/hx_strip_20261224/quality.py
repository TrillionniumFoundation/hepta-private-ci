"""Stop at a training-only validation target. Test just the selected checkpoint."""

import argparse
import hashlib
import io
import json
import os
import random
import time
import zipfile
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from datasets import load
from model import Attention, Encoder
from write import direct

TARGET = {"pen": 0.97, "digits": 0.94, "speech": 0.94, "har": 0.87}
ARMS = ["hx", "attention", "lif", "write", "frozen", "hybrid", "lda", "tanh"]
SEEDS = [11, 37, 83, 127, 211]


def sensors(*, raw_frames=False, raw=None):
    if raw is None:
        raw = Path(os.environ["HAR"]).read_bytes()
    key = hashlib.sha256(raw).hexdigest()
    if key != "2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0":
        raise ValueError("expected the inner UCI HAR Dataset.zip")

    def parse(split):
        def array(name):
            data = z.read(f"UCI HAR Dataset/{split}/{name}_{split}.txt")
            return np.fromstring(data.decode("ascii"), sep=" ")

        person = array("subject")
        y = array("y").astype("int64") - 1
        channels = [
            array(f"Inertial Signals/{sensor}_{axis}").reshape(len(y), 8, 16)
            for sensor in ("total_acc", "body_gyro")
            for axis in "xyz"
        ]
        data = np.stack(channels, -1)
        if raw_frames:
            x = data.reshape(len(data), 128, 6)
        else:
            x = np.concatenate((data.mean(2), np.log(data.std(2) + 1e-5)), -1)
        return torch.tensor(x, dtype=torch.float32), torch.tensor(y), person

    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        x, y, group = parse("train")
        e, zlabels, test_group = parse("test")
    if set(group) & set(test_group) or len(y) != 7352 or len(zlabels) != 2947:
        raise ValueError("subject partition")
    return x, y, e, zlabels, key, np.isin(group, [1, 3, 5])


def split(task):
    if task == "har":
        x, y, test, labels, key, mask = sensors()
    else:
        from sklearn.model_selection import train_test_split

        x, y, test, labels, key = load(task)
        # Recenter and rescale below using only the inner fit portion.
        _, held = train_test_split(np.arange(len(x)), test_size=0.15, random_state=1729, stratify=y)
        mask = np.isin(np.arange(len(x)), held)
    center = x[~mask].mean((0, 1))
    scale = x[~mask].std((0, 1), correction=0).clamp_min(1e-4)
    x, test = (x - center) / scale, (test - center) / scale
    return x[~mask], y[~mask], x[mask], y[mask], test, labels, key


@torch.no_grad()
def lda(net, x, labels, classes):
    for block in net.blocks:
        x = net.layer(block(x))
    f = x.flatten(1).double()
    std = f.std(0, correction=0).clamp_min(1e-4)
    f = f / std
    centers = torch.stack([f[labels == c].mean(0) for c in range(classes)])
    u = f - centers[labels]
    cov = u.T @ u / len(u) + 0.02 * torch.eye(u.shape[1], dtype=u.dtype)
    w = torch.linalg.solve(cov, centers.T)
    net.head.weight.copy_((w / std[:, None]).T)
    net.head.bias.copy_(
        (labels.bincount() / len(labels)).double().log() - 0.5 * (w.T * centers).sum(1)
    )


def trial(task, seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, labels, val, vy, test, ty, key = split(task)
    sizes = [len(v) for v in (train, val, test)]
    classes = int(labels.max()) + 1
    warm = torch.nn.Linear(2, 2)
    warm(torch.ones(1, 2)).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    g = torch.Generator().manual_seed(seed + 333)
    orders = [torch.randperm(len(train), generator=g).split(256) for _ in range(18)]
    result = dict(task=task, seed=seed, sizes=sizes, target=TARGET[task], source=key, arms={})
    arms = ARMS.copy()
    random.Random(seed).shuffle(arms)
    for arm in arms:
        torch.manual_seed(seed)
        begin, start = time.perf_counter(), time.process_time()
        mode = arm if arm in ("lif", "tanh") else "hx"
        f = train.shape[-1]
        model = Attention(f) if arm == "attention" else Encoder(f, mode=mode)
        if classes != 10:
            model.head = torch.nn.Linear(model.head.in_features, classes)
        model = model.float()
        teach = arm in ("write", "frozen", "lda", "hybrid")
        if teach:
            direct(model, train, labels, arm != "frozen")
            if arm == "lda":
                lda(model, train, labels, classes)
            if arm == "hybrid":
                with torch.no_grad():
                    model.head.weight.mul_(8.0)
                    model.head.bias.mul_(8.0)
        histories, steps, opt = [], 0, None
        while True:
            if not teach or steps > 0:
                model.train()
                if opt is None:
                    opt = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=0.01)
                for idx in orders[steps - int(teach)]:
                    opt.zero_grad(set_to_none=True)
                    loss = F.cross_entropy(model(train[idx]), labels[idx])
                    loss.backward()
                    opt.step()
            model.eval()
            with torch.no_grad():
                score = int((model(val).argmax(1) == vy).sum()) / len(vy)
            used = steps + 1 - int(teach)
            histories.append([used, score, time.process_time() - start])
            if score >= TARGET[task] or used == 18 or arm in ("write", "frozen", "lda"):
                break
            steps += 1
        with torch.no_grad():
            out = model(test)
            if not out.isfinite().all():
                raise ArithmeticError("nonfinite evaluation")
            correct = int((out.argmax(1) == ty).sum())
        result["arms"][arm] = dict(
            history=histories,
            met=score >= TARGET[task],
            correct=correct,
            eval=correct / len(test),
            cpu=time.process_time() - start,
            wall=time.perf_counter() - begin,
        )
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=list(TARGET))
    ap.add_argument("seed", type=int, choices=SEEDS)
    args = ap.parse_args()
    print(json.dumps(trial(args.task, args.seed), allow_nan=False))
