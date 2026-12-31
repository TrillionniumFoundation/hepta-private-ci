"""Exhaustive ternary quantization audit through a proved sparse boundary check."""
from fractions import Fraction as F
from pathlib import Path
import hashlib, json, math, os, runpy, subprocess, sys, tempfile, time
HERE=Path(__file__).resolve().parent

def load(name,digest):
    q=HERE/name
    if hashlib.sha256(q.read_bytes()).hexdigest()!=digest:raise ValueError(name)
    return runpy.run_path(str(q))

ref=load("history_av_clock_poly.py","b893c8990b9171b54c198e4c79fe8b6f6f5594e1b7d305acd404e30c495010bc")
ev=load("history_av_clock_event.py","5f6855c922bc5b4c824c66e9c4f36bb360231a28fbf6f24c0da8822d66fb815f")
clock=ref["clock"]
need=ref["need"]
np=ref["np"]
sha=ref["sha"]
DEGREES=(7,9,11,13,15,17,19,21)
OPTS=("-std=c++17","-O3","-fno-fast-math","-ffp-contract=off","-msse4.1")

def literals(x):
    if isinstance(x,list):return "{"+",".join(literals(v) for v in x)+"}"
    return float(x).hex()

def header(limits):
    edges=[.5]
    for z,err in zip(ref["tails"](limits,7),[r[1] for r in limits]):
        radius=4096*(z+err)
        cut=.5-((math.floor(radius*2**44)+1)/2**44)
        need(F(.5)-F(cut)>radius and cut>0.)
        edges.append(cut)
    src="constexpr double bank[3][2][5][2]="+literals(clock.TABLE.tolist())+";\n"
    src+="constexpr double edge[22]="+literals(edges)+";\n"
    return src,edges

def sweep(tmp,depth):
    cpp=HERE/"history_av_clock_domain.cpp"
    src,edges=header(ref["certificate"]())
    (tmp/"clock_coeffs.hpp").open("xb").write(src.encode())
    (tmp/cpp.name).open("xb").write(cpp.read_bytes())
    cxx="/usr/bin/g++"
    version=subprocess.check_output([cxx,"--version"]).splitlines()[0].decode()
    subprocess.run([cxx,*OPTS,cpp.name,"-o","checker"],check=True,cwd=tmp)
    command=["./checker",str(depth),"fringe.u64"]
    out=subprocess.check_output(command,cwd=tmp)
    records=[]
    for t,row in enumerate(out.decode().splitlines(),1):
        i,n,near,high,zero=map(int,row.split())
        need(i==t and n==(3**t-1)//2)
        records.append(dict(t=i,canonical=n,near=near,positive=high,ties=zero,edge=edges[t]))
    need(len(records)==depth)
    raw=(tmp/"fringe.u64").read_bytes()
    need(len(raw)==8*sum(z["near"] for z in records))
    return dict(compiler=version,options=OPTS,source=sha(cpp.read_bytes()),
                header=sha(src.encode()),fringe=sha(raw),layers=records)
