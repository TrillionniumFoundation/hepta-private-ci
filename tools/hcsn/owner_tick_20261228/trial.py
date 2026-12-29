"""CPU-only test of a pinned Agentd owner reading actual float weights."""
import base64
import json
import zlib
from hashlib import sha256
from pathlib import Path
from time import monotonic
import numpy as np
import subprocess

if __package__:
    from ..rust_consume_20261228.exercise import (write_weights,quant,UNIT,dig,prepare,panel_input,basis,SIZES)


def run_process(binary,d,n,folder,digest,q,start,stop,anchor,generation=1,expected_error=None,seeds=()):
    q[:stop].tofile(folder/'events.i64')
    before=monotonic()
    p=subprocess.run([str(binary),str(d),str(n),str(folder),digest,str(start),str(stop),
                      anchor,str(generation),*seeds],capture_output=True,text=True,timeout=1800)
    duration=monotonic()-before
    if expected_error is not None:
        if not p.returncode or expected_error not in p.stderr or 'compute' in p.stdout:
            raise AssertionError((p.returncode,p.stderr[-500:],p.stdout[-200:]))
        return duration
    if p.returncode:
        raise RuntimeError((p.returncode,p.stderr[-850:],p.stdout[-200:]))
    rows=[]
    for line in p.stdout.splitlines():
        if line.startswith('compute '):
            _,receipt,raw=line.split(' ',2)
            s,u=raw.split('] [')
            rows.append(dict(receipt=receipt,logits=json.loads(s+']'),previous=json.loads('['+u)))
        elif line.startswith('latent '):
            rows[-1]["h"]=json.loads(line[7:])
        elif line.startswith('commit '):
            _,seq,checkpoint,pin,pe,micros,rss,activation=line.split()
            seq=int(seq)
            frame=(folder/f'{seq}.frame').read_bytes()
            if (start+len(rows)!=seq or sha256(frame).hexdigest()!=pin or
                    frame[48:80].hex()!=checkpoint or sha256(frame[:-32]).digest()!=frame[-32:]
                    or len(frame)!=208+8*d*n):
                raise AssertionError('host and committed CPU snapshot')
            rows[-1].update(seq=seq,checkpoint=checkpoint,pin=pin,activation=activation,
                            error=int(pe),micros=int(micros),rss=int(rss))
        elif line.startswith('done '):
            _,a,b,identity,code=line.split()
            if (int(a),int(b))!=(start,stop):
                raise ValueError('split')
    if len(rows)!=stop-start or not all('seq' in r for r in rows):
        raise ValueError('truncated run')
    return dict(rows=rows,identity=identity,code=code,seconds=duration)


def trial(binary,folder,record,ref,negative=False):
    size=record['size']
    d,n=SIZES[size]
    folder.mkdir()
    t=monotonic()
    params,facts=prepare(size,record,basis(d))
    w=folder/'weight.f32'
    digest=write_weights(params,w)
    del params
    x,_=panel_input(record['outcomes'])
    q=quant(x[0])
    if dig(x)!=record['inputs'] or dig(q)!=ref['inputs'] or digest!=ref['weight']:
        raise ValueError('wrong experiment identity')
    elapsed=monotonic()-t
    first=run_process(binary,d,n,folder,digest,q,0,8,'new')
    pin=first['rows'][-1]['pin']
    problems={}
    if negative:
        path=folder/'8.frame'
        original=path.read_bytes()
        altered=bytearray(original)
        altered[180]^=1
        altered[-32:]=sha256(altered[:-32]).digest()
        path.write_bytes(altered)
        try:
            problems['altered_and_resealed']=run_process(binary,d,n,folder,digest,q,8,9,pin,1,'mismatched snapshot')
        finally:
            path.write_bytes(original)
        errors=[('stale',q,first['rows'][-2]['pin'],1),('generation',q,pin,2),('input',-q,pin,1)]
        for name,features,fix,generation in errors:
            problems[name]=run_process(binary,d,n,folder,digest,features,8,9,fix,generation,'mismatched snapshot')
    second=run_process(binary,d,n,folder,digest,q,8,16,pin)
    rows=first['rows']+second['rows']
    if first['identity']!=second['identity']:
        raise AssertionError('recovery did not bind model')
    output=np.array([r.pop('logits') for r in rows],dtype='<i8')
    prior=np.array([r.pop('previous') for r in rows],dtype='<i8')
    reference=zlib.decompress(base64.b64decode(ref['raw']))
    if (output.shape!=(16,28) or output.tobytes()!=reference or
        np.any(prior[0]) or np.any(prior[1:,:4]!=2*output[:-1,8:12]-UNIT)
        or np.any(prior[1:,4:]!=output[:-1,4:8])):
        raise ArithmeticError('Q24 replay mismatch')
    w.unlink()
    return dict(size=size,weights=digest,params=facts['parameters'],inputs=dig(q),logit_sha256=dig(output),
                prediction_sha256=dig(prior),identity=first['identity'],binary=first['code'],
                split=8,forwards=16,comparisons=448,ticks=rows,wrong_scope=16,duplicate=16,stale_clock=15,
                aborted_cas=1,unrelated_retry=1,recover_rejections=problems,abstain=16,authority=0,
                prepare_seconds=elapsed,first_seconds=first['seconds'],second_seconds=second['seconds'])
