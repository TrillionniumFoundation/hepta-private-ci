"""Offline word and whole-clock recognition. Frozen models, no recordings or device I/O."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
from itertools import product
from pathlib import Path
from random import Random
import json
import os
import sys
import wave

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
sys.path.insert(0,str(ENGINE))
os.environ['OPENBLAS_NUM_THREADS']=os.environ['OMP_NUM_THREADS']='1'


def require(ok):
    if not ok:
        raise ValueError('speech verification mismatch')


PINS={
    'cue_organ/RESULTS.json':'1021d0ad8009779298e6a58567de137e4c343c51cf27f91312ebec5209ff333f',
    'cue_organ/emit.py':'de27b7427565baf18e6d49f03b1114fe58233fe6bd5f3dd76c911bfaad8ca1fb',
    'voice_independent/check.py':'b201beb4617601f0fbdd59569b3be662332f7e7181965a2baae8a23bd6849b5d',
}
for name,pin in PINS.items():
    require(sha256((ENGINE/name).read_bytes()).hexdigest()==pin)

import numpy as np
import audio_cell as A
from audio_v2 import transfer
from cue_organ import emit
from knowledge_stem import direct as D
from voice_independent import check as C
from voice_return.check import conditions
from speech import joined,speech,render,Track
from split import segments

HEADS=('direct','v1','v2')
MODES=('original','edited')
CUTS=('known','blind')
SUBSET_SEED=72831
N=96


def panel():
    source=json.loads((ENGINE/'cue_organ/RESULTS.json').read_bytes())
    values=[row['output'] for row in source['source']['java_source_results'] if row['status']=='ok']
    require(len(set(values))==len(values)==9)
    times=[s for s in product(values,repeat=4) if s[0]*10+s[1]<24 and s[2]<6]
    require(len(times)==source['composition']['simulated_times']==1188)
    return values,times,Random(SUBSET_SEED).sample(times,N)


def settings():
    # Repeat the historical speed and pitch grid. Noise spans the complete joined signal.
    return ([('fixed',1.,1.,None),('variable',1.,1.,None)]+
            [('variable',s,p,n) for s,p,n in conditions()]+
            [('tight',1.,1.,None),('variable',1.,1.,8)])


def frozen(waves,pin):
    lengths=np.array([len(w) for w in waves],np.int32)
    a=np.zeros((len(waves),4096),np.float32)
    for i,w in enumerate(waves):
        a[i,:len(w)]=w.astype(np.float32)/32768
    direct=D.scores(C.WEIGHTS,'full','voice',D.voice(waves),pin)
    heads=(direct,A.logits(a,lengths,'full'),transfer.logits(a,lengths))
    result=[]
    for s in heads:
        require(s.shape==(len(waves),10) and np.isfinite(s).all())
        y=np.argmax(s,axis=1)
        y[(s==s.max(axis=1,keepdims=True)).sum(axis=1)!=1]=-1
        result.append(y)
    return np.stack(result,axis=-1)


def extract(track,cache):
    # The only argument to the detector is the full waveform. No expected token count.
    found=segments(track.pcm)
    batches=[]
    for spans in (track.spans,found):
        if len(spans)!=4 or any(not 200<=b-a<=4096 for a,b in spans):
            batches.append([-1]*4)
            continue
        group=[]
        for a,b in spans:
            raw=track.pcm[a:b].tobytes()
            group.append(cache.setdefault(raw,len(cache)))
        batches.append(group)
    return batches,found


def summarize(cases,pin):
    cache={}
    batches=[]
    counts=Counter()
    errors=[]
    over=0
    clips=0
    digest=sha256()
    for track in cases:
        digest.update(len(track.pcm).to_bytes(4,'little')+track.pcm.tobytes())
        batch,found=extract(track,cache)
        batches.append(batch)
        clips+=track.clipped
        counts[len(found)]+=1
        if len(found)==4:
            errors.extend(abs(t-s) for pair,ann in zip(found,track.spans)
                          for t,s in zip(pair,ann))
            over+=any(not 200<=b-a<=4096 for a,b in found)
    waves=[np.frombuffer(b,'<i2') for b in cache]
    pred=np.full((len(waves)+1,3),-1,dtype=np.int8)
    for i in range(0,len(waves),256):
        stop=min(i+256,len(waves))
        pred[i:stop]=frozen(waves[i:stop],pin)
    read=pred[np.asarray(batches)] # events x cuts x words x readers
    info=dict(n=len(cases),detected=dict(sorted(counts.items())),range_refused=over,
              median_p95_max_ms=[] if not errors else
                  [float(np.quantile(errors,q,method='higher')/8) for q in (.5,.95,1.)],
              unique_pcm=len(waves),clipped_samples=clips,wave_sha256=digest.hexdigest())
    return read,info


def pack(x):
    return np.packbits(x,bitorder='little').tobytes().hex()


def outcomes(before,after,labels):
    # [mode, event, cut, word, head]. Ground truth enters after predictions.
    raw=np.stack([before,after],axis=0)
    matching=raw==np.asarray(labels)[None,:,None,:,None]
    complete=np.all(matching,axis=3)
    result={}
    bits={}
    for h,name in enumerate(HEADS):
        # Original known, original blind, edited known, edited blind.
        words=matching[:,:,:,:,h].sum(axis=(1,3)).ravel()
        runs=complete[:,:,:,h].transpose(0,2,1).reshape(4,len(labels))
        lost=np.logical_and(runs[0:2],~runs[2:4]).sum(axis=1)
        gained=np.logical_and(~runs[0:2],runs[2:4]).sum(axis=1)
        result[name]=dict(times=runs.sum(axis=1).tolist(),words=words.tolist(),
                          gained=gained.tolist(),lost=lost.tolist())
        bits[name]=[pack(row) for row in runs]
    return result,bits


def tone(times,pin):
    # Negative control only. Tone bytes are never mixed with speech or used as a boundary marker.
    rows=[]
    for digits in times:
        with wave.open(BytesIO(emit.tones(digits)),'rb') as w:
            require(w.getparams()[:3]==(1,2,8000))
            x=np.frombuffer(w.readframes(w.getnframes()),'<i2')
        rows.append(Track(x,tuple((t*8,t*8+2400) for t in emit.START),0))
    scores,record=summarize(rows,pin)
    match=scores==np.asarray(times)[:,None,:,None]
    record.update(times=match.all(axis=2).sum(axis=0).tolist(),words=match.sum(axis=(0,2)).tolist(),
                  forced_top_decisions=(scores>=0).sum(axis=(0,2)).tolist())
    return record


def run():
    k,a,b=C.verify()
    _,witness=C.witnesses(k,a)
    pin=witness['full']['direct']
    chosen,all_times,subset=panel()
    old=sha256()
    new=sha256()
    for digits in all_times:
        original=speech(digits,False)
        require(original==emit.speech(digits))
        old.update(original)
        edited=speech(digits,True)
        new.update(edited)
    demo=render(bytes(16),subset[0])
    legacy=emit.render(bytes(16),subset[0],True)
    require(demo[:-1]==legacy[:-1] and demo[-1].which=='speech')
    rows=[]
    for i,(style,speed,pitch,snr) in enumerate(settings()):
        times=all_times if i==0 else subset
        details=[]
        outcomes_raw=[]
        for edited in (False,True):
            tracks=[joined(t,edited,style,speed,pitch,snr,99002+i*10000+j) for j,t in enumerate(times)]
            read,info=summarize(tracks,pin)
            details.append(info)
            outcomes_raw.append(read)
        results,bits=outcomes(*outcomes_raw,times)
        rows.append(dict(setting=[style,speed,pitch,snr],detector=details,score=results,correct_mask=bits))
    require(rows[0]['score']['v2']['times'][0]==360)
    return dict(schema='hepta.cue-speech.v1',authority='DENY_ALL',external_actions=0,
        human_judgments=0,media_files=0,numpy=np.__version__,source=PINS,
        source_sha256={n:sha256((HERE/n).read_bytes()).hexdigest() for n in ('check.py','speech.py','split.py')},
        values_in_order=chosen,all_times=len(all_times),panel_seed=SUBSET_SEED,panel_size=N,
        ordered_speech_sha256=[old.hexdigest(),new.hexdigest()],direct_and_v1=witness['full'],
        v2=b['summary']['full']['sha256'],order=['original_known','original_blind','edited_known','edited_blind'],
        cases=rows,tone_control=tone(subset,pin))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':'),allow_nan=False))
