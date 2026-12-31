"""Independent utterances, paired recheck and a second complete local replay."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cases import (REGISTER,UNSEEN,TEST,OUTSIDE,KINDS,condition,enrollment,text,
                   synth,stamp,BASE)
from cochlea import frames
from controls import Controls,tiny_audit
from paths import agreement,strongest
from acoustic import Hearing,field,q24,spans
from listen import PIN
from image import restore,stage
from reply import Reply


def take(acc,words,truth):
    acc['correct']+=int(words==truth)
    acc['wrong']+=int(bool(words) and words!=truth)
    acc['refused']+=int(not words)


def frontier(rows,key):
    # Counterfactual budget ceilings only, never used by the decoder.
    block={}
    for truth,arms in rows:
        x=arms[key]
        if not x.words:
            continue
        bucket=block.setdefault(x.confidence,[0,0])
        bucket[int(x.words!=truth)]+=1
    out=[]
    for limit in (0,1,2,4):
        count=errors=0
        for value in sorted(block,reverse=True):
            good,bad=block[value]
            if errors+bad>limit:
                break
            count+=good
            errors+=bad
        out.append(count)
    return out


def reports(rows):
    armNames=rows[0][1].keys()
    counters={k:Counter() for k in (*armNames,'v1Local','v1RawLocal','local','loose','cautious')}
    diff=Counter()
    examples=[]
    for truth,arm in rows:
        for k,v in arm.items():
            counters[k]['topExact']+=int(v.words==truth)
            take(counters[k],v.admit(.07),truth)
        x=arm['primary']
        y=arm['v1']
        for key,d in [('v1Local',y),('v1RawLocal',arm['v1Raw']),('local',x)]:
            take(counters[key],d.words if d.local>=0 else (),truth)
        take(counters['loose'],x.admit(.05),truth)
        take(counters['cautious'],x.admit(.11),truth)
        first=y.words if y.local>=0 else ()
        now=x.admit(.07)
        diff['rescued']+=int(first!=truth and now==truth)
        diff['lost']+=int(first==truth and now!=truth)
        diff['removedFalse']+=int(bool(first) and first!=truth and (not now or now==truth))
        diff['introducedFalse']+=int(bool(now) and now!=truth and (not first or first==truth))
        if now and now!=truth:
            examples.append([text(truth),text(now)])
    return dict(n=len(rows),gates=counters,delta=diff,mistakes=examples,
                matchedFrontier={k:frontier(rows,k) for k in ('v1','v1Raw','primary','direct')})


def pairs(group,wrong):
    n=len(TEST)
    assert len(group)==2*n and len(wrong)==n
    runs={}
    changed=Counter()
    for (truth,first),(truth2,second),alt in zip(group[:n],group[n:],wrong):
        assert truth==truth2
        a,b=first['primary'],second['primary']
        choices=dict(first=a.admit(.055),second=b.admit(.055),either=strongest(a,b),
            copy=agreement(a,a),recheck=agreement(a,b),
            oldRecheck=agreement(first['v1'],second['v1']),
            rawRecheck=agreement(first['direct'],second['direct']))
        for key,words in choices.items():
            take(runs.setdefault(key,Counter()),words,truth)
        changed['cleanAgreementWrong']+=int(bool(choices['recheck']) and choices['recheck']!=truth)
        changed['changedAccepted']+=int(bool(agreement(a,alt)))
        changed['changedAcceptedWrong']+=int(bool(agreement(a,alt)) and agreement(a,alt)!=truth)
        changed['changedStrongerAccepted']+=int(bool(strongest(a,alt)))
        changed['changedStrongerWrong']+=int(bool(strongest(a,alt)) and strongest(a,alt)!=truth)
        changed['oneTokenConflict']+=int(len(a.words)==len(b.words) and
            sum(x!=y for x,y in zip(a.words,b.words))==1)
    return dict(n=n,ordinary=runs,changed=changed)


def outside(head):
    out={}
    for kind in ('clean','white6'):
        rows=[]
        for vi,v in enumerate(UNSEEN):
            for j,phrase in enumerate(OUTSIDE):
                y=condition(synth(v,phrase),kind,791002+vi*100+j)
                rows.append(head.analyze(y))
        m=len(OUTSIDE)
        out[kind]=dict(n=len(rows),accepted=sum(bool(x.admit(.07)) for x in rows),
            pairedN=m,pairedAccepted=sum(bool(agreement(x,y)) for x,y in zip(rows[:m],rows[m:])))
    return out


def run(image,folder):
    archive,old,labels=restore(image)
    E=enrollment()
    original=Hearing(old,labels,E)
    assert sha256((BASE/'ENROLLED.json').read_bytes()).hexdigest()==PIN
    assert original.pack()==(BASE/'ENROLLED.json').read_bytes()
    c=Controls(original,E)
    reply=Reply(*stage(archive,folder),old,labels)
    hashes=[]
    errors=[]
    for model in (c.head.near,c.head.wide):
        values=[]
        for wav in E:
            f=frames(wav,**model.cfg)
            values.append(spans(f,np.array([0]),np.array([len(f)]))[0])
        h=q24(field(np.stack(values),backend='hia48'))
        hashes.append(sha256(model.keys.tobytes()).hexdigest())
        errors.append(int(abs(model.keys-h).max()))
    assert np.array_equal(c.head.near.durations,c.head.wide.durations)
    result=dict(weights=dict(old=PIN,source=stamp(E),physical=archive.image,
        registered=hashes,hia48MaxError=errors,rateSha=sha256(c.head.near.durations.astype('<f8').tobytes()).hexdigest(),
        fullBytes=2*c.head.near.keys.nbytes+c.head.near.durations.nbytes,
        directBytes=2*c.raw[0].keys.nbytes+c.raw[0].durations.nbytes),
        tinyAudit=tiny_audit())
    for i,voices in enumerate((REGISTER,UNSEEN)):
        scores={k:[] for k in KINDS}
        bad={k:[] for k in KINDS}
        sources={}
        verified=Counter()
        for vi,v in enumerate(voices):
            print('evaluating',v,file=sys.stderr,flush=True)
            clips=[]
            for j,t in enumerate(TEST):
                original=synth(v,text(t))
                clips.append(original)
                if vi:
                    alt=synth(v,text(t[:-1]+((t[-1]+1)%10,)))
                for ki,k in enumerate(KINDS):
                    seed=860030+i*10000+vi*1000+ki*100+j
                    y=condition(original,k,seed)
                    observed=c.run(y)
                    scores[k].append((t,observed))
                    if vi:
                        bad[k].append(c.head.analyze(condition(alt,k,seed+50000)))
                    if j==0:
                        assert c.head.analyze(y.copy())==observed['primary']
                    candidate=observed['primary'].admit(.07)
                    if candidate:
                        echo=reply.answer(c.head,y)
                        verified['accepted']+=1
                        if echo['status']=='hypothesis':
                            assert reply.check(echo['pcm8k'],echo['tracks'])==candidate
                            verified['echoCorrect']+=int(candidate==t)
                            verified['echoConsistentWrong']+=int(candidate!=t)
                        else:
                            verified['transportRejected']+=1
            sources[v]=stamp(clips)
        result['novel' if i else 'enrolled']=dict(sources=sources,downstream=verified,
            single={k:reports(scores[k]) for k in KINDS},
            double={k:pairs(scores[k],bad[k]) for k in KINDS})
    result['offVocabulary']=outside(c.head)
    return result


if __name__=='__main__':
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        out=run(sys.argv[1],Path(folder))
    print(json.dumps(out,sort_keys=True,indent=1,allow_nan=False))
