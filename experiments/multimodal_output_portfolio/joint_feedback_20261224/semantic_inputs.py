"""Local EPIC-KITCHENS-100 annotation preparation. See SEMANTIC.md for source and license."""
import argparse
from collections import defaultdict
import csv
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import zlib
import numpy as np

from window_control import require

ANNOTATIONS="a3a7ef2e397bd8af12bd0496b09d61b1f2c1f3f6e1726fa86af50a27f4855e87"
PARTITION="4a2ce6b530dfd3f3624cbddba3d5aeb203b70f5a24b1c02b89ac6fb7ecca3e7a"


def timestamp(s):
    h,m,v=s.split(':')
    return int(h)*3600+int(m)*60+Fraction(v)


def code(bits):
    return sum(int(b)<<k for k,b in enumerate(bits))


def relation(seq):
    a,b,c,d,e,f,g,h=seq
    x=code(e[j]==prev[j] for prev in (d,c,b,a) for j in (0,1))
    s=code([f[0]==e[0],f[1]==e[1],
            f[0] in {v[0] for v in seq[:4]},f[1] in {v[1] for v in seq[:4]}])
    y=code(e[j]==future[j] for future in (g,h) for j in (0,1))
    return x,s,y


def chain(actions):
    end=None
    seq=[]
    for start,stop,_,v,n in sorted(actions):
        if stop>start and (end is None or start>=end):
            seq.append((v,n))
            end=stop
    return seq


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(annotations,manifest,folder):
    os.umask(0o077)
    require(digest(annotations)==ANNOTATIONS and digest(manifest)==PARTITION,"source")
    seen={r['participant_id'] for r in json.loads(manifest.read_bytes())['inputs']}
    people=defaultdict(lambda:defaultdict(list))
    count=0
    with annotations.open(newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            v,n=int(row['verb_class']),int(row['noun_class'])
            require(v>=0 and n>=0,"annotation")
            event=(timestamp(row['start_timestamp']),timestamp(row['stop_timestamp']),
                   row['narration_id'],v,n)
            people[row['participant_id']][row['video_id']].append(event)
            count+=1
    require(count==67217 and len(seen)==16 and len(people)==32,"rows")
    folder.mkdir(mode=0o700)
    record=dict(annotations=ANNOTATIONS,manifest=PARTITION,rows=count,groups={})
    for split,must in (('train',15),('eval',17)):
        ids=sorted(k for k in people if (k in seen)==(split=='train'))
        require(len(ids)==must,"subjects")
        hist=np.zeros((len(ids),256,16,16),dtype='<i4')
        videos,selected=0,0
        for i,u in enumerate(ids):
            for events in people[u].values():
                videos+=1
                seq=chain(events)
                selected+=len(seq)
                for t in range(len(seq)-7):
                    hist[(i,)+relation(seq[t:t+8])]+=1
        n=hist.sum((1,2,3))
        require(n.min()>0 and (hist>=0).all(),"empty")
        path=folder/(split+'.z')
        with path.open('xb') as f:
            f.write(zlib.compress(hist.tobytes(),level=9))
        record['groups'][split]=dict(people=len(ids),videos=videos,selected=selected,
            samples=int(n.sum()),sha=digest(path),bytes=path.stat().st_size)
    with (folder/'summary.json').open('x') as f:
        print(json.dumps(record,indent=2,sort_keys=True),file=f)
    print(record)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('annotations','manifest','folder'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    prepare(a.annotations,a.manifest,a.folder)
