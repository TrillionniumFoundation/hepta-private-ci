"""Compile the integer decision procedure and check ties and masks against original utilities."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import median
from struct import Struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from count_gate import arguments,kernel
from native_residual import PINS
from prefix import HERE,require
from terminal_box import SCALE as S,decision,enumerate_boxes

ROW = Struct("<HHHHB")
HEAD = Struct("<H")


def utilities(x):
    return S-5*max(0,x-S),-5*max(0,x),-S-5*max(0,x+S)


def point(p,x,mask):
    up,base,down = utilities(x)
    left = (S-p)*up+p*down
    right = p*up+(S-p)*down
    if mask&1 and left>S*base:
        return 4
    if mask&2 and right>S*base:
        return 5
    return 0


def coarse():
    for a,b,l,h,mask,winner in enumerate_boxes():
        yield a*1024,b*1024,l*1024,h*1024,mask,winner


def threshold():
    for x in range(-3*S,3*S+1):
        up,z,down = utilities(x)
        k = S*(z-down)//(up-down)
        for p in (k,k+1,S-k,S-k-1):
            yield p,p,x,x,3,point(p,x,3)


def random_boxes():
    rng = Random(84012)
    for _ in range(65535):
        a,b = sorted((rng.randrange(S+1),rng.randrange(S+1)))
        l,h = sorted((rng.randint(-3*S,3*S),rng.randint(-3*S,3*S)))
        mask = rng.randrange(4)
        offsets = {l,h}|{x for x in (-S,0,S) if l<=x<=h}
        available = {point(p,x,mask) for p in (a,b) for x in offsets}
        yield a,b,l,h,mask,next(iter(available)) if len(available)==1 else 6


def cases(rows):
    raw,output = bytearray(),bytearray()
    for a,b,l,h,mask,y in rows:
        require(decision(a,b,l,h,mask)==y,"Python disagreement")
        raw.extend(ROW.pack(a,b,l+3*S,h+3*S,mask))
        output.append(y)
        if len(output)==65535:
            yield HEAD.pack(len(output))+raw,bytes(output)
            raw.clear()
            output.clear()
    if output:
        yield HEAD.pack(len(output))+raw,bytes(output)


def invalid():
    ok = ROW.pack(1,S,3,6*S,3)
    good = HEAD.pack(2)+ok*2
    yield from ((good[:k],4) for k in range(len(good)))
    yield good,1
    yield good+b"\0",3
    for args in [(2,1,0,0,0),(0,S+1,0,0,1),(1,S,1,0,2),(1,2,1,6*S+1,3)]:
        yield HEAD.pack(2)+ok+ROW.pack(*args),4
    for mask in range(4,256):
        yield HEAD.pack(2)+ok+ok[:-1]+bytes([mask]),4
    yield HEAD.pack(0),4


@contextmanager
def native(chain,upstream,boot,checkout,record):
    helper = checkout/"hia_residual_probe.py"
    require(sha256(helper.read_bytes()).hexdigest()==PINS[helper.name],"helper")
    sys.path.insert(0,str(checkout))
    import hia_residual_probe as compiler
    _,exe,_ = compiler.pinned_source(chain,upstream,boot/"native-compiler")
    with TemporaryDirectory() as t:
        root = Path(t)
        library,info = compiler.build_kernel((HERE/"terminal.hepta").read_bytes(),exe,root)
        require(not info["fallback_used"] and not info["python_emitter_used"],"native HIA")
        so = root/"ref.so"
        subprocess.run(["g++","-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror",
                        str(HERE/"terminal_ref.cc"),"-o",str(so)],check=True)
        record.update(hia=info,cpp=sha256(so.read_bytes()).hexdigest())
        yield [kernel(library,"f0"),kernel(so,"terminal")]


def compare(native,rows):
    counts = Counter()
    sh = sha256()
    calls = []
    for data,out in cases(rows):
        counts.update(out)
        sh.update(out)
        for fn in native:
            fresh,check = arguments(data,len(out)+7)
            require(fn(*fresh)==0,"fresh buffer rejected")
            check(out)
        args,verify = arguments(data,len(out)+7)
        calls.append((args,verify,out))
    timings = {"hia":[],"cpp":[]}
    for i in range(-1,10):
        for j in (i%2,(i+1)%2):
            start = clock()
            for args,_,_ in calls:
                require(native[j](*args)==0,"unexpected rejection")
            elapsed = clock()-start
            for _,verify,out in calls:
                verify(out)
            if i>=0:
                timings[("hia","cpp")[j]].append(elapsed)
    return (dict(batches=len(calls),records=sum(counts.values()),actions=dict(counts),
                 predictions=sh.hexdigest()),{k:dict(samples=v,median=median(v)) for k,v in timings.items()})


def main(*paths):
    files = ("terminal.hepta","terminal_box.py","terminal_ref.cc","terminal_gate.py",
             "count_gate.py","native_residual.py","prefix.py")
    times = {}
    report = dict(ns=times,code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in files})
    with native(*paths,report) as both:
        count = 0
        for data,cap in invalid():
            for fn in both:
                args,verify = arguments(data,cap)
                require(fn(*args)==1,"invalid input")
                verify(b"")
            count += 1
        report["invalid_per_backend"] = count
        for name,rows in (("coarse",coarse()),("threshold",threshold()),("varied",random_boxes())):
            report[name],times[name] = compare(both,rows)
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
