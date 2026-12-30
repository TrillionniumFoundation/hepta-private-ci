"""Post-hoc rendering study. Keep the primary report, samples and native head frozen."""
from hashlib import sha256
from io import BytesIO
import json
from random import Random
from struct import iter_unpack,pack

from check import HERE,ENGINE,require,noisy_strokes,one,source,product
from emit import render,fingerprint
from read import Reader,receive

import numpy as np
from PIL import Image


def scaled(blob,percent):
    # Apply one rule for every stroke in every slot. Preserve the centerline and timestamp.
    data=[]
    for i,(t,x,y) in enumerate(iter_unpack('<HHB',blob)):
        mid=(50,170,330,450)[i//8]
        data.append(pack('<HHB',t,mid+round((x-mid)*percent/100),y))
    return b''.join(data)


def sparse(blob):
    # Keep only the 3x3 sampling windows. This is a counterexample to visual fidelity.
    with Image.open(BytesIO(blob)) as image:
        a=np.asarray(image)
        b=np.zeros_like(a)+12
        for x in (28,76,140,188):
            for u,v in ((x,8),(x+20,27),(x+20,65),(x,84),(x-20,65),(x-20,27),(x,46)):
                b[v-1:v+2,u-1:u+2]=a[v-1:v+2,u-1:u+2]
        b[29:64,105:116]=a[29:64,105:116]
    f=BytesIO()
    Image.fromarray(b).save(f,'PNG')
    return f.getvalue()


def evaluate():
    raw=(HERE/'RESULTS.json').read_bytes()
    base=json.loads(raw)
    for n,pin in base['source_sha256'].items():
        require(sha256((HERE/n).read_bytes()).hexdigest()==pin)
    values,source_info=source()
    require(source_info==base['source'])
    handles=Random(72552)
    rows=[]
    for d in product(values,repeat=4):
        key=handles.getrandbits(128).to_bytes(16,'big')
        if d[0]*10+d[1]<24 and d[2]<6:
            rows.append((key,d))
    reader=Reader(ENGINE/'weights/paired.npz')
    # Reuse the original cases, plus a disjoint panel for the same deterministic exercise.
    dev=Random(7702).sample(rows,48)
    extra=Random(14211).sample([r for r in rows if r not in dev],96)
    report={}
    for name,panel,seed in (('observed',dev,12452),('additional',extra,17143)):
        results={}
        for fraction in (100,70):
            rng=Random(seed)
            accepted=0
            errors=[0]*10
            letters=[0]*10
            clean_count=0
            for key,digits in panel:
                clean=one(render(key,digits),'ink',lambda b:scaled(b,fraction))
                clean_count+=receive(clean,reader,key,digits,set())=='ok'
                noisy=one(clean,'ink',lambda b:noisy_strokes(b,rng))
                accepted+=receive(noisy,reader,key,digits,set())=='ok'
                predicted=reader.ink(noisy[0].body)[0]
                for d,p in zip(digits,predicted):
                    errors[d]+=d!=p
                    letters[d]+=1
                require(fingerprint(clean)!=fingerprint(noisy))
            results[fraction]=dict(clean_accepted=clean_count,jitter_accepted=accepted,
                digit_occurrences=letters,digit_errors=errors)
        report[name]=dict(events=len(panel),width_percent=results)
    require(report['observed']['width_percent'][100]['jitter_accepted']==base['challenges']['ink_jitter_3']['ok'])
    # A stricter transport check can compare all bytes against a private, frozen ledger.
    cases={}
    for name,alter in [
        ('original',lambda p,d:p),
        ('sparse_icon',lambda p,d:one(p,'face',sparse)),
        ('minor_ink_jitter',lambda p,d:one(p,'ink',lambda b:noisy_strokes(b,Random(351)))),
        ('redelivered_same_bytes',lambda p,d:tuple(c._replace(key=p[0].key) for c in render(bytes(16),d)))]:
        semantic=0
        exact=0
        for k,d in dev:
            original=render(k,d)
            saved=fingerprint(original)
            altered=alter(original,d)
            ok=receive(altered,reader,k,d,set())=='ok'
            semantic+=ok
            exact+=ok and fingerprint(altered)==saved
        cases[name]=dict(semantic_accept=semantic,semantic_and_byte_accept=exact)
    return dict(schema='hepta.cue_organ.rendering-diagnostic.v1',authority='DENY_ALL',
        baseline_sha256=sha256(raw).hexdigest(),script_sha256=sha256((HERE/'stability.py').read_bytes()).hexdigest(),
        post_hoc=True,physical_trials=0,width=report,handle_trials=len(dev),receiver=cases)


if __name__=='__main__':
    print(json.dumps(evaluate(),indent=2,sort_keys=True))
