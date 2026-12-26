"""Kernel equivalence across words, odd byte tails, zero records and malformed buffers."""
from hashlib import sha256
from time import perf_counter_ns

from ..direct_native.checks import core,test_calls
from ..direct_native.operations import END,PAIR,invoke,vector
from ..direct_packed.checks import validate
from ..model import check
from .word import assemble


def cases():
    x = [2**62-1,-2**62,0,1,-1]
    vec = vector(x)
    records = [(4,-2**63),(0,2**61),(2,-1),(1,2**62),(3,-7)]
    pairs = b"".join(PAIR.pack(*pair) for pair in records)
    initial = bytes([165])*48
    for n in range(6):
        ends = END.pack(0)+END.pack(n)+END.pack(n)
        result = vector([0,sum(x[j]*v for j,v in records[:n]),0])
        yield f"records_{n}",(ends,pairs[:10*n],vec,initial),(0,result)
    one = END.pack(1)
    first = pairs[:10]
    for k,buffers in (("ends",(b"",first,vec,b"")),("vector",(one,first,b"",initial[:16])),
                      ("output",(one,first,vec,b"")),("all",(b"",b"",b"",b""))):
        yield "empty_"+k,buffers,(100,buffers[-1])
    for n in range(1,10):
        yield f"tail_{n}",(END.pack(5),pairs[:40+n],vec,initial[:16]),(100,initial[:16])
    for j in (5,65535):
        bad = pairs[:40]+PAIR.pack(j,-7)
        ends = END.pack(1)+END.pack(4)+END.pack(5)
        yield f"bad_last_{j}",(ends,bad,vec,initial),(102,initial)


def check_edges(program,fn,c):
    reports = {}
    for name,buffers,output in cases():
        check(invoke(fn,*buffers)==output and invoke(c,*buffers)==output,"edge")
        reports[name] = dict(status=output[0],steps=core(program,buffers,output),
                             result=sha256(output[1]).hexdigest(),lengths=list(map(len,buffers)))
    return reports


def build(folder,c,source):
    built,times,calls = {},{},{}
    for name in ("word","inline"):
        images,clocks = [],[]
        for attempt in range(2):
            fn,program,info,time = assemble(folder/f"{name}_{attempt}.so",name=="inline")
            images.append(info)
            clocks.append(time)
        check(images[0]==images[1],"image identity")
        tests,measured = test_calls(program,{name:fn})
        check(tests["outputs"]==source["outputs"],"same products")
        start = perf_counter_ns()
        extra = check_edges(program,fn,c)
        probes = validate(fn)
        measured["extra"] = perf_counter_ns()-start
        calls[name] = fn
        built[name] = dict(image=images[0],checks=tests,edges=extra,adapter=probes)
        times[name] = dict(builds=clocks,checks=measured)
    return calls,built,times
