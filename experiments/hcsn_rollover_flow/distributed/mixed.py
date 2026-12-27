"""FP32-centered replay with an independent absolute-pulse control and FP64 baseline."""
import argparse
import csv
from fractions import Fraction as Q
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import numpy as np
from scipy.linalg import hadamard
from distributed.fit import ROOT, TABLE, N, ALPHA, LAMBDA, DELTA, fit
from flow.paired import load

DEST = ROOT/"mixed.csv"
TASKS = ("av","har","digits")


def smoke(exe):
    s=subprocess.run([str(exe),"--smoke"],input=TABLE.tobytes(),stdout=subprocess.PIPE,check=True)
    row=json.loads(s.stdout)
    assert row["cases"]==26 and max(row["max_error_per_delta"])<1.e-6
    assert max(row["max_gradient_error"])<1.e-6 and max(row["max_centered_gradient_error"])<1.e-12
    assert row["refinements"]==0 and min(row["peak_fp32_slope_deviation"])>0
    print("FP32 vs unshifted binary128",row,flush=True)

    def send(x,n,*options):
        env={**os.environ,"OMP_NUM_THREADS":str(n)}
        env.pop("HCSN_MIXED_AUDIT",None)
        data=TABLE.tobytes()+np.float64(ALPHA).tobytes()+x.tobytes()
        return subprocess.run([str(exe),*options],input=data,env=env,capture_output=True)
    rows=np.vstack([np.zeros(N),np.ones(N)/N,np.random.default_rng(8108).normal(0,.001,(64,N))])
    single,multi=send(rows,1),send(rows,4)
    assert single.returncode==multi.returncode==0 and single.stdout==multi.stdout
    r=np.frombuffer(single.stdout,np.float64).reshape(len(rows),4)
    np.testing.assert_array_equal(r[0],[0,0,1,0])
    assert np.isfinite(r).all() and np.max(np.abs(r[:,0]-rows.sum(1)))<5.e-5
    shifted=send(rows,1,"--center-gradient")
    assert shifted.returncode==0
    g=np.frombuffer(shifted.stdout,np.float64).reshape(len(rows),4)
    np.testing.assert_array_equal(r[:,:2],g[:,:2])
    assert np.isfinite(g).all() and np.max(g[:,3])>0 and np.max(abs(g[:,2]))>1.e-8
    unsafe=np.zeros((1,N))
    unsafe[0,0]=1.e6
    refused=send(unsafe,1)
    assert refused.returncode==4 and not refused.stdout and b"FP32 guard failed" in refused.stderr
    print("66 chains matched with 1 and 4 threads. Guard rejected oversized input.",flush=True)


def run(data):
    records=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"mixed"
        subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off","-fno-fast-math",
                        "-fopenmp",str(ROOT/"mixed.cpp"),"-o",str(exe)],check=True)
        smoke(exe)
        if data is None:
            return None
        for task in TASKS:
            trace=Path(tmp)/task
            with patch.dict(os.environ,{"HCSN_MIXED_AUDIT":str(trace)}):
                original=fit(data,exe,task,True)
            _,y,_,_,t=load(data,task,13)
            pred=y[t:].argmax(1)
            rows,classes=y[t:].shape
            assert rows==original["test"]==original["replayed"]
            audit=np.fromfile(trace,np.float64).reshape(rows,classes,12)
            assert np.isfinite(audit).all()
            (mixed,reference,absolute,extra,nonunit,erased,grad,g64,
             dg,peak,nonzero,max_diff)=np.moveaxis(audit,2,0)
            a,b,c=(out.argmax(1) for out in (mixed,reference,absolute))
            assert int(np.sum(a==pred))==original["physical_correct"]
            error=np.abs(mixed-reference)
            record={key:original[key] for key in (
                "task","train","test","features","slots","weights","linear_correct",
                "physical_correct","changed","outside_point_bound","max_error","max_radius",
                "max_local_slope_error","min_first_weight_multiplier","max_first_weight_multiplier")}
            record.update(
                scores=rows*classes,station_calls=rows*classes*N,extra_fp32_corrections=int(extra.sum()),
                nonunit_rounded_slopes=int(nonunit.sum()),stable_correct=int(np.sum(b==pred)),
                changed_vs_stable=int(np.sum(a!=b)),
                max_diff_vs_stable=float(error.max()),mean_diff_vs_stable=float(error.mean()),
                rmse_vs_stable=float(np.sqrt(np.mean(error**2))),
                max_multiplier_diff=float(np.max(abs(grad-g64))),
                absolute_correct=int(np.sum(c==pred)),absolute_changed=int(np.sum(c!=b)),
                absolute_erased=int(erased.sum()),
                centered_nonzero_slopes=int(nonzero.sum()),
                max_abs_slope_offset=float(peak.max()),
                max_centered_slope_diff=float(max_diff.max()),
                max_centered_multiplier_diff=float(np.max(abs(dg-(g64-1)))))

            records.append(record)
            print(record,flush=True)
    return records


