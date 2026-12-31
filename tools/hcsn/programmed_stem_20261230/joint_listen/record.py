"""Commit prediction digests before opening labels. No source strings or scores exported."""
import hashlib,json,sys,io,wave
from pathlib import Path
import numpy as np
import rhythm as r
from waveform import from_wave,need,pin
import sources,micro,ablate,corpus
from compose import emit
from intake import probes


def signature(value):
    return pin(np.ascontiguousarray(value).tobytes())


def gather(folder):
    waves=[]
    raw=[]
    missing=[]
    for i in range(480):
        p=folder/sources.name(i)
        try:
            b=p.read_bytes()
            w=from_wave(b)
        except (OSError,ValueError,EOFError,wave.Error):
            missing.append(i)
            continue
        waves.append(w)
        raw.append(b)
    need(len(waves)>0)
    digest=pin(''.join(pin(b)for b in raw).encode())
    return waves,raw,dict(n=len(waves),missing=missing,source=digest)


def noise(waves):
    rng=np.random.default_rng(71431)
    out=[]
    for w in waves:
        e=w.astype('f8')
        z=rng.standard_normal(len(e))
        z*=10**(-15/20)*np.linalg.norm(e)/np.linalg.norm(z)
        out.append(np.rint(e+z).clip(-32768,32767).astype('<i2'))
    return out


def parity(actual,delivery):
    mismatch=0
    for rec,d in zip(delivery,actual,strict=True):
        need(rec['authority']=='DENY_ALL' and rec['external_actions']==0)
        mismatch+=int((None if d<0 else int(d))!=rec['digit'])
    need(mismatch==0)
    return dict(n=len(actual),mismatch=mismatch)


def pairs(waves,reader):
    out={}
    n=len(waves)//2
    for pause in (0,960):
        joined=[np.concatenate([a,np.zeros(pause,'<i2'),b]) for a,b in zip(waves[:2*n:2],waves[1:2*n:2])]
        z,d,ok=reader.score(joined)
        out[str(pause)]=dict(pairs=n,screened=int((~ok).sum()),false_candidate=int((d>=0).sum()),
                             signature=signature(d.astype('<i2')))
    return out


def run(old,page,fresh,dest):
    sources.verify()
    need(not dest.exists())
    ch=ablate.Checks(page,corpus.fetch(old,'trial'),corpus.labels('trial')[1])
    need(ch.signatures==json.loads((r.HERE/'CONTROLS.json').read_bytes()))
    waves,raw,meta=gather(fresh)
    print('material',len(waves),flush=True)
    book={}
    for name,inputs in [('clean',waves),('noise',noise(waves))]:
        pred=ch.compare(inputs)
        for k,(z,d,ok)in pred.items():
            need(z.shape==(len(inputs),10) and np.isfinite(z).all())
            key=name+'_'+k
            book[key+'__z']=z.astype('<f8')
            book[key+'__d']=d.astype('<i2')
            book[key+'__ok']=ok.astype('u1')
        if name=='clean':
            meta['transport']={}
            meta['probes']={}
            meta['pairs']={}
            for k,reader in [('native',ch.main),('small',ch.small),('old',ch.old)]:
                meta['transport'][k]=parity(pred[k][1],(reader.hear_wav(b)for b in raw))
                meta['probes'][k]=probes(reader)
                meta['pairs'][k]=pairs(waves,reader) if k!='old' else legacy_pairs(waves,reader)
            meta['arithmetic']=ablate.crosscheck(inputs,ch.main,pred['native'])
        print(name,len(pred),flush=True)
    meta['signatures']={k:signature(v)for k,v in book.items()}
    dest.mkdir(mode=0o700)
    np.savez(dest/'transient.npz',**book)
    (dest/'PREDICT.json').write_text(emit(meta))
    print(pin((dest/'PREDICT.json').read_bytes()),flush=True)


def legacy_pairs(waves,reader):
    out={}
    n=len(waves)//2
    for pause in (0,960):
        d=[]
        for a,b in zip(waves[:2*n:2],waves[1:2*n:2]):
            u=np.concatenate([a,np.zeros(pause,'<i2'),b])
            r=reader.hear_pcm(u,8000)['digit']
            d.append(-1 if r is None else r)
        out[str(pause)]=dict(pairs=n,false_candidate=int((np.array(d)>=0).sum()),
                             signature=signature(np.array(d,'<i2')))
    return out


if __name__=='__main__':
    run(*(Path(x)for x in sys.argv[1:]))
