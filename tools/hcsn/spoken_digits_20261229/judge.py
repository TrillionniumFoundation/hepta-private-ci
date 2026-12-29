"""Evaluate sealed decisions without importing any acoustic pipeline or the true speaker in inference."""
from hashlib import sha256
import json, sys
from pathlib import Path

NAMES=['george','jackson','lucas','nicolas','theo','yweweler']
SIZES=['0.1B','0.5B','1B']
CONTROLS=['original','raw','smooth','nearest','dtw']


def need(x):
    if not x:
        raise ValueError('frozen digit evaluation contract')


def score(idx,pred):
    data=json.loads(idx)
    entries=[t[0].split('_') for t in data['rows']]
    split=[]
    for s in NAMES:
        for b in range(10):
            ids=[j for j,(c,n,_) in enumerate(entries) if n==s and int(c)==b]
            need(len(ids)==(12 if s in NAMES[:4] else 6))
            split.extend(ids[-6:])
    obj=json.loads(pred)
    need(obj['order']==split and len(set(split))==360)
    y=[int(entries[i][0]) for i in split]
    speaker=[entries[i][1] for i in split]
    candidates=obj['predictions']
    need(set(candidates)==set(SIZES+CONTROLS))
    summary={}
    for key,v in candidates.items():
        need(len(v)==len(y) and all(type(k)==int and k in range(10) for k in v))
        ok=[a==b for a,b in zip(y,v,strict=True)]
        matrix={}
        for label,ran in [('same',range(240)),('cross',range(240,360))]:
            m=[[0]*10 for _ in range(10)]
            for i in ran:
                m[y[i]][v[i]]+=1
            matrix[label]=m
        counts={s:sum(z for z,t in zip(ok,speaker,strict=True) if t==s) for s in NAMES}
        summary[key]=dict(correct=counts,same=sum(ok[:240]),cross=sum(ok[240:]),matrix=matrix)

    def compare(a,b):
        va,vb=candidates[a],candidates[b]
        diffs=[int(x==r)-int(z==r) for x,z,r in zip(va,vb,y,strict=True)]
        groups={s:sum(z for z,t in zip(diffs,speaker,strict=True) if t==s) for s in NAMES}
        cross=diffs[240:]
        return dict(same=sum(diffs[:240]),cross=sum(cross),speakers=groups,
               gain=cross.count(1),lost=cross.count(-1),unchanged=cross.count(0),
               passed=sum(cross)>=3 and sum(diffs[:240])>=-2 and min(groups[s] for s in NAMES[4:])>=0)

    decisions={}
    for i,size in enumerate(SIZES):
        enough=min(summary[size]['correct'][s] for s in NAMES[4:])>=30
        comp={b:compare(size,b) for b in CONTROLS+SIZES[:i]}
        decisions[size]=dict(level=enough,controls_passed=enough and all(comp[b]['passed'] for b in CONTROLS),
           expansion_passed=(enough and all(comp[b]['passed'] for b in SIZES[:i])) if i else None,
           comparisons=comp)
    return dict(index=sha256(idx).hexdigest(),sealed=sha256(pred).hexdigest(),counts=summary,decisions=decisions)


if __name__=='__main__':
    doc=Path(__file__).resolve().parents[3]/'research/hcsn_spoken_digits_20261229'
    path=Path(sys.argv[1]) if len(sys.argv)>1 else doc
    print(json.dumps(score((doc/'INDEX.json').read_bytes(),(path/'PREDICTIONS.json').read_bytes()),
                     sort_keys=True,indent=2))
