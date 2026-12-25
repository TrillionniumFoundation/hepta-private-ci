"""Sensitivity to faster Adam baselines, same seed-specific batches."""
from .latency import SEEDS, run
import csv
from pathlib import Path

rows=[]
for rate in (.01, .03, .001):
    for seed in SEEDS:
        rec=run(seed,'hx','adam',rate)
        rec['learning_rate']=rate
        print(rate,seed,rec['0.3_s'],rec['final_acc'],flush=True)
        rows.append(rec)
        with (Path(__file__).parent/'results/rates.csv').open('w',newline='') as fp:
            wr=csv.DictWriter(fp,list(rec));wr.writeheader();wr.writerows(rows)
