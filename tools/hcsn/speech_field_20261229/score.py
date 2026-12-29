"""Decode terminal fields before loading any evaluation PCM or lengths."""
from .model import Q,restore,inputs,need,digest,names,dct_modes,record,SPEAKERS,HERE
import json,sys
from pathlib import Path
import numpy as np

CONTROLS=['low128','band128','mean32']
def decode(folder):
    r=json.loads((folder/'ISSUE.json').read_bytes())
    _,decoder=restore(folder)
    need(r['weights']==json.loads((folder/'WEIGHTS.json').read_bytes()),'binding')
    def source(k):
        raw=(folder/(k+'.i32')).read_bytes()
        need(digest(raw)==r['outputs'][k],'terminal')
        return np.frombuffer(raw,dtype='<i4').reshape(-1,128)
    def output(s):
        return (s.astype(float)/Q)@decoder.astype(float).T
    actual=source('terminal')
    # Apply the predeclared cyclic intervention within the historical sample
    # and within each new group, so no speaker identity is transferred.
    donor=np.concatenate([np.roll(t,1,axis=0) for t in np.split(actual,[64,80,96,112,128,144])])
    decoded=dict(field=output(actual),reset=output(source('reset')),swapped=output(donor))
    return decoded,r

def metrics(y,p,mask):
    err=(p-y)*mask
    n=int(mask.sum())
    sq=np.square(err)
    mse=float(sq.sum()/n)
    energy=float(np.square(y*mask).sum()/n)
    return dict(points=n,mse=mse,mae=float(abs(err).sum()/n),snr_db=float(10*np.log10(energy/mse)),
                p90=float(np.quantile(sq.sum(1)/mask.sum(1),.90)),items=len(y))

def group(y,pred,mask,s):
    table={k:metrics(y[s],p[s],mask[s]) for k,p in pred.items()}
    def beats(keys):return all(table['field']['mse']<table[k]['mse'] for k in keys)
    return dict(metrics=table,basic=beats(['silence','reset','swapped']),above_equal_width=beats(CONTROLS))

def evaluate(source,wavs,folder):
    pred,issued=decode(folder)
    obs,length=inputs(source,wavs)
    need(digest(obs.data)==issued['inputs'] and digest(length.astype('<u4').tobytes())==issued['lengths'],'input')
    x=obs.astype(float)/32768
    valid=np.arange(4096)[None,:]<length[:,None]
    pred['silence']=np.zeros_like(x)
    for k,n in [('low128',0),('band128',65)]:
        D=dct_modes(4096,range(n,n+128))
        if n==0:D[0]=1/64
        pred[k]=(x@D.T)@D
    pred['mean32']=np.repeat(x.reshape(len(x),128,32).mean(2),32,axis=1)
    raw=json.loads((source/'actual_rog_v2/INDEPENDENT_REVIEW.json').read_bytes())
    old,new=[group(x,pred,valid,s) for s in (slice(64),slice(64,None))]
    per={sp:group(x,pred,valid,slice(64+i*16,80+i*16)) for i,sp in enumerate(SPEAKERS)}
    baseline=raw['baselines']['test']['silence']
    need(old['metrics']['silence']['points']==baseline['valid_samples']==180493 and
         abs(old['metrics']['silence']['mse']-baseline['mse'])<1.e-15,'historical')
    labels=np.array([int(a[0][0]) for a in names(source)[:64]])
    for i in range(10):
        sub=labels==i
        a=metrics(x[:64][sub],pred['silence'][:64][sub],valid[:64][sub])
        b=baseline['per_digit'][str(i)]
        need(a['points']==b['valid_samples'] and a['items']==b['utterances'] and
            abs(a['mse']-b['mse'])<1.e-15,'digit')
    origin=raw['arms']['hcsn_state']['test']['normal']['mse']
    wins=sum(v['above_equal_width'] for v in per.values())
    return dict(issued=digest((folder/'ISSUE.json').read_bytes()),historical=old,extra=new,by_speaker=per,
       original_hcsn_mse=origin,original_ratio=old['metrics']['field']['mse']/origin,
       aligned_digit_aggregates=10,above_equal_width_groups=wins,
       basic=all(g['basic'] for g in [old,new,*per.values()]),
       practical=old['above_equal_width'] and new['above_equal_width'] and wins>=5,
       hashes={k:digest(np.ascontiguousarray(v).data) for k,v in pred.items()})

if __name__=='__main__':
    source,wavs,folder=map(Path,sys.argv[1:])
    r=evaluate(source,wavs,folder)
    record(folder/'RESULT.json',r)
    print({k:r[k] for k in ('basic','practical','above_equal_width_groups','original_ratio')})
    for group in ['historical','extra']:
        print(group,{k:round(v['mse'],10) for k,v in r[group]['metrics'].items()})
