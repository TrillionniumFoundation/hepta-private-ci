"""Independent single-pulse replay of the 0.1B analytical-DCT profile.
Only the frozen lexical prior, row weights and codebook are shared data.
No imports from field.py, stem.py, spectral.py or byte_model.py.
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
from scipy.fft import dct,idct

ROOT=Path(__file__).resolve().parent
LAG=ROOT.parent/'causal_lag_20261229'
BYTE=ROOT.parent/'causal_bytes_20261229'
READOUT=BYTE/'results'/'0.1B'
BODY=ROOT.parent/'causal_stem_20261229'/'results'/'0.1B'/'weights.npz'
FREEZE='32dc5814cbada8f46a522e4a9a3c87aba3e759ed0b4b3b9c177e31cf81ef46c8'
BUILD='d366f38fa75d06cfe162a71cb0cb16701de96c3f3cba6d3bd7b3515632be2a88'
F=np.float32
Q=2**24
D=1024


def need(test,message):
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(a):
    return sha(a.tobytes(order='C'))


def validate():
    manifest=(LAG/'FREEZE.sha256').read_bytes()
    need(sha(manifest)==FREEZE,'frozen inputs')
    for line in manifest.decode('ascii').splitlines():
        expected,f=line.split('  ')
        need(sha((LAG/f).read_bytes())==expected,'protocol identity')
    recipe=(READOUT/'build.json').read_bytes()
    need(sha(recipe)==BUILD,'build manifest')
    meta=json.loads(recipe)
    need(sha(BODY.read_bytes())==meta['identity']['base'],'base archive')
    return meta


def initial():
    x=.825
    z=math.exp(-x)
    h=(.625+x/2)*z*z
    c=(1-z)**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(x*math.exp(-4*x)-(1-z))
    a=.5/(.5+h)
    b=(3*c+9*(1+3*x)*math.exp(-3*x)+4*h*a)/16
    return F(b),F(a)


def pulse(v,t):
    # Single step from equilibrium. All non-linear terms use FP32, words are floored.
    x=.825-v
    u=x.clip(min=0)
    z=np.exp(-u)
    gap=-np.expm1(-u)
    call=gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call+=(640/3711)*(u*np.exp(-4*u)-gap)
    put=(1+3*u)*np.exp(-3*u)
    hit=(.625+.5*u)*z*z
    below=x<0
    hit[below]=1-.375*np.exp(2*x[below])
    hit.clip(0,1,out=hit)
    dt=.05+.95/(1+np.exp(-t.clip(-50,50)))
    rate=hit+.5
    eq=.5/rate
    slow=np.exp(-.75*dt)
    fast=np.exp(-rate*dt)
    k=np.abs(rate-.75)*dt
    kernel=-np.expm1(-k)/np.where(k==0,1,k)
    kernel[k==0]=1.
    coupling=.1875*hit*dt*np.maximum(slow,fast)*kernel
    target=(3*call.clip(0,1)+9*put+4*eq*hit)/16
    def word(a):
        return np.floor(a.astype('d')*Q).astype(np.int64)
    c=word(slow)
    g=word(coupling)
    intercept=word((1-slow)*target-coupling*eq)
    aa=word(fast)
    ia=word((1-fast)*eq)
    need(min(t.min() for t in (c,g,intercept,aa,ia))>=0 and
         max((c+g+intercept).max(),(aa+ia).max())<=Q,'state row domain')
    b,a=initial()
    new_b=((c*int(Q*b)+g*int(Q*a)+(1<<23))>>24)+intercept
    new_a=((aa*int(Q*a)+(1<<23))>>24)+ia
    need(max(new_b.max(),new_a.max())<=Q,'state domain')
    return new_b.astype(F)*(6/Q)-6*b


def replay(meta):
    with np.load(BODY,allow_pickle=False) as archive:
        need(str(archive['preset'])=='0.1B' and float(archive['gain'])==.25,'0.1B')
        code=archive['book']
        need(digest(archive['head'])==meta['identity']['original_head'],'frozen control head')
    p=np.arange(D)
    sign=np.where((p*(73+17*p))%199<99,1,-1).astype(F)
    lookup=p[:,None]*(2*p+1)%(4*D)
    lookup[0,:]=4*D
    inputs=code[lookup]*sign*8
    need(digest(inputs)==meta['identity']['projection'],'lexical input projection')
    x=np.zeros((D+1,D),dtype=F)
    x[1:]=inputs
    factor=F(.25)/F(math.sqrt(24))
    for layer in range(24):
        offset=((p+layer*37)%D+.5)/D
        def transform(v,slot):
            j=4*layer+slot+1
            source=(p+31*j+3)%D
            columns=sign[(source+7*j)%D]
            raw=np.ascontiguousarray((v[:,source]*columns).astype(np.float64))
            op=dct if slot==3 else idct
            y=op(raw,norm='ortho',workers=1)
            loc=(p-17*j-1)%D
            scale=(.25,.125,.25,1.)[slot]
            return np.ascontiguousarray((y[:,loc]*sign[(p-13*j)%D]*scale).astype(F))
        advance=pulse(transform(x,0),transform(x,1)+(-2.5+4*offset).astype(F))
        gate=transform(x,2)+(.25-.5*offset).astype(F)
        x+=factor*transform(advance/(1+np.exp(-gate.clip(-50,50))),3)
    keys=np.column_stack((x,np.ones(len(x),F)))
    need(digest(keys.astype('d'))==meta['keys'],'reconstructed key identity')
    return keys


def make_parent():
    meta=validate()
    keys=replay(meta)
    # Shared author-designed vocabulary only. Do not call its production encoder.
    spec=importlib.util.spec_from_file_location('frozen_prior',BYTE/'english.py')
    authored=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(authored)
    lex=authored.Field(D)
    need(digest(lex.y)==meta['identity']['logits'],'authored prior')
    head=np.concatenate([np.load(READOUT/f'rows{i:03d}.npy',allow_pickle=False)
                         for i in range(0,256,32)])
    need(head.shape==(256,D+1) and head.dtype==F and digest(head)==meta['matrix'],'byte head')
    logits=keys[1:]@head.T
    err=float(abs(logits-lex.y).max())
    need(err<2e-5,'projection residual')
    tables=[]
    for z in (logits,lex.y):
        prob=[]
        for row in z:
            top=float(max(row))
            vals=[math.exp(float(x)-top) for x in row]
            total=math.fsum(vals)
            prob.append([x/total for x in vals])
        tables.append(prob)
    record=dict(keys=meta['keys'],head=meta['matrix'],body=meta['identity']['base'],
                rows=1025,d=1024,layers=24,max_logit_error=err,output=digest(logits))
    return lex,tables,record


if __name__=='__main__':
    print(json.dumps(make_parent()[-1],indent=2))
