"""Reuse two native slots for every solved task channel without directly resetting state."""
from pathlib import Path
import json
import subprocess
import tempfile
import sys

import numpy as np

from implicit.cell import TABLE
from implicit.finite import SOURCE
from implicit.link import transfer
from solve.openloop import sequences
from solve.quant import Q, decode
from write.cascade import control
from write.lift import initialize

HERE=Path(__file__).resolve().parent
ROW=np.dtype([("u","<f8"), ("lag","u1")])


def reference(folder,fast,planned=False):
    # Same evaluation helpers as the training source, compiled separately from Rust.
    src=SOURCE.read_text()
    body=src[:src.index("template<bool REV>")]
    code=r"""
#include <algorithm>
#include <cmath>
#include <cstdio>
#define __device__
using std::min;
using std::fabs;
""" + body + r"""
int main(int argc, char **){
    double tab[4096*8],drive;
    unsigned char lag;
    if(fread(tab,8,4096*8,stdin)!=4096*8)return 1;
    double s=0,h=model(0,tab).r;
    auto step=[&](double u){
        auto m=root(s,h,.45,.0135,1.,u,tab);
        s=2*m.s-s;
        h=2*m.h-h;
    };
    while(fread(&drive,8,1,stdin)==1){
        if(fread(&lag,1,1,stdin)!=1)return 2;
        if(argc==1){
            for(int i=0;i<700;i++)step(-.94*s);
        }else if(argc==3){
            // Oracle for the 67-step mode: direct sensing, full implicit shots.
            // No endpoint interpolation, tail shortcut, or observer.
            step(0.);
            const double prior_s=s,prior_h=h;
            auto shoot=[&](double x){
                s=prior_s; h=prior_h;
                for(int j=0;j<67;j++){
                    double target=j<65?x:(j==65?.4*s:0.);
                    auto f=model((s+target)/2,tab);
                    double v=(target-s)/.45+f.c+(f.r-h)/(1+.00675);
                    step(j<65?std::clamp(v,-.528,.528):v);
                }
                return h-model(0,tab).r;
            };
            double a=-.04,b=.50;
            if(!(shoot(a)>0. && shoot(b)<0.))return 4;
            for(int j=0;j<27;j++){
                double m=.5*(a+b);
                if(shoot(m)>0)a=m;else b=m;
            }
            if(!(std::abs(shoot(.5*(a+b)))<1.e-8 && std::abs(s)<1.e-11))return 5;
        }else{
            const double h0=model(0,tab).r;
            auto cap=[](double x,double bound,double shoulder){
                if(std::abs(x)<=bound-shoulder)return x;
                const double over=std::max(0.,bound+shoulder-std::abs(x));
                return std::copysign(bound-over*over/(4*shoulder),x);
            };
            // Independent control using direct slow sensing instead of reconstruction.
            step(0.);
            for(int i=0;i<120;i++){
                double target=i<6?(1-1./(6-i))*s:
                              i==119?0.:cap(20*(h-h0-.01*s),.2,.02);
                auto z=model((s+target)/2,tab);
                step(cap((target-s)/.45+z.c+(z.r-h)/(1+.0135/2),.528,.008));
            }
        }
        step(drive);
        for(int i=1;i<103;i++)step(0.);
        double first=std::expm1(s);
        for(int i=0;i<lag;i++)step(0.);
        double q[]={first,std::expm1(s)};
        if(fwrite(q,8,2,stdout)!=2)return 3;
    }
}
"""
    exe=folder/"check"
    subprocess.run(["g++","-x","c++","-std=c++17","-O3","-ffp-contract=off",
                    "-fno-fast-math","-o",str(exe),"-"],input=code.encode(),check=True)
    return [str(exe)]+(["full","shot"] if planned else ["fast"] if fast else [])


def result(args,data,n):
    z=subprocess.run(args,input=data,check=True,stdout=subprocess.PIPE)
    a=np.frombuffer(z.stdout,"<f8").reshape(-1,n)
    assert np.isfinite(a).all()
    return a


