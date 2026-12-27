"""Native five-byte transport for all frozen held-out dot products."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.linalg import hadamard
from distributed.fit import LAMBDA, N
from entropy.study import features
from flow.paired import load
from implicit.cell import TABLE
from onset.margin import witness

HERE=Path(__file__).resolve().parent


def exercise(data,exe,tmp):
    table=tmp/"calibration"
    command=[str(exe),"--onset",str(table)]
    def reject(blob):
        p=subprocess.run(command,input=blob,capture_output=True)
        assert p.returncode!=0 and not p.stdout
    calibration=TABLE.astype("<f8").tobytes()
    table.write_bytes(calibration[:-1]+bytes([calibration[-1]^1]))
    valid=np.zeros(1+N,dtype="<f8")
    valid[0]=.001
    reject(valid.tobytes())
    table.write_bytes(calibration)
    for blob in (b"",valid[:-1].tobytes(),valid.tobytes()+b"0"):
        reject(blob)
    for val in (0.,-1.,np.inf,np.nan):
        bad=valid.copy()
        bad[0]=val
        reject(bad.tobytes())
    for val in (-21.,21.,np.inf,np.nan):
        bad=np.zeros(1+2*N,dtype="<f8")
        bad[0],bad[-1]=.001,val
        reject(bad.tobytes())
    records=[]
    for name in ("av","har","digits"):
        data_margin=witness(data,name)
        x,y,_,n,t=load(data,name,13)
        f=features(x,n,name)
        a=f[:n]
        h=hadamard(N,dtype=float)[:a.shape[1]]/32
        w=h.T@np.linalg.solve(a.T@a/n+LAMBDA*np.eye(len(h)),a.T@y[:n]/n)
        scale=np.float64(.017/np.sqrt(1.+25.*np.linalg.norm(w,axis=0).max()**2))
        assert list(scale.as_integer_ratio())==data_margin["scale_ratio"]
        z=f[t:]@h
        ref=z@w
        results=[]
        for i in range(0,len(z),256):
            row=z[i:i+256,None,:]*w.T[None,:,:]
            arg=scale.tobytes()+row.astype("<f8").tobytes()
            out=subprocess.run(command,input=arg,check=True,stdout=subprocess.PIPE)
            results.append(np.frombuffer(out.stdout,"<f8").reshape(-1,2))
        out=np.concatenate(results)
        assert np.isfinite(out).all()
        score=out[:,0].reshape(ref.shape)
        win=score.argmax(1)
        assert np.array_equal(win,ref.argmax(1))
        assert out[:,1].max()<.16/(2**32-1)+1.e-11
        assert abs(score-ref).max()<data_margin["score_upper"]
        records.append(dict(task=name,rows=len(z),chains=ref.size,packets=ref.size*N,
            classes=w.shape[1],correct=int(np.sum(win==y[t:].argmax(1))),changed=0,
            max_hop_drive=float(out[:,1].max()),max_score_difference=float(abs(score-ref).max())))
    return dict(rejected=12,models=records)


def check(result):
    rows=result["models"]
    assert result["rejected"]==12 and len(rows)==3
    assert [r["correct"] for r in rows]==[328,2713,327]
    assert sum(r["packets"] for r in rows)==24004608
    assert sum(r["rows"] for r in rows)==3847
    assert all(r["changed"]==0 and r["max_hop_drive"]<4.73e-11 for r in rows)


if __name__=="__main__":
    assert __debug__
    path=HERE/"native.json"
    if len(sys.argv)>1:
        with tempfile.TemporaryDirectory() as tmp:
            measured=exercise(sys.argv[1],Path(sys.argv[2]).resolve(),Path(tmp))
        check(measured)
        if "--write" in sys.argv:
            path.write_text(json.dumps(measured,indent=2)+"\n")
        print(measured)
    saved=json.loads(path.read_text())
    check(saved)
    if len(sys.argv)>1:
        for a,b in zip(saved["models"],measured["models"],strict=True):
            assert all(a[k]==b[k] for k in a if not k.startswith("max_"))
