"""Blind acoustic consumption. File partitioning and the predictor have separate interfaces."""
from pathlib import Path
import io,json,wave,sys
import numpy as np
from waveform import pin,from_wave,need
from features import Reference,fields,acoustic,IMAGE,BANK
from spoken import Spoken,stored,decide,eligible
from study import metadata,fit,scores,summary,rank,decisions,HERE
from corpus import fetch,labels,external


def verify():
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        h,n=line.split()
        need(pin((HERE/n).read_bytes())==h)


def wrap(v):
    b=io.BytesIO()
    with wave.open(b,'wb') as d:
        d.setparams((1,2,8000,0,'NONE','NONE'))
        d.writeframes(v.tobytes())
    return b.getvalue()


def noise(waves):
    rng=np.random.default_rng(2046)
    rows=[]
    for w in waves:
        # Unknown to the predictor. SNR includes any available quiet tail.
        a=rng.normal(size=len(w))
        e=w.astype(float)
        rows.append(np.rint(e+.1*a*np.linalg.norm(e)/np.linalg.norm(a)).clip(-32768,32767).astype('<i2'))
    return rows


def probes(organ):
    t=np.arange(4000)
    z=np.zeros(4000,dtype='<i2')
    checks=[(None,8000),(z,8000),(z+1,8000),(z[:20],8000),(np.zeros(32001,'<i2'),8000),
            (z,4000),(z.astype('f4'),8000),(z[:,None],8000)]
    a=[organ.hear_pcm(w,r)['digit'] for w,r in checks]
    a.extend(organ.hear_wav(k)['digit'] for k in [b'',b'RIFF',wrap(z)[:-20]])
    need(all(x is None for x in a))
    rng=np.random.default_rng(120)
    controls=[t.astype('<i2')]
    controls.extend(np.rint(np.sin(t*f*np.pi/4000)*12000).astype('<i2') for f in [105,220,440,900,1800])
    controls.extend(np.rint(rng.normal(size=len(t))*2500).astype('<i2') for _ in range(6))
    n=[organ.hear_wav(wrap(k))['digit'] for k in controls]
    pulses=[]
    envelope=np.sin(np.pi*t/len(t))**3
    for f in (105,220,440,900,1800):
        x=12000*envelope*np.sin(t*f*np.pi/4000)
        pulses.append(organ.hear_pcm(np.rint(x).astype('<i2'),8000)['digit'])
    for _ in range(6):
        x=envelope*rng.normal(size=len(t))*2500
        pulses.append(organ.hear_pcm(np.rint(x).astype('<i2'),8000)['digit'])
    return dict(malformed_rejected=len(a),ramp=n[0],tones=n[1:6],white=n[6:],pulses=pulses)


def slice_audio(folder):
    rows,indices,missing,blob=[],[],[],[]
    for i in range(len(external())):
        p=folder/f'v{i:03d}.bin'
        try:
            b=p.read_bytes()
            w=from_wave(b)
        except (OSError,ValueError,EOFError,wave.Error):
            missing.append(i)
            continue
        blob.append(pin(b))
        rows.append(w)
        indices.append(i)
    return rows,dict(total=len(external()),missing=missing,decoded=len(rows),
                     digest=pin(''.join(blob).encode()))


def signature(scores):
    return {k:pin(z.astype('<f8').tobytes()) for k,z in scores.items()}


def run(page,folder,other=False):
    verify()
    organ=Spoken(page)
    ref=organ.ref
    g,y,i=labels('trial')
    train=fields(ref,fetch(folder,'trial'))
    w=fit(train,y)
    need(metadata(ref,w,len(y))==json.loads((HERE/'HEAD.json').read_bytes()))
    need(np.array_equal(w['joint'],organ.weight))
    report=dict(tau=ref.tau)
    data={}
    def consume(tag,rows):
        state=fields(ref,rows)
        z=scores(state,w,train,y)
        data.update({tag+'_'+name:s for name,s in z.items()})
        allow=eligible(rows,state)
        data[tag+'_admit']=allow.astype('u1')
        batch=np.where(allow,decide(z['joint']),-1)
        # Same WAV byte API as a caller uses. The independent corpus WAV loader also
        # handles other sample rates. Here we test the resampled, canonical PCM.
        checks=list(range(0,len(rows),max(1,len(rows)//20)))
        mismatches=0
        for j in checks:
            single=organ.hear_wav(wrap(rows[j]))
            need(single['authority']=='DENY_ALL' and single['external_actions']==0)
            mismatches+=int(single['digit']!=(int(batch[j]) if batch[j]>=0 else None))
        report[tag]=dict(n=len(rows),long_prefixes=sum(len(v)>4096 for v in rows),
                         api_cases=len(checks),api_mismatch=mismatches)
    if other:
        rows,info=slice_audio(folder)
        report['external_source']=info
        if rows:consume('different',rows)
    else:
        known=fetch(folder,'history')
        x=np.zeros((20,4096),'<f4')
        for j,v in enumerate(known):
            n=min(4096,len(v))
            x[j,:n]=v[:n].astype('f8')/32768
        digest=pin(x.tobytes())
        need(digest=='a05abdf3d5263412abc96bf4ee8d422e88038dab9f87b64d7e7abf5af0a3a9bc')
        _,prior,vector=ref.prior(known,'hia48')
        _,fast,q=ref.prior(known,'f64')
        report['history']=dict(pcm=digest,q24=pin(vector.tobytes()),
                                f64_diff=int(np.count_nonzero(vector!=q)),
                                gate_changes=int(np.sum(decisions({'old':prior},ref.tau)['old']!=
                                                         decisions({'old':fast},ref.tau)['old'])))
        data['history_old']=prior
        report['probes']=probes(organ)
        consume('same',fetch(folder,'same'))
        rows=fetch(folder,'held')
        consume('held',rows)
        consume('noise',noise(rows))
        # Two different words in one slot. Exact pairing is fixed before decoding.
        joined=[np.concatenate((a,np.zeros(800,'<i2'),b))for a,b in zip(rows[::2],rows[1::2])]
        consume('pair',joined)
    report['signatures']=signature(data)
    label='OTHER' if other else 'HELD'
    text=json.dumps(report,indent=1,sort_keys=True)+'\n'
    with (folder/(label+'.npz')).open('xb') as fd:np.savez(fd,**data)
    with (folder/(label+'.json')).open('x') as fd:fd.write(text)
    print(pin(text.encode()))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:3]),other='--other' in sys.argv)
