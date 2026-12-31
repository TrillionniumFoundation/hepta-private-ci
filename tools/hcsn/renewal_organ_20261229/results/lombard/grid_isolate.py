"""Test an isolated-word reader without changing the author-written source filters."""
from pathlib import Path
import hashlib,json,numpy as np
from grid_catalog import Catalog
from grid_audio_reader import panel,construct,consume,scores
from grid_voice import pcm
from grid_sound import sound

def isolate(src):
    tab=Catalog(src,'dev',False);records=[]
    try:
        for (who,p,y),flag,info in tab.cases():
            if not info:continue
            q=tab.read(info)
            if q is None:continue
            x,a,b=q;cut=x[round(16000*a):round(16000*b)]
            records.append((who,p,y,b-a,sound(cut,0.,len(cut)/16000)))
    finally:tab.close()
    return dict(speaker=np.array([x[0]for x in records]),mode=np.array([x[1]=='l'for x in records]),
     y=np.array([x[2]for x in records]),duration=np.array([x[3]for x in records]),A=np.stack([x[4]for x in records]))

def report(z):
    x=z['A'];y=z['y'];k=z['speaker']%5
    w=construct(x[k==2],y[k==2])
    r={'reader_sha':hashlib.sha256(w.tobytes()).hexdigest(),'fit':int((k==2).sum()),'rem3':panel(w,x,y,k==3),'rem4':panel(w,x,y,k==4)}
    logits=np.asarray([[consume(w,pcm(i,style))for i in range(4)]for style in range(4)])
    r['pred']=logits.argmax(2).tolist();r['direct_scores']=logits[0].tolist()
    r['total_match']=int((logits.argmax(2)==np.arange(4)).sum())
    return w,r
