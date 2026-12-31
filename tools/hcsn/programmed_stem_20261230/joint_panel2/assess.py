"""Three additional font families and a distinct process for placing card contents."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from PIL import __version__ as PIL_VERSION

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fixtures import PLACES,LANGS,NEW_WORDS,ROOT,FRESH,frame,shrink
from corroborate import Corroborated
from retina import project
from enhance import record

SCENES=('across','below')


def cases():
    rng=np.random.default_rng(83702)
    rows=[]
    for j in range(16):
        phase=('stored','hypothesis')[j%2] if j<12 else ('pending','revoked')[j%2]
        site=PLACES[j%3] if j<12 else None
        ticket=''.join(str(q) for q in rng.integers(10,size=3+j%4))
        clock=f'{rng.integers(24):02}:{rng.integers(60):02}'
        rows.append((phase,site,ticket,clock))
    return rows


def predict(ear,y,ablate):
    result={}
    result['old'],result['oldGuard']=ear.old.observe(y)
    base,mark=ear.base.one(y)
    result['full']=base
    result['guard']=ear.keep(base,mark)
    if ablate:
        result['direct']=ear.base.one(y,raw=True)[0]
        result['noEdit']=ear.base.one(y,edited=False)[0]
        result['oneCut']=ear.base.one(y,multi=False)[0]
        result['noLight']=ear.base.one(y,normalize=False)[0]
    return result


def trial(ear,mode):
    rows=cases()
    if mode=='near':
        rows=[(r[0],n,r[2],r[3]) for r,n in zip(rows,NEW_WORDS)]
    if mode not in ('valid','near'):
        rows=rows[:2]
    results={}
    for scale in ((1.,.68,.50) if mode=='valid' else (1.,.68)):
        by={}
        samples=[]
        groups={lang:Counter(correct=0,wrong=0,refused=0) for lang in LANGS}
        digest=sha256()
        n=0
        changes=Counter(rescued=0,lost=0)
        for i,truth in enumerate(rows):
            for j,lang in enumerate(LANGS):
                for m,layout in enumerate(SCENES):
                    seed=547980+100*i+10*j+m
                    y=shrink(frame(truth,lang,seed,layout,mode),scale)
                    digest.update(np.array(y.shape,'<u4').tobytes()+y.tobytes())
                    readings=predict(ear,y,mode!='near')
                    n+=1
                    if i==0 and m==0:
                        assert ear.read(y.copy())==record(readings['guard'])
                    for key,v in readings.items():
                        status='refused' if not v else 'correct' if v==truth and mode=='valid' else 'wrong'
                        by.setdefault(key,Counter(correct=0,wrong=0,refused=0))[status]+=1
                        if key=='full':
                            groups[lang][status]+=1
                        if status=='wrong' and key=='guard' and len(samples)<3:
                            samples.append([truth,v])
                    if mode=='valid':
                        changes['rescued']+=int(readings['old']!=truth and readings['full']==truth)
                        changes['lost']+=int(readings['old']==truth and readings['full']!=truth)
        if mode=='valid':
            results[str(scale)]=dict(n=n,arms=by,language=groups,changes=changes,
                                    guardedErrors=samples,pixels=digest.hexdigest())
        else:
            results[str(scale)]=dict(n=n,passed={k:v['wrong'] for k,v in by.items()},examples=samples)
    return results


def run():
    ear=Corroborated()
    table=ear.base.combined
    _,native,_=project(table.marks[-36:],12,backend='hia48')
    asset=dict(full=sha256(table.full.tobytes()).hexdigest(),extraRows=36,
               extraBytes=table.full[-36:].nbytes,
               hiaMaxQ24=int(np.abs(native-table.full[-36:]).max()),
               numpy=np.__version__,pillow=PIL_VERSION,
               newFonts=[sha256((ROOT/f).read_bytes()).hexdigest() for f in FRESH])
    return dict(weights=asset,**{k:trial(ear,k) for k in ('valid','near','I','S','O','missing','done')})


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1,allow_nan=False))
