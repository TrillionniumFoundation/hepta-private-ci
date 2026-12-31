"""Reproduce diagnostic arithmetic, serialize hand trials or verify one sealed physical run."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import numpy as np
import dual
from cards import HERE,deck,phrase,DIGITS,STATES
from speech import require


def trials():
    from survey import baseline,Listener
    from craft import edit,refine,held_trial,air
    cases=deck(False)
    out={}
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        l=Listener(folder)
        for variant in range(15):
            h=baseline()
            fn=(edit if variant<=3 else refine if variant<=8 else held_trial)
            fn(h,variant)
            test=cases if variant<9 else cases[1::4]
            indices=range(14) if variant<=3 else [5,9,11,13] if variant<=8 else [11]
            sentences=[l.decode(air(h.emit(w).pcm,36),'wide',16000) for w,t in test]
            words=[l.decode(air(np.pad(h.utter(k),3200),36),'wide',16000) for k in indices]
            out[f'{variant:02d}']=dict(phrases=sentences,tokens=words)
    return out


def alignment(goal,hypothesis):
    # Unit cost. Deterministic tie priority: align pair, omit reference, insert observed.
    a=goal.split()
    b=hypothesis.split()
    table={(0,0):(0,[])}
    for i in range(len(a)+1):
        for j in range(len(b)+1):
            if not i and not j:
                continue
            pool=[]
            if i and j:
                d,v=table[i-1,j-1]
                flag='match' if a[i-1]==b[j-1] else 'replace'
                pool.append((d+(flag!='match'),v+[(flag,a[i-1],b[j-1])]))
            if i:
                d,v=table[i-1,j]
                pool.append((d+1,v+[('omit',a[i-1],'')]))
            if j:
                d,v=table[i,j-1]
                pool.append((d+1,v+[('insert','',b[j-1])]))
            table[i,j]=min(pool,key=lambda v:v[0])
    return table[len(a),len(b)][1]


def posthoc():
    from collections import Counter
    out={}
    for branch in ('main','other','lm'):
        data=json.loads((HERE/(branch.upper()+'.json')).read_bytes())
        for k,texts in data['text'].items():
            edits=Counter()
            omitted=Counter()
            exact_by_size=Counter()
            for ref,hyp in zip(data['reference'],texts,strict=True):
                exact_by_size[str(len(ref.split())-1)]+=int(ref==hyp)
                for op,original,observed in alignment(ref,hyp):
                    edits[op]+=1
                    if op=='omit':
                        omitted[original]+=1
            out[k]=dict(align=edits,omitted=omitted,by_digit_count=exact_by_size)
    return out


def rebuild():
    import pack,speech
    require(pack.build()==speech.checked(speech.encode()))
    return pack.report()


def result(which):
    dual.verify()
    if which=='survey':
        from survey import run
        return run()
    if which=='develop':
        from assess import testpage,run
        return run(testpage(),False,'main')
    if which=='trials':
        return trials()
    if which=='aligned':
        return posthoc()
    if which=='payload':
        return rebuild()
    return dual.test(which)


if __name__=='__main__':
    key=sys.argv[1]
    require(key in ('views','main','other','lm','integrity','linked','survey','develop',
                    'trials','aligned','payload'))
    (HERE/'.scratch').mkdir(exist_ok=True)
    checked=result(key)
    expected=json.loads((HERE/(key.upper()+'.json')).read_bytes())
    require(expected==checked)
    print(key,'ok')
