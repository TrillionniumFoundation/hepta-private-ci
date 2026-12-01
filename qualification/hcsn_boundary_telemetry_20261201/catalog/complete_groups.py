"""Close first-pool duplicate groups through all records before model selection."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import defaultdict
import numpy as np


def main():
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True)
    p.add_argument('--all-inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    source=json.loads((a.inputs/'manifest.json').read_text())
    full={r['handle']:r for r in json.loads((a.all_inputs/'manifest.json').read_text())}
    info=json.loads((a.inputs/'inputs.json').read_text())
    by={r['handle']:r for r in source}
    groups=defaultdict(list)
    for r in source:
        groups[full[r['handle']]['group']].append(r)
    priority={'train':0,'dev':1,'test':2};changes=[]
    for group,records in groups.items():
        reps=[r for r in records if r['representative']]
        keep=min(reps,key=lambda r:(priority[r['split']],hashlib.sha256(r['handle'].encode()).hexdigest()))
        for r in records:
            if r['representative'] and r is not keep:
                changes.append(dict(removed=r['handle'],old_split=r['split'],kept=keep['handle'],new_split=keep['split']))
            r.update(representative=r is keep,split=keep['split'],group=keep['handle'])
    ids=[i for i,h in enumerate(info['representatives']) if by[h]['representative']]
    handles=[info['representatives'][i] for i in ids]
    split=[by[h]['split'] for h in handles]
    counts=[split.count(s) for s in ('train','dev','test')]
    assert split==['train']*counts[0]+['dev']*counts[1]+['test']*counts[2]
    assert len(changes)==1 and counts==[1024,218,220]
    with np.load(a.inputs/'descriptors.npz') as f:
        x=f['x'][ids];timing=f['times'][ids]
    np.savez_compressed(a.out/'descriptors.npz',x=x,times=timing)
    info.update(unique_products=len(ids),split_counts=counts,representatives=handles,
                decode_descriptor_s_by_split=[float(t.sum()) for t in np.split(timing,np.cumsum(counts)[:-1])],
                descriptor_sha256=hashlib.sha256(x.astype('<f8').tobytes()).hexdigest(),
                through_all_catalog_changes=changes)
    (a.out/'inputs.json').write_text(json.dumps(info,indent=2)+'\n')
    (a.out/'manifest.json').write_text(json.dumps(source,ensure_ascii=False,separators=(',',':'))+'\n')
    print(counts,changes)


if __name__=='__main__':main()
