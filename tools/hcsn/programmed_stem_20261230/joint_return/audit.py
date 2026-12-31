"""Independent consistency audit for aggregate evidence. Does not touch a desktop."""
from pathlib import Path
from hashlib import sha256
import json
import re

HERE=Path(__file__).resolve().parent
NAMES=('old','new')
STATE=('wait','held','void')
DIGIT='zero one two three four five six seven eight nine'.split()


def need(condition):
    if not condition:
        raise ValueError('evidence inconsistency')


def audit(stats,media):
    need(stats['cleanup'] and len(stats['ledger_rows'])==stats['source_rows']==8)
    need(len(media)==stats['media_checked']==48 and stats['actions']=={'formulas':8,'undo':8})
    need(stats['av_faults_detected']==[48,48,48])
    unique={}
    cursor=0
    restored=0
    for card,src,triplet in stats['ledger_rows']:
        serial,kind,x,d,n=map(int,card)
        values=[x+d*i if kind<2 else x*d**i for i in range(n)]
        amount=sum(values) if kind in (0,2) else values[-1]
        need(len(triplet)==3 and triplet[0][0]==triplet[2][0])
        need(triplet[0][2]==triplet[2][2]!=triplet[1][2] and len(src)==64)
        restored+=1
        for stage,(cell,wire,view) in enumerate(triplet):
            due=amount if stage else 0
            need(cell==f'{serial}{amount if stage==1 else 0:03}')
            need(wire==f'{stage+1}{serial:04}000{card[1:]}0999{due:04}')
            need(re.fullmatch('[0-9a-f]{64}',view))
            words=' '.join([STATE[stage]]+[DIGIT[int(c)] for c in str(due)])
            for version in NAMES:
                v,goal,wide,fmt,frames,sounded,faults,key=media[cursor]
                cursor+=1
                need(goal==words and version==v and 0<sounded<frames and faults==[1,1,1])
                need(re.fullmatch('[0-9a-f]{64}',key))
                unique.setdefault((v,goal),[key,wide,fmt])
                need(unique[(v,goal)]==[key,wide,fmt])
    distinct={}
    for v in NAMES:
        examples=[(goal,w,f) for (tag,goal),(_,w,f) in unique.items() if tag==v]
        distinct[v]=dict(n=len(examples),wide=sum(w==t for t,w,f in examples),
                         format=sum(f==t for t,w,f in examples))
        for state in ('all',*STATE):
            rows=[r for r in media if r[0]==v and (state=='all' or r[1].split()[0]==state)]
            need(stats['asr'][v][state]==dict(n=len(rows),wide=sum(r[1]==r[2] for r in rows),
                                              format=sum(r[1]==r[3] for r in rows)))
    held=[r for r in media if r[1].startswith('held ')]
    pairs=[(a,b) for i,a in enumerate(held) for j,b in enumerate(held) if i!=j and a[0]==b[0]]
    equal=sum(a[7]==b[7] for a,b in pairs)
    need(len(pairs)==stats['cross_order']['trials'] and equal==stats['cross_order']['labels_equal'])
    return dict(unique_prompts=distinct,exact_aliases=equal,pairs=len(pairs),restored=restored)


if __name__=='__main__':
    stats=json.loads((HERE/'REPORT.json').read_text())
    media=json.loads((HERE/'MEDIA.json').read_text())
    print(json.dumps(audit(stats,media),sort_keys=True,indent=1))
