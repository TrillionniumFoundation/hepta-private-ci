"""Disjoint shorter annotated windows. Never export their captions or participant-level files."""
import csv
import json
import os
from fractions import Fraction as F
from pathlib import Path
from semantic_inputs import ANNOTATIONS,PARTITION,digest,timestamp
from action_inputs import VALIDATION
from window_control import require

WINDOW=F(1,2)
GUARD=F(1,10)
ORIGINAL='69c1ca2afe68b6a882ab420fdb98449cfae6510a7d25fd5ff878631c55e7c5cb'


def generate(root,manifest,previous,dest):
    os.umask(0o077)
    require(digest(manifest)==PARTITION and digest(previous)==ORIGINAL,'sources')
    videos=json.loads(manifest.read_bytes())['inputs']
    old=json.loads(previous.read_bytes())
    ids={v['id']:i for i,v in enumerate(videos)}
    candidate=[[] for v in videos]
    for split,pin in [('train',ANNOTATIONS),('validation',VALIDATION)]:
        folder=root/('EPIC_100_'+split+'.csv')
        require(digest(folder)==pin,'annotations')
        with folder.open(newline='',encoding='utf8') as f:
            for r in csv.DictReader(f):
                if r['video_id'] not in ids:
                    continue
                i=ids[r['video_id']]
                begin,end=map(timestamp,(r['start_timestamp'],r['stop_timestamp']))
                if WINDOW<=end-begin<1:
                    require(r['participant_id']==videos[i]['participant_id'],'person')
                    candidate[i].append(((begin+end-WINDOW)/2,r['narration']))
    chosen=[]
    for i,items in enumerate(candidate):
        banned=[(F(r['begin']),F(r['begin'])+1) for r in old[i]]
        banned.append((F(videos[i]['window_start_seconds_exact']),F(videos[i]['window_end_seconds_exact'])))
        group=[]
        for start,t in sorted(items,key=lambda x:x[0]):
            if any(j<start+WINDOW+GUARD and k>start-GUARD for j,k in banned):
                continue
            require(t.strip() and 0<len(t.encode())<=256,'text')
            group.append(dict(begin=str(start),text=t))
            banned.append((start,start+WINDOW))
        chosen.append(group)
    groups=[chosen[:8],chosen[8:]]
    require([sum(map(len,s)) for s in groups]==[12,6] and
            [sum(bool(v) for v in s) for s in groups]==[6,2],'cohort')
    with dest.open('x') as f:
        print(json.dumps(chosen,sort_keys=True,separators=(',',':')),file=f)
    print(digest(dest))


if __name__=='__main__':
    import sys
    generate(*(Path(x) for x in sys.argv[1:]))
