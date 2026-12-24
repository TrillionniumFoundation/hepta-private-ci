"""Compare arithmetic orders on the same exported models, without training samples."""

import argparse
import json
import sys
from pathlib import Path
from time import process_time
import numpy as np
import torch
from listener import Listener, HERE
from play_listener import digest
from auditory_clock import collect
from progress_clock import counts, convert


@torch.no_grad()
def check(root, packets):
    import chart_device as m

    torch.set_num_threads(1)
    x = counts(collect(root, "test"))
    ref = json.loads((HERE / "listen_live.json").read_bytes())["results"]
    all_rows = {}
    for tag in ("ridge", "lda", "bp"):
        portable = Listener(tag, packets, wide=False)
        net = portable.net
        w, c, s = portable.weights, portable.center, portable.scale
        # Rebuild double precision tables from their definitions before loading FP32 parameters.
        from hepta_flow import HeptaContinuousSpiking

        wide = HeptaContinuousSpiking(70, 20, dtype=torch.double).eval()
        native = m.Learnable(70).float()
        native.head = torch.nn.Linear(192, 20)
        for obj in (wide, native):
            for name, t in obj.named_parameters():
                t.copy_(net.get_parameter(name))
            obj.eval()
        blocks, _ = convert(x, w)
        a = (torch.from_numpy(blocks).float().log1p() - c) / s
        native(a[:32])
        result = {}
        for mode, obj, v, batch in (
            ("native", native, a, 256),
            ("portable", net, a, 128),
            ("wide", wide, a.double(), 128),
            ("native_one", native, a, 1),
        ):
            t = process_time()
            output = torch.cat([obj(b) for b in v.split(batch)])
            cpu = process_time() - t
            assert torch.isfinite(output).all()
            pred = output.argmax(-1)
            ph = digest(pred.byte().numpy())
            if mode == "native":
                base = output
                truth = pred
                assert ph == ref[tag]["original"]
            if mode == "portable":
                assert ph == ref[tag]["batch"]
            ix = (pred != truth).nonzero().flatten()
            margin = lambda q: q.topk(2).values.diff().abs().flatten()
            maxerr = (output - base).abs().amax(-1)
            result[mode] = dict(
                pred=ph,
                changed=len(ix),
                cpu=cpu,
                max_delta=float(maxerr.max()),
                unseparated=int((margin(base) <= 2 * maxerr).sum()),
                changed_margins=[(float(margin(base)[i]), float(margin(output)[i])) for i in ix],
            )
            print(tag, mode, result[mode], flush=True, file=sys.stderr)
        all_rows[tag] = result
    return all_rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--packets", type=Path, default=HERE)
    a = p.parse_args()
    print(json.dumps(check(a.root, a.packets), separators=(",", ":"), allow_nan=False))
