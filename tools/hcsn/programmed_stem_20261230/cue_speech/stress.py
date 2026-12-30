"""Post-hoc short-pause recovery. The original energy detector receipts remain unchanged."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from random import Random
import wave

from check import HERE,N,panel,settings,require,C,frozen,HEADS,emit,pack
from recover import recover,dual_tone,segments
from speech import joined
import numpy as np


def score(times,edited,condition,index,pin,detector):
    unique={}
    ids=[]
    tones=0
    counts=Counter()
    bad=0
    for j,digits in enumerate(times):
        source=joined(digits,edited,*condition,99002+index*10000+j)
        # Strip all annotations at entry. Count and admissible lengths are verified afterwards.
        x=source.pcm
        proposed=detector(x)
        counts[len(proposed)]+=1
        if len(proposed)!=4:
            ids.append([-1]*4)
            continue
        data=[x[a:b] for a,b in proposed]
        if any(not 200<=len(a)<=4096 for a in data):
            ids.append([-1]*4)
            bad+=1
            continue
        if any(dual_tone(a) for a in data):
            ids.append([-1]*4)
            tones+=1
            continue
        ids.append([unique.setdefault(a.tobytes(),len(unique)) for a in data])
    parts=[np.frombuffer(raw,'<i2') for raw in unique]
    output=np.full((len(parts)+1,3),-1,dtype=np.int8)
    for i in range(0,len(parts),256):
        end=min(i+256,len(parts))
        output[i:end]=frozen(parts[i:end],pin)
    equal=(output[np.array(ids)]==np.array(times)[:,:,None])
    exact=equal.all(axis=1)
    return dict(detected=dict(counts),bad_length=bad,tones=tones,times=exact.sum(axis=0).tolist(),
                words=equal.sum(axis=(0,1)).tolist(),correct=[pack(x) for x in exact.T])


def variable_count(values,seed=3122):
    rng=Random(seed)
    rows=[]
    for style in ('tight','variable'):
        for size in (1,2,3,5,6):
            result=[]
            for i in range(24):
                tokens=tuple(rng.choice(values) for _ in range(size))
                x=joined(tokens,True,style,1.,1.,None,seed+i+443*size).pcm
                result.append([len(cut(x))==size for cut in (segments,recover)])
            rows.append(dict(style=style,actual=size,n=len(result),count_correct=np.sum(result,axis=0).tolist()))
    return rows


def check_tones(subset):
    passed=0
    for digits in subset:
        with wave.open(BytesIO(emit.tones(digits)),'rb') as w:
            x=np.frombuffer(w.readframes(w.getnframes()),'<i2')
        spans=recover(x)
        passed+=len(spans)==4 and all(dual_tone(x[a:b]) for a,b in spans)
    require(recover(np.zeros(19000,dtype='<i2'))==[])
    return int(passed)


def run():
    raw=(HERE/'RESULTS.json').read_bytes()
    baseline=json.loads(raw)
    for name,pin in baseline['source_sha256'].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==pin)
    k,a,b=C.verify()
    _,witness=C.witnesses(k,a)
    pin=witness['full']['direct']
    values,times,subset=panel()
    extra=Random(65479).sample([x for x in times if x not in subset],N)
    cases={}
    for i in (0,1,8,10,12,14,16,17):
        condition=settings()[i]
        row=[]
        for edited in (False,True):
            info=score(times if i==0 else subset,edited,condition,i,pin,recover)
            prior=baseline['cases'][i]
            masks=[prior['correct_mask'][n][1+2*int(edited)] for n in HEADS]
            info['lost']=[(int(o,16)&~int(z,16)).bit_count() for o,z in zip(masks,info['correct'])]
            info['gained']=[(int(z,16)&~int(o,16)).bit_count() for o,z in zip(masks,info['correct'])]
            row.append(info)
        cases[i]=row
    additional={}
    for i in (1,8,16,17):
        additional[i]=[score(extra,True,settings()[i],i+200,pin,f) for f in (segments,recover)]
    return dict(schema='hepta.cue-speech.pause-diagnostic.v1',authority='DENY_ALL',post_hoc=True,
         source_sha256={n:sha256((HERE/n).read_bytes()).hexdigest() for n in ['recover.py','stress.py','RESULTS.json']},
         order=HEADS,diagnostic=cases,extra_seed=65479,extra_edited_only=additional,
         tone_sequences_rejected=check_tones(subset),length_controls=variable_count(values))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
