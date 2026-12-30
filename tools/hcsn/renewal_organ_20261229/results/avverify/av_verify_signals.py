"""Predeclared source evidence; no prediction or truth reaches either observer."""
import wave,zipfile,io
from pathlib import Path
from hashlib import sha256
import numpy as np
import av_patch_sphinx as ps

IMAGES='5b4141f0afbad91edebe8549f8fcffe087ea10ca49f1dbef5c9a5cd8815ce37b'
SPEECH='beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a'
def need(ok):
    if not ok:raise ValueError('source check')
def inputs(images,speech):
    # Reproduce only the existing trial order. No alignment search.
    image=images.read_bytes()
    need(len(image)==7840016 and sha256(image).hexdigest()==IMAGES)
    need(sha256(speech.read_bytes()).hexdigest()==SPEECH)
    order=lambda name:lambda i:sha256((name+str(i)).encode()).digest()
    held=set(sorted(range(10000),key=order('hepta-fashion-subset-v1:2951:official_test:'))[:256])
    trial=sorted((i for i in range(10000)if i not in held),key=order('hepta-tuple-a:'))[:120]
    with zipfile.ZipFile(speech)as z:
        # Filename metadata is used only by this fixed sampler. Neither IDs
        # nor the digit prefixes ever enter the acoustic decoder.
        files=[f for f in z.namelist()if f.endswith('.wav')]
        groups={}
        rank=lambda s:sha256(('hepta-desk-digit-1:'+Path(s).name).encode()).digest()
        for f in files:groups.setdefault(tuple(Path(f).name.split('_')[:2]),[]).append(f)
        names=sorted([x for v in groups.values()for x in sorted(v,key=rank)[:2]],key=rank)
        need(len(names)==120 and len(set(names))==120 and len(groups)==60)
        for j,name in zip(trial,names,strict=True):
            a=np.frombuffer(image,dtype='u1',count=784,offset=16+784*j).reshape(28,28)
            with wave.open(io.BytesIO(z.read(name)))as stream:
                need((stream.getnchannels(),stream.getsampwidth(),stream.getframerate())==(1,2,8000))
                audio=np.frombuffer(stream.readframes(stream.getnframes()),'<i2')
            yield a.copy(),audio.copy()

def morphology(image,cut):
    # Return plausible sets, never force a 10-way answer on ambiguous tops.
    mask=image>max(10,cut*image.max())
    y,x=np.nonzero(mask)
    if len(y)<55:return set()
    mask=mask[y.min():y.max()+1,x.min():x.max()+1]
    h,w=mask.shape
    if min(h,w)<7:return set()
    a=mask[(np.arange(36)*h//36)[:,None],np.arange(36)*w//36]
    ratio=w/h
    lower=a[24:34]
    full=lower.mean()
    middle=lower[:,15:21].mean()
    legs=min(lower[:,:15].mean(),lower[:,21:].mean())
    top=a[2:13]
    width=top.mean()
    offset=abs(top[:,:18].mean()-top[:,18:].mean())
    base=a[18:31].mean()
    if ratio<.82 and legs>.19 and middle<.20 and a[3:10,14:22].mean()>.50:
        return {1}          # two legs beneath a connected waist
    if .88<ratio<1.62 and offset>.38 and full>.52 and width>.21:
        return {9}          # raised, unilateral shaft
    if ratio>=1.36:
        if a.mean()<.45 and full>.25:return {5}
        if a.mean()>.55 and full>.64 and base>.68:return {7}
        return {5,7,9}
    if ratio<.91 and full>.54 and middle>.62 and a[12:19].mean()+.09<full:
        return {3}          # flared hem and narrow waist
    if .81<=ratio<=1.34 and full>.77 and a[16:29].mean()>.82 and width<.57 and offset<.20:
        return {8}          # broad solid compartment under a narrow centered top
    if ratio<.8:return {1,3,4,6}
    if offset>.31:return {5,7,9}
    if full<.62:return {0,2,3,4,6}
    return {0,2,4,6,8}
def see(image):
    return [morphology(image,k)for k in (.17,.36)]
def hear(pcm):
    # One trained English acoustic model, two resampling conditions. These
    # perturbations assess repeatability and are not independent classifiers.
    votes=[]
    for ratio in (1.,1.04):
        v=np.interp(np.arange(0,len(pcm),.5*ratio),np.arange(len(pcm)),pcm)
        decoder=ps.Decoder('digits')
        try:word=decoder.read(np.rint(v).astype('<i2'))
        finally:decoder.close()
        votes.append({ps.WORDS[:10].index(word)}if word in ps.WORDS[:10]else set())
    return votes
def relation(answers,wanted):
    if all(m=={wanted} for m in answers):return 1
    # A conflict needs evidence in both views, never use a missing answer.
    if all(m and wanted not in m for m in answers)and answers[0]&answers[1]:return -1
    return 0
def signals(view,z):
    return (relation(view[0],z[0]),relation(view[1],z[1]))
def decision(ok,visual,sound):
    if not ok or min(visual,sound)<0:return 'reject'
    if visual==sound==1:return 'automatic'
    return 'review'
