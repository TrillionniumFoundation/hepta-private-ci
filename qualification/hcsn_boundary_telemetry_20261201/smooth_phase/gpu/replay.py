"""Independent NumPy CPU inference from archived weights and raw coordinates.

The model protocol and GPU payload are untouched. This verifier uses no Torch,
optimizer, fitting labels, or model selection. FP32 arithmetic is not bitwise
portable: report observed differences, and flag logits above a predeclared
2e-4 absolute screening tolerance rather than pretending exact kernel identity.
"""
import base64
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np

HERE=Path(__file__).resolve().parent
F=np.float32
R=F(.8)
IC=F(.28537425643360936)
RATE=F(1.1787339592588628)


def price(x,coeff):
    coordinate=np.clip(x*F(1024/.8),F(0),F(1024))
    index=np.minimum(coordinate.astype(np.int64),1023)
    t=(coordinate-index.astype(F))[...,None]
    c=coeff[index]
    value=((c[...,3]*t+c[...,2])*t+c[...,1])*t+c[...,0]
    return value[...,0],value[...,1]


def field(phi,drive,coeff,arm):
    cosine=np.cos(phi*F(.5))**2
    intrinsic=drive
    if arm=='circle_native':
        a,loss=price(R*cosine,coeff)
        intrinsic=drive+IC+F(.4)*loss-F(.2)*a
    value=F(2)*np.sin(phi*F(.5))**2+F(2)*cosine*intrinsic
    return value*RATE if arm=='circle_plain_rate' else value


def step(phi,drive,coeff,arm,substeps=4):
    h=F(.2/substeps)
    for _ in range(substeps):
        k1=field(phi,drive,coeff,arm)
        k2=field(phi+h*F(.5)*k1,drive,coeff,arm)
        k3=field(phi+h*F(.5)*k2,drive,coeff,arm)
        k4=field(phi+h*k3,drive,coeff,arm)
        phi=phi+(h/F(6))*(k1+F(2)*k2+F(2)*k3+k4)
    return phi


def unpack(snapshot):
    weights={}
    for name,item in snapshot.items():
        raw=base64.b64decode(item['data_base64'],validate=True)
        assert hashlib.sha256(raw).hexdigest()==item['sha256']
        weights[name]=np.frombuffer(raw,dtype='<f4').reshape(item['shape'])
    return weights


def predict(x,weights,coeff,arm,substeps=4):
    n=len(x)
    r=np.zeros((n,24),dtype=F)
    total=r.copy();phi=r.copy();voltage=r.copy();trace=r.copy()
    for token in x.transpose(1,0,2):
        p=token@weights['input.weight'].T+weights['input.bias']+r@weights['recurrent.weight'].T
        if arm=='tanh_rnn':
            r=np.tanh(p)
        else:
            drive=F(1.4)/(F(1)+np.exp(-p))-F(.2)
            if arm.startswith('circle_'):
                phi=step(phi,drive,coeff,arm,substeps)
                r=np.sin(phi*F(.5))**2
            elif arm=='hard_phase':
                current=F(.5)+drive
                free=current+(voltage-current)*F(np.exp(-.2))
                hit=free>=F(.5)
                safe_current=np.where(hit,current,F(1))
                safe_voltage=np.where(hit,voltage,F(0))
                residual=F(.2)-np.log((safe_current-safe_voltage)/(safe_current-F(.5)))
                voltage=np.where(hit,-safe_current*np.expm1(-residual),free)
                trace=trace*F(np.exp(-.2))+np.where(hit,np.exp(-residual),F(0))
                phase=np.clip(F(2)*voltage,F(0),F(1))
                bump=np.exp(F(4)-F(1)/np.maximum(phase*(F(1)-phase),F(1e-7)))
                r=(trace+phase+F(.2)*bump)/F(3.6)
            elif arm=='lif_surrogate':
                current=F(.5)+drive
                for _ in range(4):
                    free=current+(voltage-current)*F(np.exp(-.05))
                    spike=(free>=F(.5)).astype(F)
                    voltage=free*(F(1)-spike)
                    trace=trace*F(np.exp(-.05))+spike
                r=(trace+F(2)*voltage)/F(3.4)
            else:
                raise ValueError(arm)
        total+=r
    feature=np.concatenate((total/F(8),r),axis=1)
    mean=feature.mean(1,keepdims=True)
    variance=((feature-mean)**2).mean(1,keepdims=True)
    feature=(feature-mean)/np.sqrt(variance+F(1e-5))
    return feature@weights['head.weight'].T+weights['head.bias']


def main():
    start=perf_counter()
    result=json.loads((HERE/'result.json').read_text())
    data=np.load(HERE/'fixture.npz',allow_pickle=False)
    predictions=np.load(HERE/'predictions.npz',allow_pickle=False)
    x=(data['test_raw'].astype(F).reshape(-1,8,2)-data['mean'].astype(F))/data['std'].astype(F)
    rows=[]
    for row in result['rows']:
        seed,arm=row['seed'],row['arm']
        checkpoint=row['checkpoints'][-1]
        weights=unpack(checkpoint['parameter_state'])
        before=perf_counter()
        z=np.concatenate([predict(part,weights,data['coeff32'],arm) for part in np.array_split(x,7)])
        seconds=perf_counter()-before
        gold=predictions[f'{seed}_{arm}_128_test_logits']
        delta=np.abs(z-gold)
        sorted_logits=np.sort(gold,axis=1)
        margins=sorted_logits[:,-1]-sorted_logits[:,-2]
        disagrees=z.argmax(1)!=gold.argmax(1)
        rows.append(dict(seed=seed,arm=arm,n=len(x),cpu_seconds=seconds,
                         logits_max_absolute_difference=float(delta.max()),logits_rms_difference=float(np.sqrt(np.mean(delta**2))),
                         prediction_disagreements=int(disagrees.sum()),
                         disagreement_indices=np.flatnonzero(disagrees).tolist(),
                         disagreement_original_margins=margins[disagrees].tolist(),
                         absolute_logits_screen_pass=bool(delta.max()<2e-4)))
    output=dict(schema='hcsn-smooth-phase-numpy-replay-v1',numpy=np.__version__,all_rows=rows,
                elapsed_seconds=perf_counter()-start,tolerance=2e-4,
                all_logits_screen_pass=all(r['absolute_logits_screen_pass'] for r in rows),
                all_classes_agree=all(r['prediction_disagreements']==0 for r in rows),
                use='post-fit numerical verification only; no training, model selection, or accuracy optimization')
    (HERE/'replay_results.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    print(json.dumps(output,indent=2))


if __name__=='__main__':
    main()
