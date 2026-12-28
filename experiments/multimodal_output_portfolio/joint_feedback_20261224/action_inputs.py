"""Select whole-second annotated actions without a bank overlap. See ACTIONS.md."""
import csv
from fractions import Fraction
import json
import os
from pathlib import Path
from semantic_inputs import PARTITION,ANNOTATIONS,timestamp,digest
from window_control import require

VALIDATION='35f7932ba0a1127a96cac215a98d35398946f343e3cea9ad6688ed17eee9d75d'


def select(root,manifest,out):
    os.umask(0o077)
    require(digest(manifest)==PARTITION,'manifest')
    frames=json.loads(manifest.read_bytes())['inputs']
    indices={q['id']:i for i,q in enumerate(frames)}
    events=[[] for _ in indices]
    for block,sha in [('train',ANNOTATIONS),('validation',VALIDATION)]:
        path=root/('EPIC_100_'+block+'.csv')
        require(digest(path)==sha,'actions')
        with path.open(newline='',encoding='utf8') as f:
            for r in csv.DictReader(f):
                name=r['video_id']
                if name not in indices:
                    continue
                i=indices[name]
                q=frames[i]
                a=timestamp(r['start_timestamp'])
                b=timestamp(r['stop_timestamp'])
                left=Fraction(q['window_start_seconds_exact'])
                right=Fraction(q['window_end_seconds_exact'])
                if b-a<1 or not (b<=left or a>=right):
                    continue
                text=r['narration']
                require(0<len(text.encode())<=256 and text.strip() and
                        r['participant_id']==q['participant_id'],'event')
                events[i].append(dict(begin=str((a+b-1)/2),text=text))
    for e in events:
        e.sort(key=lambda r:Fraction(r['begin']))
    counts=[sum(len(x) for x in g) for g in (events[:8],events[8:])]
    require(len(events)==16 and all(events) and counts==[36,37],'cohort')
    with out.open('x') as f:
        print(json.dumps(events,sort_keys=True,ensure_ascii=True,separators=(',',':')),file=f)
    print('counts',counts,'digest',digest(out))


if __name__=='__main__':
    import sys
    select(*(Path(x) for x in sys.argv[1:]))
