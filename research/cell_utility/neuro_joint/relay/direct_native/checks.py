"""Independent integer, interpreter, malformed-frame and fallback checks."""
from hashlib import sha256
from random import Random
from time import perf_counter_ns

import numpy as np

from prefix import root
from ..direct_shards.wire import N
from ..model import check
from .build import EXPORTS,assemble,compile_c,entry
from .operations import END,PAIR,LIMIT,Native,invoke,layout,unpack,vector


def good():
    yield [[],[],[]],[0]
    yield [[(0,-1)],[(1,1)],[(0,1),(1,-1)]],[2**124+1,-(2**124+3)]
    yield [[(0,-2**63)],[(0,2**63-1)]],[2**63-1]
    yield [[(0,2**62),(1,-2**62)],[(0,1),(1,-1)]],[2**62,2**62-1]
    rng = Random(834312)
    for i in range(32):
        n,k = rng.randrange(1,36),rng.randrange(1,32)
        bound = 1<<rng.randrange(10,63)
        size = (LIMIT-1)//(k*bound)
        rows = [[(j,rng.randint(-bound,bound)) for j in range(k) if rng.randrange(3)] for _ in range(n)]
        yield rows,[rng.randint(-size,size) for _ in range(k)]
    yield [[(j,-1 if j%2 else 1) for j in range(129)] for _ in range(512)],list(range(512))


def invalid():
    an = END.pack(1)
    x = PAIR.pack(0,-1)
    y = vector([1])
    for m,v,a,n in ((b"",x,y,0),(an[:-1],x,y,16),(an,x[:-1],y,16),(an,x,y[:-1],16),
                    (an,x,y,15),(an*513,x,y,16*513),(an,x,y*513,16),
                    (an,x*66049,y,16),(an,x,b"",16)):
        yield m,v,a,n,100
    for m in (END.pack(2),END.pack(0),an+END.pack(0)):
        yield m,x,y,4*len(m),101
    for j in (1,65535):
        yield an+END.pack(2),x+PAIR.pack(j,1),y,32,102


def core(program,case,output):
    from hepta.hia_agent_buffers import reference_observation
    v = dict(function="sparse",arguments=[dict(bytes_hex=data.hex()) for data in case])
    report = reference_observation(program,v,EXPORTS,steps=10000000,heap=16*1024*1024)
    expected = [sha256(b).hexdigest() for b in (*case[:-1],output[1])]
    check(report["status"]=="returned" and report["values"]==[output[0]] and
          [v["sha256"] for v in report["buffers"]]==expected,"Core")
    return report["ledger"]["steps"]


def test_calls(program,calls):
    start = perf_counter_ns()
    observed,small,invalid_count,valid = [],[],0,0
    for i,(rows,x) in enumerate(good()):
        ends,data,maximum = layout(rows)
        check(maximum*max(map(abs,x))<LIMIT,"admitted")
        case = (ends,data,vector(x),bytes([165])*(16*len(rows)))
        expected = vector([sum(x[j]*v for j,v in row) for row in rows])
        for f in calls.values():
            check(invoke(f,*case)==(0,expected),"product")
        if i<4:
            small.append((case,(0,expected)))
        observed.append([root(x),sha256(expected).hexdigest()])
        valid += 1
    for e,p,x,n,code in invalid():
        before = bytes([165])*n
        case = (e,p,x,before)
        for f in calls.values():
            check(invoke(f,*case)==(code,before),"no partial writes")
        if max(map(len,case))<=512:
            small.append((case,(code,before)))
        invalid_count += 1
    for fn in calls.values():
        fallback(fn)
    split = perf_counter_ns()
    interpreted = [core(program,args,expected) for args,expected in small]
    record = dict(valid=valid,rejected=invalid_count,interpreter=interpreted,
                  outputs=root(observed),fallback=True)
    return record,dict(synthetic=split-start,interpreter=perf_counter_ns()-split)


def fallback(call):
    a = np.zeros((2,N),"<f4")
    a[:,0] = 1.
    a[0,1] = np.nextafter(np.float32(0),np.float32(1))
    x = np.ones(N,"<f4")
    rows = Native(a,np.array([0.,1.]),call)
    r = rows.residual(x)
    check(rows.forward is None and rows.backward is None and r==rows.source.residual(x) and
          rows.gradient(r)==rows.source.gradient(r),"matrix fallback")
    a[0,1] = 1.
    x[0] = np.nextafter(np.float32(0),np.float32(1))
    rows = Native(a,np.zeros(2),call)
    r = rows.residual(x)
    check(rows.forward is not None and r==rows.source.residual(x) and
          rows.gradient(r)==rows.source.gradient(r) and rows.cost["forward_fallback"]==1 and
          rows.cost["backward_fallback"]==1,"vector fallback")
    check(rows.product(rows.forward,[LIMIT//2]*N,"boundary") is None,"strict bound")


def build(folder):
    identities,clocks = [],[]
    for i in range(2):
        h,c = (folder/f"{tag}_{i}.so" for tag in ("hia","c"))
        program,hinfo,elapsed = assemble(h)
        cinfo,elapsed["cc"] = compile_c(c)
        start = perf_counter_ns()
        calls = dict(hia=entry(h),c=entry(c))
        elapsed["load"] = perf_counter_ns()-start
        identities.append(dict(hia=hinfo,c=cinfo))
        clocks.append(elapsed)
    check(identities[0]==identities[1],"repeat builds")
    checks,clock = test_calls(program,calls)
    return calls,dict(images=identities[0],checks=checks),dict(builds=clocks,checks=clock)
