"""Recover the held future frames only after the issuer's predictions have been sealed."""
import json, sys, zipfile
from hashlib import sha256
from pathlib import Path
import numpy as np

TAGS=('0.1B','0.5B','1B')
BASE=('persist','mean','last','smooth','original')
ARCHIVE='411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb'


def need(v):
    if not v:
        raise ValueError('sealed motion contract')


def sha(b):
    return sha256(b).hexdigest()


def summary(a,b):
    d=a-b
    q=d*d
    w=q.mean((1,2,3,4))
    mse=float(w.mean())
    delta=np.diff(d,axis=1)
    bias=d.mean(axis=1)
    return dict(mse=mse,mae=float(abs(d).mean()),psnr=float(-10*np.log10(max(mse,1e-30))),
                by_capture=[float(x.mean()) for x in np.split(w,2)],
                by_horizon=q.mean((0,2,3,4)).tolist(),windows=w.tolist(),p90=float(np.quantile(w,.9)),
                shared_bias=float((bias*bias).mean()),difference_mse=float((delta*delta).mean()),
                predicted_delta=float(abs(np.diff(a,axis=1)).mean()),
                true_delta=float(abs(np.diff(b,axis=1)).mean()))


def compare(x,y):
    rel=1-x['mse']/y['mse']
    hw=sum(a<b for a,b in zip(x['by_horizon'],y['by_horizon'],strict=True))
    nw=sum(a<b for a,b in zip(x['windows'],y['windows'],strict=True))
    npair=sum(a<=b for a,b in zip(x['by_capture'],y['by_capture'],strict=True))
    return dict(relative_gain=rel,horizons=hw,wins=nw,nonworse_captures=npair,
                passed=rel>=.01 and hw>=3 and nw>17 and npair==2)


def judge(path,folder,pin):
    raw=(folder/'ISSUED.json').read_bytes()
    need(sha(raw)==pin and len(pin)==64)
    log=json.loads(raw)
    keys={*BASE,*TAGS,'zero',*(k+'_swap' for k in TAGS)}
    need(set(log['catalog'])==keys and log['archive']==sha(path.read_bytes())==ARCHIVE)
    need(log['readouts']==792064 and log['catalog']['persist']==log['catalog']['zero'])
    with zipfile.ZipFile(path) as z:
        frames=np.frombuffer(z.read('test.rgb8'),'u1').reshape(2,24,32,32,3).astype('<f4')/255
    future=np.concatenate([v[np.arange(17)[:,None]+np.arange(4,8)] for v in frames]).astype(float)
    results={}
    for k in sorted(keys):
        a=np.load(folder/(k+'.npy'),allow_pickle=False)
        need(a.dtype==np.dtype('<f4') and a.shape==future.shape and a.min()>=0 and a.max()<=1)
        need(sha(a.data)==log['catalog'][k])
        results[k]=summary(a.astype(float),future)
    report={}
    for i,k in enumerate(TAGS):
        controls={j:compare(results[k],results[j]) for j in (*BASE,*TAGS[:i])}
        sensitive=results[k]['mse']<min(results[j]['mse'] for j in ['zero',k+'_swap'])
        report[k]=dict(compares=controls,placement=sensitive,
            passed=sensitive and all(controls[j]['passed'] for j in BASE),
            scaling=(all(controls[j]['passed'] for j in TAGS[:i]) if i else None))
    return dict(seal=pin,windows=len(future),channels=future.size,scores=results,decisions=report)


if __name__=='__main__':
    print(json.dumps(judge(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),indent=2,sort_keys=True,allow_nan=False))
