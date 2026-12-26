"""Secondary interleaved local timing after seeing large whole-table variation."""
import audit as a
from circuit import HERE,sha256,json,decide
import numpy as np
import time


def main():
    w,_ = a.freeze()
    rows = list(a.fit.cases())
    block = 128
    rounds = 5
    rng = np.random.default_rng(53419987324)
    rng.shuffle(rows)
    rows = rows[:32768]
    times = {k:np.zeros((rounds,len(rows)//block)) for k in a.MODELS}
    for r in range(rounds):
        rng.shuffle(rows)
        for j in range(len(rows)//block):
            batch = rows[block*j:block*(j+1)]
            for key in rng.permutation(a.MODELS):
                theta = w[key]
                t0 = time.process_time_ns()
                for row in batch:
                    decide(theta,row)
                times[key][r,j] = (time.process_time_ns()-t0)/block/1000
    output = {}
    for key,m in times.items():
        output[key] = dict(round_us=m.mean(axis=1).tolist(),median_block_us=float(np.median(m)),
                           paired_block_median_vs_rule=float(np.median(m-times['rule'])),
                           slower_than_rule_fraction=float((m>times['rule']).mean()))
    print(json.dumps(dict(seed=53419987324,rounds=rounds,n=len(rows),block=block,
                          weights=a.ev.digest(w),timing=output,
                          source=sha256((HERE/'micro.py').read_bytes()).hexdigest()),sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
