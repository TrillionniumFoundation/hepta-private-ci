"""Fixed +0.5 bigram reference, no target-dependent hyperparameter selection."""
from pathlib import Path
import json
from statistics import median
import sys
from time import perf_counter, process_time

from train import np, read, V, T, data


def fit(x):
    idx = V*x[:-1].astype(np.int64)+x[1:]
    n = np.bincount(idx,minlength=V*V).reshape(V,V)
    if int(n.max()) >= 2**32 or n.sum() != len(x)-1:
        raise ValueError("invalid bigram table")
    return n.astype(np.uint32)


def bpc(count, x):
    def score(rows):
        return -np.log2((count[rows[:,:T],rows[:,1:]]+.5) /
                        (count.sum(1)[rows[:,:T]]+.5*V)).mean(1)
    return score(x)


def main(path):
    x, valid, test, parts = read(path)
    bpc(fit(x),valid)
    wall, cpu = [], []
    for _ in range(9):
        start, t = perf_counter(), process_time()
        model = fit(x)
        val = bpc(model,valid).mean()
        cpu.append(process_time()-t)
        wall.append(perf_counter()-start)
    z = bpc(model,test)
    print(json.dumps(dict(hash=data.HASH,parts=parts,train_tokens=len(x)-1,
                          test_tokens=len(test)*T,bytes=model.nbytes,
                          batches=9,wall_s=median(wall),cpu_s=median(cpu),val=float(val),
                          bpc=float(z.mean()),chunks=[float(s.mean()) for s in np.array_split(z,15)]),
                     allow_nan=False,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
