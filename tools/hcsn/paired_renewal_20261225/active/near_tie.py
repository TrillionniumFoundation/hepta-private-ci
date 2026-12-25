"""Compare CPU top-two margins with archived predictions, without fitting on disagreements."""

import json
import sys
from pathlib import Path

import numpy as np
import torch

from byte_net import raw, split
from check_training import upload
from cuda_learn import digest
from factorial_gpu import ARMS


@torch.no_grad()
def run(path, file):
    torch.set_num_threads(1)
    expected = json.loads(Path("factor_result.json").read_text())
    if expected["archive_sha256"] != digest(Path(file).read_bytes()):
        raise ValueError("archive")
    _, val, test = split(raw(path), "cpu")
    out = {}
    with np.load(file, allow_pickle=False) as a:
        for k in ARMS:
            net = upload(a[k + "_chosen2161"], k).eval()
            logits = torch.cat(
                [net(x).flatten(0, 1) for r in (val, test) for x in r[0].split(64)]
            )
            gpu = torch.from_numpy(a[k + "_argmax2161"]).long()
            a2 = logits.topk(2, dim=1).values
            gap = a2[:, 0] - a2[:, 1]
            idx = torch.where(logits.argmax(1) != gpu)[0]
            details = []
            for i in idx.tolist():
                p = logits[i]
                details.append(
                    dict(
                        split="val" if i < 32768 else "test",
                        index=i % 32768,
                        cpu=int(p.argmax()),
                        gpu=int(gpu[i]),
                        cpu_top_two=float(gap[i]),
                        regret=float(p.max() - p[gpu[i]]),
                        rank_gpu=int((p > p[gpu[i]]).sum() + 1),
                    )
                )
            if len(idx) != expected["cpu"][k]["changed"]:
                raise ValueError("changed")
            out[k] = dict(
                minimum=float(gap.min()),
                below={
                    str(e): int((gap <= e).sum())
                    for e in [1.0e-6, 1.0e-5, 1.0e-4, 1.0e-3]
                },
                details=details,
            )
    return out


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), allow_nan=False, indent=1))
