"""Replace both linear compensation stages on previously scored SHD networks."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import torch

from roll_audio import SpeakerNet, SEEDS, REGIMES, features, fit, project, head, native, inverse
import rest_hia as hw


@torch.no_grad()
def score(net, e, z, h, previous, lib):
    net.eval()
    ref = torch.cat([net(b) for b in e.split(256)])
    pred = ref.argmax(1)
    right = pred == z
    assert sha256(pred.byte().numpy().tobytes()).hexdigest() == previous["pred"]
    assert torch.bincount(h[right], minlength=12).tolist() == previous["speaker"]
    val = ref.topk(2, 1).values
    gaps = val[:, 0] - val[:, 1]
    rows = []
    exact = inverse(8)
    bench = []
    for bits, bound in zip(hw.LEVELS, hw.proof()["bounds"]):
        outputs = []
        err = [0.0, 0.0]
        peak = [0.0, 0.0]
        for x in e.split(256):
            for i, layer in enumerate(net.blocks):
                b = native(layer(x), mode="roll")[0]
                peak[i] = max(peak[i], float(b.abs().max()))
                codes = hw.quantize(b, bits)
                q = hw.native(lib, codes)
                assert np.array_equal(q, hw.native(lib, codes, False))
                if bits == 27:
                    bench.append(codes)
                u = hw.restore(q, b.shape)
                err[i] = max(err[i], float((exact @ b.double() - u).abs().max()))
                x = u.float()
            outputs.append(net.head(x.flatten(1)))
        out = torch.cat(outputs)
        assert out.isfinite().all() and max(err) <= bound
        per = (out - ref).abs().amax(1)
        guess = out.argmax(1)
        hit = guess == z
        diff = guess != pred
        safe = gaps > 2 * per
        assert not (safe & diff).any()
        rows.append(
            dict(
                bits=bits,
                error=err,
                peak=peak,
                logits=float(per.max()),
                safe=int(safe.sum()),
                flips=int(diff.sum()),
                gain=int((hit & ~right).sum()),
                loss=int((right & ~hit).sum()),
                right=int(hit.sum()),
                speaker=torch.bincount(h[hit], minlength=12).tolist(),
                pred=sha256(guess.byte().numpy().tobytes()).hexdigest(),
            )
        )
    times, sha = hw.benchmark(lib, np.concatenate(bench))
    return dict(
        before=previous["pred"],
        right=int(right.sum()),
        seconds=times,
        words=sum(a.size for a in bench),
        checksum=sha,
        rows=rows,
    )


def run(args):
    torch.set_num_threads(1)
    lib = hw.build(args.object)
    x, y, e, z, h = features(args.root, "bands")
    for i, seed in enumerate(SEEDS):
        old = json.loads(Path(f"roll_audio_official_{i}.json").read_text())
        assert old["seed"] == seed
        records = {}
        for method in REGIMES:
            net = SpeakerNet("compensated", seed)
            if method == "bp":
                fit(net, x, y, seed)
            else:
                a, t = project(net, x, y, seed, method == "both")
                head(net, a, t, 5)
            prev = old["runs"][method + "_compensated"]
            r = score(net, e, z, h, prev, lib)
            records[method] = r
            print(seed, method, r["right"], [row["flips"] for row in r["rows"]], flush=True)
        args.dest.mkdir(parents=True, exist_ok=True)
        (args.dest / f"roll_rest_{i}.json").write_text(
            json.dumps(dict(seed=seed, object=hw.OBJECT, runs=records), allow_nan=False) + "\n"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--object", type=Path, required=True)
    run(p.parse_args())
