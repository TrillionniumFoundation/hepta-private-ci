"""Discard every original video and partition official validation by prior participants."""
from collections import defaultdict
import csv
import json
import os
from pathlib import Path
import zlib
import numpy as np
from action_inputs import VALIDATION
from semantic_inputs import PARTITION,digest,require,timestamp,chain,relation


def prepare(path,manifest,folder):
    os.umask(0o077)
    require(digest(path)==VALIDATION and digest(manifest)==PARTITION,'sources')
    rows=json.loads(manifest.read_bytes())['inputs']
    people={r['participant_id'] for r in rows}
    remove={r['id'] for r in rows}
    catalog=defaultdict(lambda:defaultdict(list))
    with path.open(newline='',encoding='utf8') as f:
        for r in csv.DictReader(f):
            k=r['video_id']
            if k in remove:
                continue
            item=(timestamp(r['start_timestamp']),timestamp(r['stop_timestamp']),
                  r['narration_id'],int(r['verb_class']),int(r['noun_class']))
            require(min(item[-2:])>=0,'codes')
            catalog[r['participant_id']][k].append(item)
    folder.mkdir(mode=0o700)
    report=dict(manifest=PARTITION,source=VALIDATION,groups={})
    for name,expected in [('additional',44),('original',86)]:
        keys=sorted(p for p in catalog if (p in people)==(name=='original'))
        counts=np.zeros((len(keys),256,16,16),dtype='<i4')
        videos=0
        for i,p in enumerate(keys):
            for events in catalog[p].values():
                videos+=1
                seq=chain(events)
                for t in range(len(seq)-7):
                    counts[(i,)+relation(seq[t:t+8])]+=1
        require(len(keys)==16 and videos==expected,'source split')
        counts=counts[counts.sum((1,2,3))>0]
        output=folder/(name+'.z')
        with output.open('xb') as f:
            f.write(zlib.compress(counts.tobytes(),level=9))
        report['groups'][name]=dict(people=len(counts),excluded=len(keys)-len(counts),
                samples=int(counts.sum()),videos=videos,bytes=output.stat().st_size,sha=digest(output))
    with (folder/'proper-inputs.json').open('x') as f:
        print(json.dumps(report,sort_keys=True,indent=2),file=f)
    print(report)


if __name__=='__main__':
    import sys
    prepare(*(Path(v) for v in sys.argv[1:]))
