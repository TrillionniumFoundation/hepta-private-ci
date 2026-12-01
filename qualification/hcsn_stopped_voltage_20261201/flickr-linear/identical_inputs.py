"""Query-side grouping and uniform random retrieval for the original held panel."""
import argparse
import json
from collections import Counter
from math import comb
from pathlib import Path
import numpy as np
from linear_cca import inputs, PAIRS


def run(source):
    views=inputs(source)
    grouped=[]
    for array,cut in zip(views,[7000,35000,35000]):
        v=np.asarray(array[cut:],dtype=np.float32)
        _,inverse,counts=np.unique(v,axis=0,return_inverse=True,return_counts=True)
        grouped.append((inverse.reshape(-1),counts))
    out={}
    for role,i,j in PAIRS:
        ids,counts=grouped[i]
        nq,ng=len(ids),len(grouped[j][0])
        positives=5 if i==0 else 1
        target=np.arange(nq)//5 if j==0 else np.arange(nq)
        grouped_targets=[Counter() for _ in counts]
        for lab,g in zip(target,ids):grouped_targets[g][int(lab)]+=1
        result={}
        for k in (1,10):
            possible=sum(sum(v for _,v in g.most_common(k)) for g in grouped_targets)
            result[str(k)]={'query_collision_upper':possible/nq,
                'random_gallery_recall':1.-comb(ng-positives,k)/comb(ng,k)}
        out[role]=result
    return dict(roles=out, modality_query_summary={
        name:dict(n=len(ix),unique=len(counts),max_multiplicity=int(max(counts)),
            extra_duplicates=int(len(ix)-len(counts))) for name,(ix,counts) in zip(
                ('image','speech','text'),grouped)},
        aggregate_uniform_R1=float(np.mean([val['1']['random_gallery_recall'] for val in out.values()])),
        aggregate_uniform_R10=float(np.mean([val['10']['random_gallery_recall'] for val in out.values()])))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path)
    print(json.dumps(run(p.parse_args().source),indent=2))
