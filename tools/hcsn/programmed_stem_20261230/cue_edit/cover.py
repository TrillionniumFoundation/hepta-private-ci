"""Hydrate a supplied ART result only after exact comparison to the JVM and finite oracle."""
from collections import Counter
import json,hashlib,sys
from pathlib import Path
from itertools import product
from build import HERE,verify,need,tag,data
sys.path.insert(0,str(HERE.parent/'cue_organ'))
from repair import patched,ContinuousReader
from read import receive


def times(values):
    return {v for v in product({d for d in values if d>=0},repeat=4) if 10*v[0]+v[1]<24 and v[2]<6}


def play(receipt):
    d=json.loads(receipt.read_bytes())
    j=json.loads((HERE/'JVM.json').read_bytes())
    verify(d['result'])
    need(d['result']==j['result'] and d['stdout_sha256']==j['stdout'])
    need(d['input_sha256']==tag(data())==j['frame'] and d['jar_sha256']==j['jar'])
    need(d['valid']==2 and d['removed'] and d['external_actions']==0)
    p,q,r=(times(d['result'][k][10:]) for k in ('parent','child','restored'))
    need(p==r and p<q and len(p)==1188 and len(q)==1440)
    reader=ContinuousReader(HERE.parent/'weights/paired.npz')
    sequence=hashlib.sha256()
    before,after,repeat=Counter(),Counter(),Counter()
    seen=set()
    for i,digits in enumerate(sorted(q)):
        handle=(i+1).to_bytes(16,'big')
        tracks=patched(handle,digits)
        need(len(tracks)==6)
        result=receive(tracks,reader,handle,digits,seen)
        (before if digits in p else after)[result]+=1
        repeat[receive(tracks,reader,handle,digits,seen)]+=1
        for t in tracks:
            sequence.update(hashlib.sha256(t.body).digest())
    need(len(seen)==before['ok']+after['ok'])
    return dict(old=dict(before),added=dict(after),repeat=dict(repeat),parent=len(p),child=len(q),
                restored=len(r),stream_digest=sequence.hexdigest(),pen_calls=reader.pen_calls,
                encoder_calls=reader.hia_calls,authority='DENY_ALL',external_actions=0,
                capture='fixed variant slots 10..19 from the paired synthetic input',probes=10)


if __name__=='__main__':
    print(json.dumps(play(HERE/'ART.json'),sort_keys=True,indent=1))