def exercise(root,exe,work,fast,planned=False):
    buf=TABLE.astype("<f8").tobytes()
    path=work/"table"
    args=[exe,"--planned-memory" if planned else "--fast-memory" if fast else "--memory",str(path)]
    ref=reference(work,fast,planned)
    # Invalid calibration, malformed rows, bad writes and unsupported timing.
    valid=np.array([(0.,34)],dtype=ROW).tobytes()
    def reject(data):
        r=subprocess.run(args,input=data,capture_output=True)
        assert r.returncode!=0 and not r.stdout
    path.write_bytes(buf[:-1]+bytes([buf[-1]^1]))
    reject(valid)
    path.write_bytes(buf)
    for bad in (b"", valid[:-1], valid+b"x"):
        reject(bad)
    for pulse,lag in ((.01,34),(-.3,35),(float("nan"),37),(-.5,33),(0.,39)):
        reject(valid+np.array([(pulse,lag)],dtype=ROW).tobytes())

    tasks=[]
    commands=[]
    for task in ("av","har","digits"):
        _,y,p,b,h,ratio,sigma,v,_,_=sequences(root,task,HERE.parent/"solve")
        scores,_=decode(h,65536,ratio,v,sigma,b,'q24')
        u=control(initialize(np.rint(scores/sigma*Q)/Q))
        np.testing.assert_array_equal(u.argmin(1),p.argmax(1))
        commands.append(u.ravel())
        tasks.append((task,p.argmax(1),y.argmax(1),p.shape))
    u=np.concatenate(commands)
    rows=np.empty(len(u),dtype=ROW)
    data={"writes_per_slot":len(u),"rejected_inputs":9,"stages":[]}
    for stage in range(2):
        rows["u"]=u
        rows["lag"]=34+(np.arange(len(u))+2*stage)%5
        stream=rows.tobytes()
        out=result(args,stream,5)
        cpp=result(ref,buf+stream,2)
        assert out.shape==(len(u),5) and cpp.shape==(len(u),2)
        err=float(abs(cpp-out[:,:2]).max())
        assert err<(1e-8 if fast or planned else 2e-11)
        p,(dy,dz)=transfer(*out[:,:2].T,1.)
        np.testing.assert_allclose(out[:,2:],np.column_stack((p,dy,dz)),rtol=2e-12,atol=1e-25)
        old=u<-.48
        u=out[:,2].copy()
        assert (abs(u[~old])<5e-7).all() and (abs(u[old]+.5)<.02).all()
        changes=np.bincount(2*old[:-1].astype(int)+old[1:],minlength=4)
        report={"transitions_00_01_10_11":changes.tolist(),"max_quote_difference":err,
                "steps":int(len(u)*(171 if planned else 224 if fast else 803)+rows["lag"].sum()),"tasks":{}}
        offset=0
        for name,target,label,(n,d) in tasks:
            seen=u[offset:offset+n*d].reshape(n,d).argmin(1)
            np.testing.assert_array_equal(seen,target)
            report["tasks"][name]={"rows":n,"classes":d,"changed":0,"correct":int((seen==label).sum())}
            offset+=n*d
        assert offset==len(u)
        data["stages"].append(report)
    assert len(u)==23442
    return data


if __name__=="__main__":
    fast="--fast" in sys.argv
    planned="--planned" in sys.argv
    assert not (planned and fast)
    with tempfile.TemporaryDirectory() as temp:
        data=exercise(Path(sys.argv[1]),str(Path(sys.argv[2]).resolve()),Path(temp),fast,planned)
    report=HERE/("planned.json" if planned else "fast.json" if fast else "memory.json")
    tol=1e-8 if fast or planned else 2e-11
    if "--write" in sys.argv:
        report.write_text(json.dumps(data,indent=2)+"\n")
    expected=json.loads(report.read_text())
    for item,record in zip(data["stages"],expected["stages"],strict=True):
        assert item.pop("max_quote_difference")<tol
        assert record.pop("max_quote_difference")<tol
    assert data==expected
    print("Verified two reusable native slots.",data)
