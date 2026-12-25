"""Print fold summaries from study.py."""
import json
import sys
from pathlib import Path
from statistics import mean,median
d = json.loads(Path(sys.argv[1] if len(sys.argv)>1 else 'qvi_edit.json').read_text())
print(d['lut'])
for tag, information in d['models'].items():
    print(tag,information['parity'],information['full_replay_ms'],information['train_fold_design_ms'])
    folds=information['folds']
    for row in zip(*(f['ordinary'] for f in folds)):
        print(row[0]['method'],round(mean(i['acc'] for i in row)*100,3),round(median(i.get('solve_ms',0.) for i in row),3), round(mean(i.get('ratio',1.) for i in row),5), [round(i['acc']*299) for i in row])
    log = [f['continual'] for f in folds]
    print('cumulative error',max(j['max_weight_error'] for j in log))
    for key in ['cumulative','last_only','gradient_latest']:
        print(key,{name:mean(i[key][name] for i in log) for name in ('final_macro','ms','forgetting')})
    log=[f['edits'] for f in folds]
    for k in log[0]:
        if k!='outcomes':
            print(k, median(r[k] for r in log), max(r[k] for r in log))
    for k in log[0]['outcomes']:
        print(k,{name:mean(i['outcomes'][k][name] for i in log) for name in log[0]['outcomes'][k]})
