"""Enumerate 65,536 coordinated ways of inheriting or resetting the two controls."""
from intervention import *
import csv
import hashlib
import json
import time


def enumerate_states(data, verbose=False):
    solved = []
    bank,reference=data['bank'],data['trace']
    if hashlib.sha256(Path("v10_inputs.npz").read_bytes()).hexdigest() != json.loads(Path("sources.json").read_text())["v10_inputs.npz"]:
        raise ValueError("Incorrect V10 archive")
    t = time.perf_counter()
    with open("prefix_counts.csv","w",newline="") as f:
        log = csv.writer(f)
        log.writerow(["path"]+[f"g{i}" for i in range(1,11)])
        for p in range(64):
            worker, sizes = replay(bank,p,reference)
            solved.append(worker)
            if verbose:
                print(p, round(time.perf_counter()-t,2), sizes, flush=True)
            log.writerow([p, *sizes])
    workers = np.stack(solved,axis=0)
    np.savez_compressed("workers.npz", workers=workers)
    return workers


if __name__ == "__main__":
    enumerate_states(np.load("v10_inputs.npz"), True)
