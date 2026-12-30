"""Predefined isolated-word perturbations. The known failures are a calibration set."""
import json,hashlib
from pathlib import Path
import numpy as np
from receipt_trial import DIGITS,NEG,OTHER,VOICES,speak
import pulse_word as p
import pulse_word_audio as a

HERE=Path(__file__).resolve().parent
MODES=('plain','gain','slow','fast','white25','fast_white25')
WORDS=DIGITS+NEG+OTHER
def transform(raw,mode,j):
    if mode=='plain':
        return raw
    x=np.frombuffer(raw,dtype='<i2').astype(np.float64)
    if mode=='gain':
        x*=0.45
    rate={'fast':1.08,'slow':0.92,'fast_white25':1.05}.get(mode,1.)
    if rate!=1.:
        x=np.interp(np.arange(0,len(x)-1,rate),np.arange(len(x)),x)
    if mode in ('white25','fast_white25'):
        a=np.sqrt(np.mean(x**2))/10**(25/20)
        x=x+a*np.random.Generator(np.random.PCG64(402136+j)).standard_normal(len(x))
    return np.clip(np.rint(x),-32768,32767).astype('<i2').tobytes()

def assessment(symbols,packets,emissions,decimal=False):
    rows=[]
    for t,e in zip(packets,emissions,strict=True):
        if decimal:
            x=''.join(symbols[int(y)] for y in t)
            out=x if '?' not in x else None
        else:
            x=''.join(symbols[int(y)] for y in e)
            out=p.read(x,21,True)
        rows.append('reject' if out is None else 'correct' if out==t else 'wrong')
    alphabet=range(10) if decimal else (1,4)
    return dict(rows=rows,correct=rows.count('correct'),wrong=rows.count('wrong'),
                reject=rows.count('reject'),hits=sum(symbols[k]==str(k) for k in alphabet),
                aliases=sum(v!='?' for k,v in enumerate(symbols) if k not in alphabet),
                outputs=symbols)

def evaluate():
    first=json.loads((HERE/'receipt_first.json').read_bytes())
    packets=[''.join(v) for v in first['packets']]
    emit=[p.emit(v,True) for v in packets]
    out={}
    for iv,voice in enumerate(VOICES):
        raw=[speak(w,voice) for w in WORDS]
        p.need(first['audio'][voice]['pcm_sha256']==[hashlib.sha256(w).hexdigest() for w in raw],
               'source synthesis changed')
        lengths=[len(x)//2 for x in raw]
        def cost(rows):
            return sum(sum(lengths[int(s)] for s in x) for x in rows)
        result=dict(decimal_samples=cost(packets),binary_samples=cost(emit),modes={})
        for mode in MODES:
            source=[transform(v,mode,iv*len(raw)+j) for j,v in enumerate(raw)]
            stats=[a.base.recognize(v) for v in source]
            decimal=''.join('?' if d is None else str(d) for d,m in stats)
            if mode=='plain':
                p.need(decimal==first['audio'][voice]['symbols'],'baseline drift')
            plain=''.join(str(d) if d in (1,4) else '?' for d,m in stats)
            marked=''.join(a.decision(d,m) for d,m in stats)
            result['modes'][mode]=dict(
                sha256=hashlib.sha256(b''.join(source)).hexdigest(),
                word_lengths=[len(x)//2 for x in source],
                decimal=assessment(decimal,packets,emit,True),
                plain=assessment(plain,packets,emit),
                marked=assessment(marked,packets,emit))
        out[voice]=result
    return dict(raw_words=len(WORDS)*len(VOICES),utterances_per_row=110,records=out,
                rate=16000,release=False,actions=0)
if __name__=='__main__':
    print(json.dumps(evaluate(),sort_keys=True,separators=(',',':')))
