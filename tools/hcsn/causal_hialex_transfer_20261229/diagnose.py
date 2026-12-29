"""Post-hoc sensitivity checks only. No model-selection use, no plaintext output."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import numpy as np
from trial import frozen,GROUPS,ARMS,verified,development,need,sha


def spans(b):
    return {b[i:i+64] for i in range(len(b)-63)}


def naming(blocks):
    declarations=[]
    labels=[]
    for b in blocks:
        declarations.extend(re.findall(rb'(?m)^  ([A-Za-z_][A-Za-z_0-9]*):[A-Za-z_0-9]+ = ',b))
        labels.extend(re.findall(rb'(?m)^block ([A-Za-z_][A-Za-z_0-9]*)\(',b))
    return dict(observed_declarations=len(declarations),
                numeric_variables=sum(bool(re.fullmatch(rb'v[0-9]+',s)) for s in declarations),
                observed_blocks=len(labels),
                numeric_blocks=sum(bool(re.fullmatch(rb'b[0-9]+',s)) for s in labels))


def summarize_loss(x):
    if not len(x):return None
    avg=x.mean(0)
    return dict(windows=len(x),mix=float(avg[0]),ppmc=float(avg[3]),ppmd=float(avg[4]),
                direct_delta=float(avg[5]-avg[0]))


def run(cache,dev,result):
    roster=frozen()['groups']
    previous=[b for _,rows in development(dev) for b in rows]
    devset=set()
    for b in previous:devset.update(spans(b))
    all_files={}
    for g in GROUPS:
        all_files[g]=[verified(cache,row) for row in roster[g]['files']]
    report=json.loads((result/'report.json').read_bytes())
    diagnostics=dict(development=naming(previous))
    with np.load(result/'panel.npz',allow_pickle=False) as panel:
        for g,other in zip(GROUPS,reversed(GROUPS),strict=True):
            files=all_files[g]
            peer=set()
            for rows in all_files[other]:
                for b in rows:peer.update(spans(b))
            library=Counter()
            for rows in files:
                for b in rows:library.update(spans(b))
            collisions=[]
            for rows in files:
                for b in rows:
                    parts=spans(b)
                    collisions.append((not parts.isdisjoint(devset),not parts.isdisjoint(peer),
                                       any(library[v]>1 for v in parts)))
            mask=np.array(collisions,bool)
            a=panel[g]
            need(sha(a.tobytes())==report['groups'][g]['loss_sha256'],'identity')
            tail=a[:,:,3].reshape(-1,len(ARMS))
            diagnostics[g]=dict(naming=naming([b for row in files for b in row]),windows=len(mask),
                 shared_64_development=int(mask[:,0].sum()),shared_64_other_repo=int(mask[:,1].sum()),
                 shared_64_within_repo=int(mask[:,2].sum()),
                 tail_no_match_to_any=summarize_loss(tail[~mask.any(1)]),
                 tail_any_match=summarize_loss(tail[mask.any(1)]),
                 tail_no_development_match=summarize_loss(tail[~mask[:,0]]))
    return diagnostics


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache',type=Path)
    p.add_argument('prior',type=Path)
    p.add_argument('result',type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.cache,args.prior,args.result),sort_keys=True,indent=2))
