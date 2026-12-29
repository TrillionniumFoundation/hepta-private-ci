"""Descriptive sensitivity only. Do not refit or change the forward stream."""
import argparse
from pathlib import Path
from collections import defaultdict
from statistics import mean
from history import HERE,save,load,check

COMPARE=(('edited','count_dual'),('edited','temperature'),('edited','count_mix'),
         ('edited','frozen_correction'),('edited','pole_correction'),('guarded','count_dual'))


def analyze():
    records=load(HERE/'report.json')['files']
    result={}
    check(len(records)==147,'complete stream required')
    for subset in ('all','kept'):
        table={}
        for a,b in COMPARE:
            diff={i:r['nll'][a]-r['nll'][b] for i,r in enumerate(records.values())
                  if subset=='all' or r['status']=='kept'}
            groups=defaultdict(list)
            for i,name in enumerate(records):
                if i in diff:
                    family=Path(name).stem.split('_')[0]
                    groups[family].append(diff[i])
            omit=[mean(d for i,d in diff.items() if not first<=i<first+16)
                  for first in range(len(records)-15)]
            families=[mean(v) for v in groups.values()]
            table[a+'__'+b]=dict(file_mean=mean(diff.values()),family_count=len(families),
                family_mean=mean(families),families_better=sum(d<0 for d in families),
                omit16=[min(omit),max(omit)],worst_file=max(diff.values()),best_file=min(diff.values()))
        result[subset]=table
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--new',type=Path)
    dest=p.parse_args().new
    result=analyze()
    if dest:
        save(dest,result)
    else:
        check(result==load(HERE/'blocks.json'),'blocked sensitivity')
        print('verified sensitivity')
