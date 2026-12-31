"""Generate a strictly held combination roster and label-free wave archive in private."""
from pathlib import Path
import hashlib,numpy as np,json
from art_diag import groups
from art_choice import render,WIN
from synth_words import VOCAB
from six_devscore import save
VOICES=[(.88,.92,.86),(1.14,.95,1.17),(.94,.97,1.09),(1.07,.99,.94)]
def options(i):
    pitch,tract,speed=VOICES[i]
    duration=np.roll(np.array([.84,1.16,.91,1.12,1.06,.93]),i)
    return dict(pitch=pitch,tract=tract,speed=speed,durations=duration)

def roster():
    rng=np.random.default_rng(85216937)
    old={tuple(y)for entries in groups()for _,y in entries}
    if len(old)!=300:raise ValueError('old sets')
    rows=[]
    for v in range(4):
        for i in range(4):
            for attempt in range(500):
                slots=[rng.permutation((np.arange(25)+25*(v*4+i)+j)%len(a)).tolist()for j,a in enumerate(VOCAB)]
                new=list(zip(*slots))
                if len(set(new))==25 and not set(new)&old:break
            else:raise ValueError('no batch')
            old.update(new)
            rows.extend((v,i,y)for y in new)
    assert len(old)==700
    for j,voc in enumerate(VOCAB):
        values=[y[j]for _,_,y in rows]
        assert np.bincount(values,minlength=len(voc)).tolist()==[400//len(voc)]*len(voc)
    return rows
def digest(b):return hashlib.sha256(b).hexdigest()
def generate(d):
    assert WIN==327
    rows=roster()
    enum=[(v,i,y,eq,r)for v,i,y in rows for eq in (False,True)for r in (True,False)]
    order=np.random.default_rng(98618714).permutation(len(enum))
    waves=[];keys=[];profiles={}
    for j,k in enumerate(order):
        v,i,y,eq,old=enum[k]
        x,spans=render(y,v,**options(i),equal=eq,revert=old)
        assert x.ndim==1 and x.dtype.str=='<i2' and 6400<=len(x)<=160000
        if eq:
            widths=tuple((spans[:,1]-spans[:,0]).tolist())
            assert profiles.setdefault((v,i),widths)==widths
        waves.append(x);keys.append([int(k)//4,v,i,*y,int(eq),int(not old)])
        if j%200==199:print('synthesis',j+1,flush=True)
    assert len(profiles)==16
    flat=np.concatenate(waves)
    offsets=np.array([0]+list(np.cumsum([len(x)for x in waves])),dtype='<i4')
    labels=np.array(keys,dtype='<i4')
    assert labels.shape==(1600,11)
    with (d/'pcm.npz').open('xb')as f:np.savez(f,samples=flat,offset=offsets)
    with (d/'key.npy').open('xb')as f:np.save(f,labels,allow_pickle=False)
    save(d,'new_wave.json',dict(count=len(enum),distinct=400,overlap=0,frequency=16000,
        equal_width_groups=len(profiles),samples=len(flat),source=digest((d/'pcm.npz').read_bytes()),
        offset=digest(offsets.tobytes()),pcm=digest(flat.tobytes()),key=digest((d/'key.npy').read_bytes())))
