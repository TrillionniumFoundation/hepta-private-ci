"""Forward-only trials with fixed context, timing, band and reject-only controls."""
from pathlib import Path
import json,sys,wave
import numpy as np
import new_material as src
import repair as R
from package_head import receiver
from waveform import need,pin,from_wave
from record import noise

VARIANTS=('prior','main','abstain','duration','onset','context','acoustic','tail','broad','counts',
          'saturated','area','short','strict')


def collect(folder):
    rows,raw,missing=[],[],[]
    for j in range(576):
        try:
            b=(folder/src.name(j)).read_bytes()
            w=from_wave(b)
        except (OSError,ValueError,EOFError,wave.Error):
            missing.append(j)
            continue
        rows.append(w);raw.append(b)
    need(len(rows)>0)
    return rows,raw,dict(missing=missing,n=len(rows),source=pin(''.join(pin(b)for b in raw).encode()))


def altered(rows,kind):
    if kind=='noise':return noise(rows)
    if kind=='clean':return rows
    if kind=='padding':return [np.pad(w,(3200,1440))for w in rows]
    from scipy.signal import resample_poly
    need(kind in ('faster','slower'))
    up=9 if kind=='faster'else 11
    return [np.rint(resample_poly(w.astype('f8'),up,10)).clip(-32768,32767).astype('<i2>')for w in rows]


def predict(z,d,e,cfg,variants):
    results={}
    scores=np.sort(z,axis=1)
    for name in variants:
        a,c,changed=R.edit(z,d,e,cfg,name)
        need(np.array_equal(scores,np.sort(a,axis=1)))
        top=a.argmax(1)
        allowed=c>=0
        need(np.array_equal(top[allowed],c[allowed]))
        if name!='abstain':need(np.array_equal(allowed,d>=0))
        else:need(not np.any(allowed&(d<0)))
        results[name]=np.column_stack((top,c,changed)).astype('i1')
    return results


def verify_api(ear,raw,expected):
    for b,d in zip(raw,expected,strict=True):
        result=ear.hear_wav(b)
        need(result['authority']=='DENY_ALL'and result['external_actions']==0)
        need(result['digit']==(None if d<0 else int(d)))
    return len(raw)


def run(folder,dest):
    src.verify()
    need(not dest.exists())
    rows,raw,report=collect(folder)
    out={}
    trial={s:receiver(s) for s in ('native','small')}
    cfg=trial['native'].fields
    need(cfg==trial['small'].fields)
    report['api']={}
    report['front']={}
    for condition in ('clean','noise','padding','faster','slower'):
        w=altered(rows,condition)
        e=np.stack([R.observe(a,cfg)for a in w])
        variants=VARIANTS if condition in ('clean','noise')else ('prior','main')
        for head,ear in trial.items():
            z,d,ok=ear.reader.score(w)
            k=condition+'_'+head
            rep=predict(z,d,e,cfg,variants)
            out.update({k+'_'+name:tab for name,tab in rep.items()})
            report['front'][k]=dict(score=pin(z.astype('<f8').tobytes()),evidence=pin(e.astype('<f8').tobytes()),
                                     screened=int((~ok).sum()))
            if condition=='clean':
                report['api'][head]=verify_api(ear,raw,rep['main'][:,1])
                book=head+'_cache'
                out[book]=z.astype('<f8')
                out[book+'_decision']=d.astype('i1')
            if condition=='padding':
                book=head+'_cache'
                q=predict(out.pop(book),out.pop(book+'_decision'),e,cfg,('main',))
                out[k+'_fixed']=q['main']
        print(condition,len(rows),flush=True)
    report['predictions']={k:pin(v.tobytes()) for k,v in out.items()}
    dest.mkdir(mode=0o700)
    np.savez(dest/'transient.npz',**out)
    (dest/'PREDICT.json').write_text(json.dumps(report,sort_keys=True,indent=1)+'\n')
    print(pin((dest/'PREDICT.json').read_bytes()),flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
