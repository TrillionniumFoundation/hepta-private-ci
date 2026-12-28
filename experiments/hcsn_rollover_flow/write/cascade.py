"""Compose solved task scores with implicit spiking and two successive quote receivers."""
from fractions import Fraction as F
import csv
import io
from pathlib import Path
import sys
import numpy as np

from implicit.cell import R0,step
from implicit.link import transfer
from implicit.tube import NOISE,PULSE_WIDTH,WRITE_ERROR,READ_ERROR
from solve.openloop import sequences
from solve.quant import Q,decode
from write.lift import initialize

D=Path(__file__).resolve().parent


def control(j):
    v=(j/.026)**10
    return -.5*v/(1+v)


def read(first,second):
    v=((first*first+second*second)/(2*.0145**2))**12
    return -.5*v/(1+v)


def bounds():
    w=lambda j:F(1,2)*j**10/(j**10+F(".026")**10)
    assert w(F(".00484"))+WRITE_ERROR<NOISE
    assert w(F(".05087"))-WRITE_ERROR>F(1,2)-PULSE_WIDTH
    assert WRITE_ERROR<PULSE_WIDTH
    return [float(w(F(".00484"))),float(w(F(".05087")))]


def exercise(initial,winner,rng,lag):
    # Oppose the true firing mode at each read, without exceeding the error budgets.
    def sign():
        return rng.choice([-1.,1.],size=initial.shape)
    h=np.full_like(initial,R0)
    s=np.zeros_like(h)
    s,h=step(s,h,initial+float(WRITE_ERROR)*sign(),.45,1.)
    mins=[]
    for t in range(2,104+lag):
        s,h=step(s,h,sign()*float(NOISE),.45,1.)
        if t in (103,103+lag):
            z=np.expm1(s)
            mag=np.where(winner,np.maximum(abs(z)-float(READ_ERROR),0),abs(z)+float(READ_ERROR))
            mins.append(np.copysign(mag,z))
    nxt=transfer(*mins)
    np.testing.assert_allclose(nxt,read(*mins),rtol=1e-13,atol=1e-24)
    assert np.isfinite(nxt).all()
    assert np.max(abs(nxt[~winner]))+float(WRITE_ERROR)<float(NOISE)
    assert np.max(abs(.5+nxt[winner]))+float(WRITE_ERROR)<float(PULSE_WIDTH)
    return nxt


def replay(root):
    results=[]
    for task in ("av","har","digits"):
        seed,labels,ref,mean,h,ratio,sigma,v,_,_=sequences(root,task,D.parent/"solve")
        rng=np.random.default_rng(735+seed)
        blocks=[]
        for power in range(13,20):
            scores,_=decode(h,2**power,ratio,v,sigma,mean,'q24')
            y=np.rint(scores/sigma*Q)/Q
            err=rng.choice([-1.,1.],size=y.shape)/(8*Q*y.shape[1])
            p=control(initialize(y+err))
            first=ref.argmax(1)
            win=np.eye(y.shape[1],dtype=bool)[first]
            assert p[~win].min()>-1.e-7 and p[win].max()<-.48
            np.testing.assert_array_equal((-p).argmax(1),first)
            blocks.append(p)
        # Exercise all scales at the level of the initial drive. Use the worst
        # entry of each population to form one additional stress-test initialization.
        bank=np.asarray(blocks)
        stress=np.where(win,bank.max(0),bank.min(0))
        for tag,initial in (("L65536",blocks[3]),("envelope",stress)):
            out=initial
            for idx,lag in enumerate([34,38],1):
                out=exercise(out,win,rng,lag)
                pred=(-out).argmax(1)
                changed=int(sum(pred!=first))
                assert changed==0
                results.append(dict(task=task,seed=seed,source=tag,read=idx,lag=lag,
                    windows=len(out),units=out.size,initial_low_max=format(-initial[~win].min(),".7g"),
                    initial_high_min=format(-initial[win].max(),".7g"),
                    low_max=format(-out[~win].min(),".7g"),high_min=format(-out[win].max(),".7g"),
                    changed=changed,correct=int(sum(pred==labels.argmax(1)))))
    assert sum(int(r["windows"]) for r in results[::4])==3847
    w=io.StringIO()
    writer=csv.DictWriter(w,list(results[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    return w.getvalue()


if __name__=="__main__":
    print("Write magnitude, worst low and worst high",bounds())
    if len(sys.argv)>1:
        value=replay(sys.argv[1])
        if "--write" in sys.argv:
            (D/"cascade.csv").write_text(value)
        else:
            assert value==(D/"cascade.csv").read_text()
    with (D/"cascade.csv").open() as f:
        rows=list(csv.DictReader(f))
        assert len(rows)==12 and all(int(r["changed"])==0 for r in rows)
        assert sum(int(r["units"]) for r in rows[::4])==23442
    print("Checked two implicit receivers on 3847 held-out decisions plus envelope tests.")
