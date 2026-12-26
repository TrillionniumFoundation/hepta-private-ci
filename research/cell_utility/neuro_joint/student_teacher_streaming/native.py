"""Time all individual periods, with a local copy-on-request C++ callback."""
from contextlib import contextmanager
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from shutil import which
import subprocess
from statistics import median
import sys
from tempfile import TemporaryDirectory

from . import replay as r

HERE,t,check,np=r.HERE,r.t,r.check,r.np
FILES=("NATIVE.md","native.cc","native.py","test_native.py","replay.py","results.json",
       "bridge.py","stream.cc","../student_teacher_rollin/receiver.cc","../student_teacher_slope/device.cc")
MODES=("cold","reuse")
REPEATS=8
PASSES=9


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


@contextmanager
def compiled():
    cc=Path(which("g++"))
    opts=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"native.so"
        subprocess.run([cc,*opts,"native.cc","-o",target],cwd=HERE,check=True)
        dll=ct.CDLL(str(target))
        fn=dll.native_periods
        raw,num=ct.c_char_p,ct.c_int
        ptr=lambda dtype:np.ctypeslib.ndpointer(dtype,ndim=2,flags="C_CONTIGUOUS")
        fn.argtypes=[raw,num,raw,num,ptr(np.uint16),ptr(np.uint8),num,num,num,ptr(np.uint8),ptr(np.uint64)]
        fn.restype=num
        meta=t.metadata(target.read_bytes())
        meta.update(flags=opts,compiler=sha256(cc.read_bytes()).hexdigest(),
                    version=subprocess.check_output([cc,"-dumpfullversion"]).decode().strip())
        yield fn,meta


def execute(fn,packet,policy,ranks,own,width,mode):
    check(ranks.shape==own.shape and ranks.ndim==2 and ranks.shape[1]==48)
    n=len(own)//64
    check(0<n<=104 and n*64==len(own) and width in (1,n) and mode in MODES)
    output=np.empty((len(own),3),dtype=np.uint8)
    clock=np.empty((n//width,2),dtype=np.uint64)
    check(fn(packet,len(packet),policy,len(policy),ranks,own,n,width,int(mode=="reuse"),output,clock)==1)
    return output,clock


def describe(samples,width):
    data=sorted(int(x) for x in samples)
    scale=width*48
    def quantile(percent):
        return data[(len(data)*percent+99)//100-1]
    return dict(count=len(data),minimum=data[0],mean=sum(data)/len(data),median=median(data),
                p95=quantile(95),p99=quantile(99),maximum=data[-1],over=sum(x>64000*scale for x in data),
                median_ns_per_endpoint_period=median(data)/scale,p95_ns_per_endpoint_period=quantile(95)/scale)


def run(packet,raw):
    start=t.start()
    files=identity()
    reference=json.loads((HERE/"results.json").read_bytes())
    check(reference["files"]==r.identity())
    check(sha256(raw).hexdigest()==reference["archive"]==r.prev.old.ARCHIVE)
    ranks,own,generator=r.visible(raw)
    first=r.prev.reference.r.prior.archive.t.a.TRAIN
    ranks,own=ranks[first:].astype(np.uint16),own[first:].astype(np.uint8)
    count=len(own)//64
    check(count==104)
    with r.live.compiled() as (dll,_):
        model=r.live.old.install(dll,packet)
        target=r.prev.project(model,own)
        controls=model.controls
        expected={tag:np.column_stack((a,a>0,a==2)).astype(np.uint8) for tag,a in target.items()}
        for tag,x in target.items():
            check(sha256(x.tobytes()).hexdigest()==reference["policies"][str(tag)]["future"]["digest"])
    configs=[(width,mode,tag) for width in (1,count) for mode in MODES for tag in r.TAGS]
    clocks={key:[] for key in configs}
    with compiled() as (fn,meta):
        for width,mode,tag in configs:
            heads,_=execute(fn,packet,controls[tag],ranks,own,width,mode)
            check(np.array_equal(heads,expected[tag]))
        for rep in range(PASSES):
            for key in configs if rep%2==0 else configs[::-1]:
                width,mode,tag=key
                spans=[]
                for _ in range(REPEATS):
                    actions,times=execute(fn,packet,controls[tag],ranks,own,width,mode)
                    check(np.array_equal(actions,expected[tag]))
                    spans.append(times)
                clocks[key].append(np.vstack(spans))
    records=[]
    for (width,mode,tag),samples in clocks.items():
        merged=np.vstack(samples)
        check(merged.shape==(count*PASSES*REPEATS//width,2))
        groups={name:describe(merged[:,k],width) for k,name in enumerate(("cpu","wall"))}
        groups.update(width=width,mode=mode,tag=tag,
                      totals=[s.sum(axis=0).tolist() for s in samples],
                      clock_hash=sha256(merged.astype("<u8").tobytes()).hexdigest())
        records.append(groups)
    check(identity()==files)
    return dict(files=files,compiler=meta,generator=generator,archive=reference["archive"],
                policies=reference["policies"],repeats=REPEATS,passes=PASSES,measurements=records,
                verification_slots=48*len(own)*len(configs)*(1+REPEATS*PASSES),runtime=t.elapsed(start))


if __name__=="__main__":
    print(json.dumps(run(*(Path(z).read_bytes() for z in sys.argv[1:3])),indent=2,sort_keys=True))