def check_absolute_bound():
    # Real-arithmetic direct solution with rounding only at pulse registers.
    h=hadamard(N,dtype=np.int32)
    gram=(h[:,1:-1:2]*h[:,2::2]).cumsum(0)
    assert np.all(abs(gram)==((np.arange(N)+1)%2)[:,None])
    root=Q("0.03162277660168")
    assert N==1024 and 0<root**2<Q(str(LAMBDA))
    for d,limit in [(169,Q("3.150e-9")),(804,Q("1.489731e-8"))]:
        b=5*Q(str(ALPHA))*(d+d%2)/(2*N*root)
        peak=(1+Q(str(DELTA)))*((1+Q(1,2**24))*b+Q(1,2**150))
        assert peak<limit<Q(1,2**26)


def inspect(records):
    assert [r["task"] for r in records]==list(TASKS)
    with (ROOT/"stable.csv").open() as f:
        stable=list(csv.DictReader(f))
    assert sum(int(r["test"]) for r in records)==3847
    assert sum(int(r["scores"]) for r in records)==23442
    assert [int(r["absolute_changed"]) for r in records]==[388,2296,310]
    assert [int(r["absolute_correct"]) for r in records]==[148,629,48]
    for r,s in zip(records,stable,strict=True):
        for k in ("task","test","train","slots","weights","features","linear_correct"):
            assert str(r[k])==s[k]
        assert int(r["station_calls"])==int(r["scores"])*N
        assert int(r["stable_correct"])==int(s["physical_correct"])
        assert int(r["physical_correct"])==int(r["linear_correct"])==int(r["stable_correct"])
        assert int(r["changed_vs_stable"])==int(r["changed"])==int(r["outside_point_bound"])==0
        assert int(r["absolute_erased"])==int(r["station_calls"])//2
        assert int(r["absolute_correct"])<int(r["physical_correct"])
        assert 0<int(r["absolute_changed"])<=int(r["test"])
        assert int(r["extra_fp32_corrections"])==int(r["nonunit_rounded_slopes"])==0
        assert 0<float(r["max_radius"])<4.e-10
        assert float(r["max_local_slope_error"])==0
        assert float(r["min_first_weight_multiplier"])==float(r["max_first_weight_multiplier"])==1
        assert 0<float(r["max_multiplier_diff"])<4.e-7
        assert int(r["centered_nonzero_slopes"])==int(r["station_calls"])
        assert 0<float(r["max_abs_slope_offset"])<4.e-9
        assert 0<float(r["max_centered_slope_diff"])<1.e-13
        assert 0<float(r["max_centered_multiplier_diff"])<5.e-12
        assert 0<float(r["max_error"])<2.e-5
        assert 0<=float(r["mean_diff_vs_stable"])<=float(r["rmse_vs_stable"])<=float(r["max_diff_vs_stable"])
        assert float(r["max_diff_vs_stable"])<=float(r["max_error"])+float(s["max_error"])+1.e-12


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",nargs="?",help="HCSN10 data directory for full paired replay")
    parser.add_argument("--smoke",action="store_true",help="compile and check FP32 without HCSN10")
    parser.add_argument("--write",action="store_true",help="replace CSV after full replay")
    args=parser.parse_args()
    if args.write and args.data is None:
        parser.error("--write requires a data directory")
    check_absolute_bound()
    actual=run(args.data) if args.data is not None or args.smoke else None
    if actual is not None:
        inspect(actual)
        if args.write:
            with DEST.open("w") as f:
                w=csv.DictWriter(f,list(actual[0]),lineterminator="\n")
                w.writeheader()
                w.writerows(actual)
    with DEST.open() as f:
        saved=list(csv.DictReader(f))
    inspect(saved)
    if actual is not None:
        for expected,row in zip(saved,actual,strict=True):
            assert expected.keys()==row.keys()
            for key,val in row.items():
                if isinstance(val,float):
                    assert np.isclose(float(expected[key]),val,rtol=1.e-6,atol=1.e-15),(key,val)
                else:
                    assert expected[key]==str(val),(key,val)
    print("Checked",DEST)
