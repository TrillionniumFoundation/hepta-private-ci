"""Directed quote-only synchronization, zero coupling and noise controls."""
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import numpy as np
from .response import Cell

D=Path(__file__).resolve().parent
FILE=D/"wave.json"
BASE=[(8,.04,0,0,0.,1200),(128,.04,5,0,0.,1400),(128,.02,5,0,0.,1400),
       (128,.04,5,1,0.,1400),(128,.04,5,0,1.e-6,1400),(1024,.04,5,0,0.,2300)]
CASES=[(*s,0) for s in BASE]+[
    (1024,.04,5,0,0.,3600,0),(1024,.04,5,0,1.e-6,2400,0),
    (1024,.04,12,0,-1.e-6,2400,0),(1024,.04,12,0,-1.e-6,2400,1),
    (1024,.04,12,1,-1.e-6,2400,1),(128,.02,12,1,-1.e-6,2400,1)]
COLUMNS="edge last_outside max_tail last_cross down_count max_dx end_x max_all gap_all".split()


def hermite(y,dy):
    d=np.diff(y)
    v=dy/len(d)
    return np.column_stack((v[1:]+v[:-1]-2*d,3*d-2*v[:-1]-v[1:],v[:-1],y[:-1]))


def run(exe):
    cell=Cell(.001,True)
    grid=np.linspace(-.5,.5,32769)
    k,r,dk,dr=cell.terms(grid)
    table=np.column_stack((hermite(k*(grid-.05),dk*(grid-.05)+k),hermite(r,dr)))
    hstar=cell.equilibrium()[0][1]
    runs=[]
    for n,dt,g,mode,eta,t,anchor in CASES:
        payload=table.astype("<f8").tobytes()+f"{n} {dt} {g} {mode} {eta} {hstar:.17g} {t} {anchor}\n".encode()
        x=np.loadtxt(subprocess.check_output([exe],input=payload).decode().splitlines())
        assert np.isfinite(x).all()
        runs.append(x.tolist())
        print("dt",dt,"k",g,"mode",mode,"noise",eta,"skip",anchor,x[-1],flush=True)
    return dict(settings=[list(q) for q in CASES],columns=COLUMNS,runs=runs)


def check(saved):
    assert saved["settings"]==[list(q) for q in CASES] and saved["columns"]==COLUMNS
    for case,data in zip(CASES,saved["runs"],strict=True):
        x=np.array(data)
        assert x.shape==(case[0].bit_length()+1,9) and np.isfinite(x).all()
        assert x[0,4]>=5
        assert np.array_equal(x[1:,0],2**np.arange(len(x)-1))
        if case[2]==0:
            assert np.all(x[1:,4]==0)
        if case[-1]:
            assert x[-1,7]<.00010125 and x[-1,8]<.02411
            assert np.all(x[:,4]==x[0,4])
    a=saved["runs"]
    assert a[6][-1][7]<1.e-7 and a[7][-1][7]>.1 and a[8][-1][7]>.01
    assert a[4][-1][2]>5e-4
    return saved["runs"]


if __name__=="__main__":
    assert __debug__
    if "--full" in sys.argv or "--write" in sys.argv:
        with tempfile.TemporaryDirectory() as build:
            exe=Path(build)/"wave"
            subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off","-Wall","-Wextra",
                            D/"wave.cpp","-o",exe],check=True)
            fresh=run(exe)
            check(fresh)
        if "--write" in sys.argv:
            FILE.write_text(json.dumps(fresh,indent=2,allow_nan=False)+"\n")
    archived=check(json.loads(FILE.read_text()))
    if "--full" in sys.argv or "--write" in sys.argv:
        for x,y in zip(fresh["runs"],archived,strict=True):
            np.testing.assert_allclose(x,y,atol=2.e-7,rtol=1.e-8)
    print("Checked causal quote synchronization and controls.")
