"""Protected ACT rows for old and functional evidence. No hidden-state reuse across events."""
from hashlib import sha256
import itertools
import math
import numpy as np

from desktop_measure import physical,need,hia_action,digest,tree
from semantic_field import WEIGHTS,D


def write(folder):
    w,c,info=physical.make(folder)
    origin=info['child']
    pristine_drive=w['blocks.0.drive.weight'][1].copy()
    pristine_act=w['heads.ACT.weight'][1].copy()
    program=physical.core.r.program_for('0.1B')
    projection=w['input_projection.weight'].astype(np.float64)
    gain=(64./c.width)*math.sqrt(1./64+c.rms_eps)*physical.core.GAIN
    changed=0
    need(D==19 and w['heads.ACT.weight'].shape==(4,1024),'unexpected ACT shape')
    need(not np.any(w['heads.ACT.bias']),'ACT bias')
    for i,weights in enumerate(WEIGHTS):
        if i==1:
            continue
        row=np.zeros(32)
        row[:D]=np.asarray(weights)*5.
        drive=((row@projection.T)*gain).astype('<f4')
        act=np.zeros(c.width,dtype='<f4')
        act[-physical.core.J+i]=1
        for name,new in (('blocks.0.drive.weight',drive),('heads.ACT.weight',act)):
            changed+=int(np.count_nonzero(w[name][i]!=new))
            w[name][i]=new
    need(pristine_drive.tobytes()==w['blocks.0.drive.weight'][1].tobytes() and
         pristine_act.tobytes()==w['heads.ACT.weight'][1].tobytes(),'modified Strict64')
    return w,c,dict(parent=info['parent'],prior=origin,child=physical.core.digest(w,program),
                    parameters=info['parameters'],layers=c.layers,changed_vs_prior=changed,
                    coefficients=WEIGHTS,strict_rows_sha256=sha256(pristine_drive.tobytes()+
                    pristine_act.tobytes()).hexdigest())


def score(w,c,unique):
    """Each distinct binary event is forwarded once. No device metadata or candidate score as input."""
    bits=np.asarray(unique)
    need(bits.ndim==2 and bits.shape[1]==D and bits.dtype.kind in ('i','u') and
         np.logical_or(bits==0,bits==1).all(),'binary tuple')
    x=np.zeros((len(bits),32))
    x[:,:D]=bits/5.
    x[:,-1]=np.sqrt(1.-np.sum(x*x,axis=1))
    x=x.astype('<f4')
    raw=np.empty((len(x),4),dtype='<f4')
    for start in range(0,len(x),128):
        chunk=x[start:start+128]
        h=physical.dense_history(w,c,chunk[:,None])[:,0]
        raw[start:start+len(chunk)]=h@w['heads.ACT.weight'].T+w['heads.ACT.bias']
    values,errors=physical.core.decode(raw)
    need(np.array_equal(values,bits@np.asarray(WEIGHTS).T),'non-equivalent physical readout')
    return values.tolist(),dict(events=len(bits),decoded=int(values.size),mismatches=0,
        input_sha256=sha256(x.tobytes()).hexdigest(),raw_sha256=sha256(raw.tobytes()).hexdigest(),
        max_error=float(errors.max()),limit=float(physical.core.SEP*.45))


def basis(w,c):
    # State is the only old bit used by new heads. Check each subspace separately.
    old=[bits+(0,)*10 for bits in itertools.product((0,1),repeat=9)]
    new=[(0,)*8+bits for bits in itertools.product((0,1),repeat=11)]
    cases=sorted(set(old+new))
    values,report=score(w,c,cases)
    report.update(old_cube=len(old),added_with_state_cube=len(new),hia_scores=0)
    for i,coeff in enumerate(WEIGHTS):
        for start in range(0,len(cases),32):
            expected=[v[i] for v in values[start:start+32]]
            idx,actual=hia_action.choose(cases[start:start+32],coeff,2048,1)
            need(actual==expected and idx==tree.pick(expected,2048),'HIA/physical mismatch')
            report['hia_scores']+=len(actual)
    return report
