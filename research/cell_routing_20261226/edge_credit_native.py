"""Compile the HIA state machine and compare full, chunked and reset executions."""
from contextlib import contextmanager
from ctypes import string_at
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from count_gate import arguments,kernel
from edge_credit import permit
from edge_credit_eval import settings
from native_residual import PINS
from prefix import HERE,require


@contextmanager
def native(chain,compiler,boot,probe,info):
    source = probe/"hia_residual_probe.py"
    require(sha256(source.read_bytes()).hexdigest()==PINS[source.name],"toolchain")
    sys.path.insert(0,str(probe))
    import hia_residual_probe as loader
    _,exe,_ = loader.pinned_source(chain,compiler,boot/"native-compiler")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        lib,report = loader.build_kernel((HERE/"edge_limit.hepta").read_bytes(),exe,folder)
        require(not report["fallback_used"] and not report["python_emitter_used"],"native build")
        cpp = folder/"ref.so"
        subprocess.run(["g++","-O3","-std=c++17","-shared","-fPIC","-Wall","-Wextra","-Werror",
                        str(HERE/"edge_limit.cc"),"-o",str(cpp)],check=True)
        info.update(hia=report,cpp=sha256(cpp.read_bytes()).hexdigest())
        yield [kernel(lib,"f0"),kernel(cpp,"allow")]


def frame(keys,mask,start):
    return bytes([start]+[(mask>>j)&1 for j in range(16)])+bytes(keys)


def execute(fn,keys,mask,start=0):
    ref = permit(keys,mask,start)
    args,verify = arguments(frame(keys,mask,start),len(ref)+5)
    require(fn(*args)==0,"status")
    verify(ref)
    return string_at(args[2],len(ref))


def invalids():
    raw = frame([15,0,14],0b101,2)
    for n in range(18):
        yield raw[:n],8
    for n in range(4):
        yield raw,n
    for bad in range(7,256):
        yield bytes([bad])+raw[1:],4
    for j in range(1,17):
        for bad in range(2,256):
            yield raw[:j]+bytes([bad])+raw[j+1:],4
    for bad in range(16,256):
        yield raw[:-1]+bytes([bad]),4
    yield frame([0]*65536,0,0),65537


def controls(backends):
    n = 0
    for start in range(7):
        for size in range(1,11):
            for signals in product((0,1),repeat=size):
                for fn in backends:
                    execute(fn,signals,2,start)
                n += 1
    for fn in backends:
        execute(fn,bytes(i%16 for i in range(65535)),0x7555,6)
    invalid = 0
    for raw,out in invalids():
        for fn in backends:
            args,verify = arguments(raw,out)
            require(fn(*args)==1,"expected refusal")
            verify(b"")
        invalid += 1
    return dict(binary=n,limit=1,invalid=invalid)


def check_stream(fn,keys,mask):
    full = execute(fn,keys,mask)
    state = 0
    continued,zero = bytearray(),bytearray()
    for start in range(0,len(keys),113):
        part = keys[start:start+113]
        chunk = execute(fn,part,mask,state)
        continued.extend(chunk[1:])
        state = chunk[0]
        zero.extend(execute(fn,part,mask)[1:])
    require(continued==full[1:] and state==full[0],"continuation")
    for data in (continued,zero):
        r = 0
        for i,v in enumerate(data,1):
            r += v
            require(r*3<=i,"prefix")
    return sum(continued),sum(zero),bytes(continued),bytes(zero)


def run(chain,compiler,boot,probe,folder):
    fit = settings()
    result = json.loads((HERE/"edge_credit_eval.json").read_text())
    config = sorted(set(v for doc in result["masks"].values() for v in doc.values()))
    info = {}
    with native(chain,compiler,boot,probe,info) as backends:
        info["cases"] = controls(backends)
        h = sha256()
        aggregate = {}
        calls = []
        for name,spec in sorted({**fit["streams"],**result["streams"]}.items()):
            keys = (folder/name).read_bytes()
            require(len(keys)==spec["n"] and sha256(keys).hexdigest()==spec["digest"],"stream")
            split = name.split("_")[0]
            for mask in config:
                a,b = [check_stream(fn,keys,mask) for fn in backends]
                require(a==b,"native agreement")
                h.update(a[2]+a[3])
                counts = aggregate.setdefault(split,{}).setdefault(mask,[0,0])
                counts[0] += a[0]
                counts[1] += a[1]
                raw = frame(keys,mask,0)
                calls.append([(*arguments(raw,len(keys)+1),bytes([permit(keys,mask)[0]])+a[2])
                              for _ in backends])
        for name,policies in result["masks"].items():
            for label,mask in policies.items():
                expected = result["arms"][name]["policies"][label]["requests"]
                require(aggregate["test"][mask][0]==expected,"policy counts")
            require(fit["results"][name]["reads"]==aggregate["dev"][policies["selected"]][0],"dev policy")
        timings = {"hia":[],"cpp":[]}
        for repeat in range(-2,16):
            for j in (repeat%2,1-repeat%2):
                f = backends[j]
                args = [a[j][0] for a in calls]
                before = clock()
                status = [f(*x) for x in args]
                elapsed = clock()-before
                require(not any(status),"timing")
                for rec in calls:
                    _,check,expected = rec[j]
                    check(expected)
                if repeat>=0:
                    timings[("hia","cpp")[j]].append(elapsed)
        info.update(requests=aggregate,output= h.hexdigest(),frames=len(calls),
                    events=sum(row[0][0][1]-17 for row in calls),
                    ns={key:dict(median=median(v),samples=v) for key,v in timings.items()})
    return info


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).resolve() for v in sys.argv[1:])),indent=2,sort_keys=True))
