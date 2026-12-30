"""One-pass rank readout. Works without training data. Host numerics, HIA agreement."""
import json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from sensor_tiers import bank as B
from sensor_tiers.selective import E32,E64,certify_norm,statuses
from digit_pipeline.pipeline import Record,check,tag,ranked,sensor
from modal_alarm.cell import PulseGate

BANK_PIN='dfdffc15c1cecb07df6a7a4e93cc2619d9b28aa49b892cdb43c03555322cdf6c'


def features(records):
    check(type(records) in (tuple,list) and 1<=len(records)<=2048 and all(type(r) is Record for r in records))
    pen,grid,waves=([sensor(k,getattr(r,k)) for r in records] for k in B.D.MODES)
    return [B.kernel(v) for v in (B.pen_features(np.stack(pen)/50.-1),
            B.D.optical(np.stack(grid)),B.D.voice(waves))]


def carry(q,w,approx,lower):
    # Reject rows if even the local winner cannot improve the previous maximum.
    proposed=approx.max(1).astype('f8')
    rows=np.flatnonzero(proposed>=lower-(E32+2*E64))
    if not len(rows):
        return 0
    cut=np.maximum(proposed[rows]-2*(E32+E64),lower[rows]-(E32+2*E64))
    # Use an F64 threshold. A rounded-up F32 cut could exclude a borderline key.
    ii,jj=np.nonzero(approx[rows].astype('f8')>=cut[:,None])
    ii=rows[ii]
    for a in range(0,len(ii),4096):
        src=ii[a:a+4096]
        dst=jj[a:a+4096]
        value=np.einsum('ij,ij->i',q[src],w[dst],dtype=np.float64,casting='safe',optimize=False)
        check(value.dtype==np.float64 and np.isfinite(value).all())
        np.maximum.at(lower,src,value)
    return len(ii)


def progress(weights,queries,end='1B'):
    raw=(HERE/'BANK.json').read_bytes()
    check(tag(raw)==BANK_PIN and end in B.SIZES.values())
    manifest=json.loads(raw)
    check(manifest['source']==tag(Path(B.__file__).read_bytes()))
    check(len(queries)==3 and 1<=len(queries[0])<=2048)
    n=len(queries[0])
    for x in queries:
        check(x.shape==(n,384) and x.dtype==np.dtype('<f4') and np.isfinite(x).all())
        certify_norm(x)
    top=np.full((3,n,10),-np.inf,dtype='f8')
    refined=full=consumed=0
    for i,pin in enumerate(manifest['shards']):
        data=(Path(weights)/B.name(i)).read_bytes()
        check(pin['id']==i and tag(data)==pin['sha256'])
        consumed+=len(data)
        block=np.frombuffer(data,'<f4').reshape(B.SHAPE)
        certify_norm(block)
        pos=0
        for m,query in enumerate(queries):
            counts=np.array(manifest['classes'][m])*B.GROUP
            segment=block[pos:pos+counts.sum()]
            score=query@segment.T
            check(np.isfinite(score).all())
            full+=int(score.size)
            k=0
            for d,count in enumerate(counts):
                refined+=carry(query,segment[k:k+count],score[:,k:k+count],top[m,:,d])
                k+=int(count)
            pos+=k
        check(pos==len(block))
        if i+1 in B.SIZES:
            key=B.SIZES[i+1]
            check(full*384==manifest['tiers'][key]['scalars']*n and np.isfinite(top).all())
            yield key,top.copy(),dict(full=full,refined=refined,bytes=consumed)
            if key==end:
                break


def infer(weights,records,tier='0.1B'):
    queries=features(records)
    op=PulseGate()
    for key,scores,read in progress(weights,queries,tier):
        if key!=tier:
            continue
        valid,_=statuses(scores,E64)
        decisions=[]
        for i in range(len(records)):
            if not valid[:,i].all():
                decisions.append(dict(status='precision_review',digit=None))
                continue
            ranks=[list(ranked(row[i])) for row in scores]
            d=op.read(ranks,3)
            decisions.append(dict(status='agreement' if d is not None else 'conflict',digit=d))
        return dict(authority='DENY_ALL',external_actions=0,executed=False,decisions=decisions,
                    read=read,bank=BANK_PIN,tier=key,gate=op.op.calls['gate'])
    raise ValueError('missing tier')
