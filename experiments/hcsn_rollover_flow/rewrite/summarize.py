"""Combine per-prefix and per-seed records. Only online updates are timed."""
import csv,sys
from collections import defaultdict
from pathlib import Path
from statistics import mean,median

base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent


def read(name):
    with (base/name).open() as f:
        return list(csv.DictReader(f))


def write(name,rows):
    with (base/name).open('w',newline='') as f:
        wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        wr.writeheader()
        for row in rows:
            wr.writerow({k:f'{v:.10g}' if isinstance(v,float) else v for k,v in row.items()})


raw=read('updates.csv')
summary=[]
by=defaultdict(list)
for row in raw:
    by[row['order'],row['method']].append(row)
for (order,method),rows in sorted(by.items()):
    final=[r for r in rows if r['step']=='8']
    total=defaultdict(float)
    cpu=defaultdict(float)
    for r in rows:
        total[r['seed']]+=float(r['wall_ms'])
        cpu[r['seed']]+=float(r['cpu_ms'])
    summary.append(dict(order=order,method=method,seeds=len(final),update_wall_ms=median(total.values()),
        update_cpu_ms=median(cpu.values()),with_warmup_wall_ms=median(total[r['seed']]+float(r['warm_ms']) for r in final),
        test_acc=mean(float(r['test_acc']) for r in final),test_mse=mean(float(r['test_mse']) for r in final),
        validation_disagreements=sum(int(r['disagreements']) for r in final),
        validation_logit_rmse=mean(float(r['val_logits_rmse']) for r in final),
        mean_rel_w1=mean(float(r['rel_w1']) for r in final),mean_rel_w2=mean(float(r['rel_w2']) for r in final),
        mean_rel_head=mean(float(r['rel_head']) for r in final),
        max_prefix_rel=max(float(r[k]) for k in ('rel_w1','rel_w2','rel_head') for r in rows)))
write('summary.csv',summary)
print('warm error',max(float(r['warm_error']) for r in raw))
print('periodic checkpoint',max(float(r[k]) for k in ('rel_w1','rel_w2','rel_head') for r in raw
                                 if r['method']=='periodic' and r['step'] in ('3','6')))
if (base/'rank.csv').exists():
    groups=defaultdict(list)
    for r in read('rank.csv'):
        groups[int(r['batch']),r['method']].append(r)
    output=[]
    for (size,method),items in sorted(groups.items()):
        output.append(dict(batch=size,method=method,seeds=len(items),
            wall_ms=median(float(i['wall_ms']) for i in items),
            cpu_ms=median(float(i['cpu_ms']) for i in items),
            max_rel_head=max(float(i['rel_head']) for i in items),
            test_mse=mean(float(i['test_mse']) for i in items),
            test_acc=mean(float(i['test_acc']) for i in items)))
    write('rank_summary.csv',output)
