"""Repeat the whole classify, fire, observe and erase cycle without assigning a new state."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from charge.replay import design, packed, TASKS, ROOT
from charge.pulse import launch
from implicit.cell import TABLE
from overwrite.replay import norm


def trial(data,exe,name,idle,inspect=None,extended=False,model=None):
    x,w,y,scale,_=design(data,name) if model is None else model
    c,n=w.shape[1],len(x)
    buf=(TABLE.astype("<f8").tobytes()+np.array([n,c,13 if extended else 2,idle],"<i4").tobytes()
         +np.array([scale],"<f8").tobytes()+w.T.astype("<f8").tobytes()+x.astype("<f8").tobytes())
    z=subprocess.run([exe],input=buf,check=True,stdout=subprocess.PIPE)
    raw=np.frombuffer(z.stdout,"<f8").reshape(n,c,21)
    assert (raw[:,:,20]==(13 if extended else 2)).all()
    assert np.isfinite(raw).all()
    top=lambda k:float(abs(raw[:,:,k]).max())
    base=x@w
    ref=base.argmax(1)
    pred=packed(raw[:,:,8],19)[0]/(.45*scale)
    decoded=pred.argmax(1)
    alt=(packed(raw[:,:,19],19)[0]/(.45*scale)).argmax(1)
    assert np.array_equal(decoded,ref)
    margin=np.sort(pred,axis=1)[:,-2:]
    gap=float(np.diff(margin,axis=1).min())
    pulse=raw[:,:,9]
    np.testing.assert_array_equal(launch(pred),pulse)
    active=pulse==-.5
    assert np.all(active.sum(1)==1) and np.all(pulse[~active]==0.)
    r=norm(raw[:,:,11],raw[:,:,12])
    q=np.max(abs(raw[:,:,13:15]),axis=2)
    observed=q.argmax(1)
    end=norm(raw[:,:,16],raw[:,:,17])
    a=active[:-1].astype(int)
    trans=np.bincount((2*a+active[1:]).ravel(),minlength=4)
    t=np.arange(n)
    age=103+(47*t)%152+34+t%5
    assert (age[:,None]==raw[:,:,18]).all()
    assert np.array_equal(ref,observed)
    if inspect is not None:
        inspect(raw,scale,ref)
    return dict(task=name,rows=n,lanes=c,idle=idle,updates=int(c*(n*(idle+1+1024+1+(13 if extended else 2)+1+67)+age.sum())),
                transfer_bytes=int(n*((19*c+7)//8)),initial=top(0),offset_error=top(1),
                step_error=top(2),prefix_error=top(3),fast=top(4),slow_offset=top(5),
                main_drive=top(6),terminal_score_error=float(abs(raw[:,:,7]/(.45*scale)-base).max()),
                min_gap=gap,projected_peak=top(7),return_drive=top(10),return_end=float(r.max()),
                return_ticks=13 if extended else 2,
                min_active=float(q[active].min()-.007),max_quiet=float(q[~active].max()+.007),
                erase_drive=top(15),erase_end=float(end.max()),changed=int((ref!=observed).sum()),
                correct=int((y==observed).sum()),uncorrected_changes=int((ref!=alt).sum()),
                uncorrected_correct=int((y==alt).sum()),transitions=trans.tolist())


def check(rows):
    assert [(r["idle"],r["task"]) for r in rows]==[(j,k) for j in (0,32) for k in TASKS]
    assert [r["correct"] for r in rows]==[328,2713,327]*2
    for r in rows:
        assert r["return_ticks"] in (2,13)
        assert r["transfer_bytes"]==r["rows"]*((r["lanes"]*19+7)//8)
        assert 0<r["initial"]<.00072 and r["offset_error"]<2e-12
        assert r["step_error"]<1e-11 and r["prefix_error"]<1.1e-8
        assert r["fast"]<.02917 and r["slow_offset"]<.02 and r["main_drive"]<.14
        assert r["min_gap"]>1e-5 and r["projected_peak"]<.003
        assert max(r["return_drive"],r["erase_drive"])<.53
        assert max(r["return_end"],r["erase_end"])<.0003
        assert r["max_quiet"]<.0145<r["min_active"] and r["changed"]==0
        assert sum(r["transitions"])==(r["rows"]-1)*r["lanes"]


if __name__=="__main__":
    assert __debug__
    extended="--extended" in sys.argv
    data=[a for a in sys.argv[1:] if not a.startswith("--")]
    assert len(data)<=1
    path=ROOT/("extended.json" if extended else "stream.json")
    if data:
        rows=[]
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"stream"
            subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",ROOT/"stream.cpp","-o",exe],check=True)
            for idle in (0,32):
                for name in TASKS:
                    rows.append(trial(data[0],exe,name,idle,extended=extended))
                    print(rows[-1],flush=True)
        check(rows)
        if "--write" in sys.argv:
            path.write_text(json.dumps(rows,indent=2)+"\n")
    saved=json.loads(path.read_text())
    check(saved)
    if data:
        for a,b in zip(rows,saved,strict=True):
            for k,v in a.items():
                if isinstance(v,float):
                    assert abs(v-b[k])<1e-9
                else:
                    assert v==b[k]
    print("Verified sequential reuse with and without inter-sample quiet periods.")
