"""Replay all SHD test events sequentially and compare a refitted HCSN with the archived output."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time
import sys
import numpy as np
import torch

from auditory_clock import collect
from hepta_flow import HeptaContinuousSpiking
from progress_clock import counts
from progress_stream import ProgressStream, SpikeClassifier
from progress_bench import features
from shd_bench import model, fit


def digest(x):
    return sha256(x.tobytes()).hexdigest()


def replay(root):
    import chart_device as m

    torch.set_num_threads(1)
    inputs = counts(collect(root, "test"))
    meta = json.loads(Path("progress_clock.json").read_text())
    raw = {}
    for name in ("total", "bands"):
        W = np.load(root / (name + "_weights.npy"), allow_pickle=False)
        if digest(W) != meta[name]["hash"]:
            raise ValueError("different clock fit")
        with np.load(root / (name + ".npz"), allow_pickle=False) as f:
            target = f["arr_1"]
            a = torch.from_numpy(f["arr_0"]).float().log1p()
            sd, center = torch.std_mean(a, (0, 1), correction=0)
        t = time.process_time()
        actual = []
        for trial in inputs:
            run = ProgressStream(W)
            frames = []
            for v in trial:
                frames.extend(run.push(v))
            actual.append(np.stack(frames))
        B = np.stack(actual)
        if not np.array_equal(B, target):
            raise ArithmeticError("clock replay differed")
        raw[name] = dict(
            cpu=time.process_time() - t, hash=digest(B.astype(np.uint16)), examples=len(B)
        )
        print(name, raw[name], file=sys.stderr, flush=True)
    x, y, e, z, h = features(root, "bands")
    native = model(m.Learnable(70).float(), m, "hcsn", 11)
    fit(native, x, y, 11)
    entry = next(
        a
        for a in json.loads(Path("speech_bands.json").read_text())["results"]
        if a["method"] == "hcsn" and a["seed"] == 11
    )
    with torch.no_grad():
        native.eval()
        scores = torch.cat([native(b) for b in e.split(256)])
        pred = scores.argmax(1)
        if digest(pred.byte().numpy()) != entry["pred"]:
            raise ArithmeticError("refitted network differs")
        ref = HeptaContinuousSpiking(70, 20).eval()
        ref.load_state_dict({**ref.state_dict(), **dict(native.named_parameters())})
        full = torch.cat([ref(b) for b in e.split(128)])
        outputs = []
        t = time.process_time()
        for i, sample in enumerate(inputs):
            run = SpikeClassifier(W, ref, center, sd.clamp_min(0.001))
            for j, v in enumerate(sample):
                score = run.push(v)
                if (score is None) != (j < 139):
                    raise ArithmeticError("incorrect terminal signal")
            outputs.append(score)
            if i % 500 == 0:
                print(i, file=sys.stderr, flush=True)
        cost = time.process_time() - t
        streamed = torch.cat(outputs)
        if not torch.isfinite(streamed).all():
            raise ValueError("invalid streamed response")
        final = streamed.argmax(1)
        raw["scores"] = dict(
            seed=11,
            examples=len(z),
            correct=int((final == z).sum()),
            cpu=cost,
            reference=entry["pred"],
            pred=digest(final.byte().numpy()),
            changed=int((pred != final).sum()),
            max_delta=float((streamed - scores).abs().max()),
            batch_delta=float((streamed - full).abs().max()),
            batch_changed=int((full.argmax(1) != final).sum()),
        )
    return raw


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    print(json.dumps(replay(p.parse_args().root), allow_nan=False, separators=(",", ":")))
