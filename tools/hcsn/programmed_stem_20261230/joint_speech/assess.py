"""Auditory evaluation from a shared physical projection. No per-receipt recognition hints."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import sys
from cards import HERE,STATES,DIGITS,phrase,deck,organ
import speech
from speech import require
from listen import Listener,perturbed
from open_lm import Full
from observer import inspect

NEW=25248
OLD=61464
MAIN=('old','rest','floor','both','voice_only','new','instant')
OTHER=('old_format','new_format','old10','new10','old_lm','new_lm')


def heads(page):
    old=organ.open_layer(page)
    fresh=speech.open_page(page,NEW)
    rest=organ.open_layer(page)
    rest.word_gap,rest.gap=fresh.word_gap,fresh.gap
    voice=speech.open_page(page,NEW)
    voice.floor=0
    require(old.words==fresh.words and old.routes==fresh.routes)
    return old,fresh,rest,voice


def supply(page,wire):
    return speech.open_page(page,NEW).emit(wire)


def floor(w,h):
    r=np.random.default_rng(h.seed)
    return np.rint(w+h.floor*r.normal(size=len(w)).clip(-h.clip,h.clip)).clip(-32768,32767).astype('<i2')


def signals(h,wire):
    old,fresh,rest,voice=h
    a,b,c,d=(g.emit(wire) for g in (old,fresh,rest,voice))
    check=fresh.emit(wire,stateful=False)
    require(a.text==b.text==c.text==d.text and np.array_equal(a.still(),b.still()))
    require(np.array_equal(b.pcm,floor(d.pcm,fresh)) and
            not np.array_equal(b.pcm,check.pcm))
    return dict(old=a.pcm,rest=c.pcm,floor=floor(a.pcm,fresh),both=floor(c.pcm,fresh),
                voice_only=d.pcm,new=b.pcm,instant=check.pcm)


def parse(target,hyp):
    state,number=target
    words=hyp.split()
    digits=''.join(str(DIGITS.index(k)) for k in words if k in DIGITS)
    return (hyp==phrase(target),bool(words) and words[0]==state,
            digits==str(number),not words)


def metrics(cards,takes):
    results={}
    ok={}
    for k,values in takes.items():
        matrix=np.zeros((4,5),int)
        rows=[]
        for (_,target),hyp in zip(cards,values,strict=True):
            words=hyp.split()
            form=words[0] if words else ''
            matrix[STATES.index(target[0]),STATES.index(form) if form in STATES else 4]+=1
            rows.append(parse(target,hyp))
        ok[k]=np.asarray(rows)[:,0]
        results[k]=dict(counts=np.sum(rows,0).tolist(),first_word=matrix.tolist())
    paired={}
    group=(('old','both'),('old','new'),('both','new'),('voice_only','new'),('instant','new'),
           ('old_format','new_format'),('old10','new10'),('old_lm','new_lm'))
    for aa,bb in group:
        if aa in ok and bb in ok:
            a,b=ok[aa],ok[bb]
            paired[aa+'__'+bb]=[int(s.sum()) for s in (a&b,a&~b,~a&b,~a&~b)]
    return dict(n=len(cards),legend=['exact','state','amount','empty'],summary=results,
                pair_order=['both','left_only','right_only','neither'],paired=paired)


def run(page,held,block):
    require(block in ('main','other','lm'))
    cases=deck(held)
    arms={'main':MAIN,'other':OTHER[:4],'lm':OTHER[-2:]}[block]
    tapes={k:[] for k in arms}
    hashes={k:sha256() for k in arms}
    pack=heads(page)
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        listener=Listener(folder)
        lm=Full() if block=='lm' else None
        for i,(wire,t) in enumerate(cases):
            audio=signals(pack,wire)
            for name in arms:
                kind,scope=name,'wide'
                if name.endswith('_lm'):
                    kind=name[:-3]
                elif name.endswith('_format'):
                    kind,scope=name[:-7],'format'
                elif name.endswith('10'):
                    kind=name[:-2]
                y=audio[kind]
                if name.endswith('10'):
                    y=perturbed(y,97053+i)
                hashes[name].update(y.tobytes())
                hyp=lm.decode(y) if lm else listener.decode(y,scope,16000)
                tapes[name].append(hyp)
    return dict(split='held' if held else 'dev',reference=[phrase(t) for w,t in cases],
                text=tapes,pcm={k:h.hexdigest() for k,h in hashes.items()})


def downstream(page):
    # Loan the old 1B acoustic head the outer boundaries. Contains no speaker audio.
    sys.path.insert(0,str(HERE.parent/'joint_hearing'))
    from image import restore
    from acoustic import classes,old_window
    p=HERE.parents[1]/'work/joint/read10.u8'
    require(sha256(p.read_bytes()).hexdigest()=='cba842bfdda5118b9791e83689dc19081d17585a083d084f108d116762173ce8')
    archive,weights,labels=restore(p)
    old,fresh,rest,voice=heads(page)
    result={}
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        listener=Listener(folder)
        for key,h in [('old',old),('new',fresh)]:
            words=[h.utter(i) for i in range(14)]
            if key=='new':
                words=[floor(w,fresh) for w in words]
            outside=[listener.decode(np.pad(w,3200),'wide',16000) for w in words]
            clips=[np.rint(w.reshape(-1,2).mean(1)).astype('<i2') for w in words[:10]]
            scores=classes(old_window(clips),weights,labels)
            heard=scores.argmax(1)
            passed=(scores.max(1)>.56)&(scores.max(1)-np.partition(scores,-2,axis=1)[:,-2]>.05)
            known=np.where(passed,heard,-1)
            result[key]=dict(wide=outside,wide_match=sum(a==b for a,b in zip(outside,h.words,strict=True)),
                 old_top=heard.tolist(),old_gated=known.tolist(),old_correct=int((known==np.arange(10)).sum()))
    return result


def integrity(page):
    old,fresh,rest,voice=heads(page)
    current=page.reshape(-1)[NEW:NEW+speech.NBITS]
    accepted=0
    for i in range(len(current)):
        change=current.copy()
        change[i]^=1
        try:
            speech.checked(change)
        except ValueError:
            continue
        accepted+=1
    require(not accepted)
    media=sha256()
    frames=0
    faults=np.zeros(3,int)
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        for i,(wire,t) in enumerate(deck(True)):
            path=fresh.emit(wire).save(Path(folder)/str(i))
            observed,pcm,n,sounded,rejected,signature=inspect(path)
            require(observed==t)
            faults+=rejected
            frames+=n
            media.update(bytes.fromhex(signature))
    return dict(flip_rejection=len(current),cases=i+1,frames=frames,decoded_sha=media.hexdigest(),
                faults=faults.tolist(),isolated=downstream(page))


def read(path,pin):
    raw=Path(path).read_bytes()
    require(len(raw)==71680 and sha256(raw).hexdigest()==pin)
    bits=np.frombuffer(raw,'u1')
    require(bits.max()<=1)
    return bits.reshape(2560,28)


def testpage():
    # Development only. Held trials are always read from the provided physical page.
    data=np.zeros(71680,'u1')
    data[NEW:NEW+speech.NBITS]=speech.encode()
    data[OLD:OLD+organ.NBITS]=organ.encode()
    return data.reshape(2560,28)
