"""Hold the data and compiler fixed, alternate the call order across four executables."""
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock

from count_gate import arguments,kernel
from prefix import HERE,require
from terminal_gate import native,invalid,cases,coarse,threshold,random_boxes
from terminal_specialize import variants

LOCK = "2b3ca84e33327274ef606f10812b242400d0da4d5ef203a6453f00c9b3da5c8c"


@contextmanager
def all_kernels(paths,result):
    v = variants()
    require(v["threshold"]==(HERE/"terminal_fast.hepta").read_bytes(),"optimized source")
    with native(*paths,result) as (original,cpp), TemporaryDirectory() as tmp:
        import hia_residual_probe as h
        _,exe,_ = h.pinned_source(paths[0],paths[1],paths[2]/"native-compiler")
        fns = dict(original=original,cpp=cpp)
        for name in ("loads","threshold"):
            folder = Path(tmp)/name
            folder.mkdir()
            lib,rec = h.build_kernel(v[name],exe,folder)
            require(not rec["fallback_used"] and not rec["python_emitter_used"],"native")
            result[name] = dict(rec,source=sha256(v[name]).hexdigest())
            fns[name] = kernel(lib,"f0")
        yield fns


def measure(fns,batches,expected):
    value = sha256()
    for data,out in batches:
        value.update(out)
        for fn in fns.values():
            params,verify = arguments(data,len(out)+7)
            require(fn(*params)==0,"unexpected failure")
            verify(out)
    require(value.hexdigest()==expected["predictions"],"reference changed")
    calls = [(arguments(d,len(y)+7),y) for d,y in batches]
    result = {k:[] for k in fns}
    order = list(fns)
    for i in range(-1,16):
        for j in range(4):
            key = order[(i+j)%4]
            fn = fns[key]
            start = clock()
            for (args,_),_y in calls:
                require(fn(*args)==0,"status")
            elapsed = clock()-start
            for (_,verify),out in calls:
                verify(out)
            if i>=0:
                result[key].append(elapsed)
    return {k:dict(median=median(v),samples=v) for k,v in result.items()}


def main(*paths):
    src = (HERE/"terminal1.json").read_bytes()
    require(sha256(src).hexdigest()==LOCK,"comparison")
    prior = json.loads(src)
    names = ("terminal_specialize.py","terminal_profile.py","terminal_fast.hepta")
    for k,v in prior["code"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==v,"original changed")
    result = dict(compiler={},ns={},control=LOCK,code={k:sha256((HERE/k).read_bytes()).hexdigest()
                                                       for k in names})
    with all_kernels(paths,result["compiler"]) as fns:
        require(result["compiler"]["hia"]==prior["hia"] and result["compiler"]["cpp"]==prior["cpp"],
                "baseline binary")
        count = 0
        for raw,cap in invalid():
            for fn in fns.values():
                args,verify = arguments(raw,cap)
                require(fn(*args)==1,"invalid accepted")
                verify(b"")
            count += 1
        result["rejects"] = count
        for name,gen in [("coarse",coarse),("threshold",threshold),("varied",random_boxes)]:
            result["ns"][name] = measure(fns,list(cases(gen())),prior[name])
            result[name] = prior[name]
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
