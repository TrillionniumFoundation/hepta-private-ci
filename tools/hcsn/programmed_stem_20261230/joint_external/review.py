"""Diagnostics, new terms and rollback. All summaries are aggregate counts."""
from hashlib import sha256
import numpy as np
from front import Front,check,ENGINE
from measure import trial,compact,paired,summary,collect,gated,top,tally
from signs import Layer,WEIGHTS,Q
from display import SEEN,stamp
from retina import resize,crop


def control():
    items={'flat':[np.full((16,15),k,'u1') for k in range(7)],
           'broken':[None,False,'2',np.ones((15,16),'u1'),np.ones((16,15),'f8'),
                     np.full((16,15),7,'u1')],
           'uniform':[x for x in np.random.default_rng(93742).integers(0,7,(200,16,15),dtype='u1')]}
    letters=[]
    for face in SEEN:
        for label in 'OISXZBGTVAHK':
            for size in (19,26):
                a=crop(np.array(stamp(label,face,size),'f4')/255)
                letters.append(np.rint(6*resize(a,16,15)).clip(0,6).astype('u1'))
    items['letters']=letters
    front=Front()
    layer=Layer(front)
    result={}
    for k,values in items.items():
        votes=collect(front,values)|collect(layer,values)
        result[k]=dict(n=len(values),accepted={name:compact(gated(h)>=0) for name,h in votes.items()})
    return result


def examine(tag):
    front,images,y,hits,original=trial(tag)
    layer=Layer(front)
    digest=layer.digest()|{'signs':sha256(WEIGHTS.tobytes()).hexdigest()}
    slots=layer.union.shape[0]
    new=collect(layer,images)
    layer.switch(False)
    off=collect(layer,images)
    check(off['overlay']==hits['joint'] and off['signed']==hits['joint'])
    layer.switch(True)
    check(new==collect(layer,images) and front.original.digest==sha256(front.original.bank.tobytes()).hexdigest())
    scores={}
    for k,v in new.items():
        record=summary(y,v)
        if k!='signed':
            del record['first_matrix']
        scores[k]=record
    hits.update(new)
    contrast={l+'__'+r:paired(y,hits[l],hits[r]) for l,r in (
       ('signed','joint'),('signed','direct'),('signed','plain'),('overlay','alone'),
       ('signed','overlay'),('alone','raw8'),('clock12','raw12'))}
    a,b=hits['overlay'],hits['alone']
    veto=gated(hits['joint'])
    d=gated(hits['signed'])
    clash=(veto>=0)&(veto!=d)&(d>=0)
    filtered=np.where(clash,-1,d)
    edits=dict(n=len(y),split=tag,scores=scores,linked=contrast,sign_parameters=int(WEIGHTS.size),
               slots=slots,sha256=digest,restored=True,
               overlay_vs_alone=dict(any_hit_change=sum(m!=n for m,n in zip(a,b)),
                       different_top=compact(top(a)!=top(b)),different_gated=compact(gated(a)!=gated(b))),
               old_veto=dict(vetoed=compact(clash),gated=tally(y,filtered)))
    return original,edits,hits,y


def run():
    return examine('dev')[1]
