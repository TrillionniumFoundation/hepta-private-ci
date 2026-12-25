"""Single-process timing rerun of the frozen validation targets."""
import argparse
import json

import numpy as np
import torch

from data import audio_bank,split
from study import fit, stamp

TARGET = {"pen":.65, "digits":.9, "audio":.75}


def repeat(parts, mode, method, seed, target):
    # One warm run on a small batch before timing. The first matching epoch
    # comes from the same trace as the fixed-budget comparison.
    fit([(x[:24],y[:24]) for x,y in parts],mode,method,seed,epochs=1)
    row = fit(parts,mode,method,seed)[1]
    hit = next((entry for entry in row["curve"] if entry[1] >= target),None)
    return dict(mode=mode,method=method,full=row["seconds"],hit=hit[2] if hit else None,
                hit_epoch=hit[0] if hit else None, accuracy=row["accuracy"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fsdd")
    args = parser.parse_args()
    torch.set_num_threads(1)
    bank = audio_bank(args.fsdd)
    for task,target in TARGET.items():
        for fold in range(6):
            parts = split(task,fold,bank)
            arms = [("dual","bp"),("dual","write"),("dual","head"),("tanh","write")]
            for i in np.random.default_rng(800+fold).permutation(len(arms)):
                record = repeat(parts,*arms[i],3100+fold,target)
                record.update(task=task,fold=fold,target=target)
                print(json.dumps(record),flush=True)
