"""Locked-channel candidate. Generates synthetic inputs in memory only.
Run only after source and eligibility rule are committed.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import noise_floor as read
import noise_read_eval as ev

MODES=("clean","rumble","fan","band","burst","drift")
EXTRA=("once","run","want","none","floor","fault","phone","ward","abort","approve","confirm","withdraw")
ROOM=("silence","noise","clicks","tone")
SEED=60107343


def source(w,words):
    ev.check(w in words and w.isascii() and w.isalpha(),"fixed vocabulary")
    return subprocess.check_output(["ffmpeg","-nostdin","-hide_banner","-loglevel","error",
            "-filter_threads","1","-f","lavfi","-i",f"flite=text={w}:voice=rms",
            "-ac","1","-ar","16000","-f","s16le","pipe:1"],stdin=subprocess.DEVNULL,timeout=15)


def noise(rng,n,pole):
    return np.convolve(rng.standard_normal(n+255),pole**np.arange(256),"valid")


def shift(raw,mode,rng):
    if mode=="clean":
        return raw
    x=np.frombuffer(raw,dtype="<i2").astype(float)
    if mode=="drift":
        x=np.interp(np.arange(0,len(x)-1,1.073),np.arange(len(x)),x)
    n=len(x)
    t=np.arange(n)/16000
    if mode=="rumble":
        z=noise(rng,n,.92)
        db=24
    elif mode=="fan":
        z=.32*noise(rng,n,.71)
        for i in (1,2,3):
            z+=np.sin(2*np.pi*118*i*t+rng.uniform(0,2*np.pi))/i
        db=21
    elif mode=="band":
        a=np.arange(-64,65)
        f=lambda hz:(hz/8000)*np.sinc((hz/8000)*a)
        x=np.convolve(x,(f(3400)-f(300))*np.hanning(129),"same")
        x[304:]+=.32*x[:-304].copy()
        z=noise(rng,n,.5)
        db=20
    elif mode=="burst":
        window=np.full(n,.025)
        for j in range(3):
            start=int(rng.integers(0,n-640))
            window[start:start+640]+=np.hanning(640)
        z=rng.standard_normal(n)*window
        db=17
    elif mode=="drift":
        x*=.78+.22*np.sin(2*np.pi*4*t+rng.uniform(0,2*np.pi))
        z=noise(rng,n,.82)
        db=22
    else:
        raise ValueError(mode)
    return read._waveform(x+z*np.sqrt(np.sum(x*x)/np.sum(z*z))*10**(-db/20))


def control(name,rng):
    n=int(rng.integers(6800,13900))
    if name=="silence":
        return bytes(n*2)
    if name=="noise":
        return read._waveform(200*noise(rng,n,.8))
    if name=="clicks":
        z=30*rng.standard_normal(n)
        z[rng.choice(n,8,replace=False)]=3000
        return read._waveform(z)
    if name!="tone":
        raise ValueError(name)
    t=np.arange(n)/16000
    return read._waveform(1200*(np.sin(2*np.pi*200*t)+np.sin(2*np.pi*660*t)))


def run():
    env,_,_=ev.sources(HERE)
    words=env["WORDS"]+EXTRA
    ev.check(len(words)==38 and len(set(words))==38,"word list")
    source_sha=hashlib.sha256()
    ref_sha=hashlib.sha256()
    for w in read.nr.base.WORDS:
        b=read.nr.base._synthesize(w)
        ref_sha.update(len(b).to_bytes(8,"big")+b)
    ev.check(ref_sha.hexdigest()=="f2232800b66040cc384e4e866c39957310cea33d5d0b5b1269a0222adda8a12e","template")
    audio=[source(w,words) for w in words]
    for b in audio:
        source_sha.update(len(b).to_bytes(8,"big")+b)
    groups=[]
    for k,mode in enumerate(MODES):
        for rep in range(1 if mode=="clean" else 4):
            gen=lambda i:np.random.default_rng(np.random.SeedSequence([SEED,k,rep,i]))
            inputs=[shift(b,mode,gen(i)) for i,b in enumerate(audio)]
            inputs+=[control(w,gen(i+len(words))) for i,w in enumerate(ROOM)]
            rows=[read.attempts(b) for b in inputs]
            digest=hashlib.sha256()
            for b in inputs:
                digest.update(len(b).to_bytes(8,"big")+b)
            results={}
            for head in read.HEADS:
                p=[row[head] for row in rows]
                old=[row["baseline"] for row in rows]
                hit=sum(p[i]==str(i) for i in [1,4])
                wrong=sum(p[i] not in (str(i),"?") for i in [1,4])
                lost=sum(old[i]==str(i) and p[i]!=old[i] for i in [1,4])
                aliases=[i for i,q in enumerate(p) if i not in (1,4) and q!="?"]
                results[head]=dict(hits=hit,wrong=wrong,lost=lost,aliases=len(aliases),
                    new_aliases=sum(old[i]=="?" for i in aliases),
                    other_digits=sum(i<10 for i in aliases),denial=sum(10<=i<18 for i in aliases),
                    unrelated=sum(18<=i<26 for i in aliases),extra=sum(26<=i<38 for i in aliases),
                    nonspeech=sum(i>=38 for i in aliases),qualified=int(hit==2 and not aliases))
            groups.append(dict(mode=mode,rep=rep,sha256=digest.hexdigest(),results=results))
    totals={k:{f:sum(r["results"][k][f] for r in groups) for f in groups[0]["results"][k]} for k in read.HEADS}
    ev.check(len(groups)==21,"denominator")
    a=totals[read.PRIMARY]
    eligible=(not a["lost"] and not a["aliases"] and not a["wrong"] and
       a["hits"]>max(totals["baseline"]["hits"],totals["quorum"]["hits"]))
    return dict(targets=42,nontargets=840,groups=groups,totals=totals,primary=read.PRIMARY,
       meets_batch_rule=eligible,release=False,source_sha256=source_sha.hexdigest(),
       source="rms",numpy=np.__version__,ffmpeg=subprocess.check_output(
       ["ffmpeg","-version"],text=True).splitlines()[0])

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
