"""Fixed-shape joint switch receiver. Compare all first hits and final balances."""
from ctypes import CDLL,c_void_p,c_uint64,create_string_buffer
from hashlib import sha256
from pathlib import Path
import random
from statistics import median
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now

import json
from ..protocol import (OBS,HERE,tag,sign,GROUPS,M,B,PREFIX,WAIT,CUT,FULL_CUT,
                        FULL_START,START,check)
from ...trial.train import dump

LOC=Path(__file__).resolve().parent
OUTPUT=struct.Struct("<6Q")
HEADER=struct.Struct("<IBBH")
ABI=(c_void_p,c_uint64)*2
FLAGS=["-O3","-std=c11","-Wall","-Wextra","-Werror","-fPIC","-shared","-Wl,--build-id=none"]
EXPORT=(("gate",296),)


def digest(raw):
    return sha256(raw).hexdigest()


def build(folder):
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hia_online.rn64.ldl.check import EXPECTED
    check(sys.byteorder=="little" and installation_manifest()==EXPECTED)
    stats=dict(toolchain=EXPECTED,flags=FLAGS,
               cc=subprocess.check_output(["cc","--version"],text=True).splitlines()[0])
    t=now()
    subprocess.run(["cc",*FLAGS,"gate.c","-o",str(folder/"c.so")],check=True,cwd=LOC)
    times=dict(cc=now()-t)
    t=now()
    prog=assemble_program((LOC/"gate.hia").read_text())
    times["assemble"]=now()-t
    t=now()
    built=build_program_machine(prog,folder/"hia.so",linker="ld",foreign_buffer_exports=EXPORT)
    times["native"]=now()-t
    stats["core"]=prog.sha256
    calls={}
    for name in ("c","hia"):
        dest=folder/(name+".so")
        stats[name]=dict(digest=digest(dest.read_bytes()),size=dest.stat().st_size)
        t=now()
        lib=CDLL(str(dest))
        f=lib.gate
        f.argtypes,f.restype=ABI,c_uint64
        calls[name]=f
        if name=="c":
            driver=lib.series
            driver.argtypes=(c_void_p,c_void_p,c_uint64,c_void_p,c_uint64)
            driver.restype=c_uint64
        times["load_"+name]=now()-t
    check(built["artifact_sha256"]==stats["hia"]["digest"])
    return stats,times,calls,driver


def pack(group,frames,omit,phase):
    check(type(omit) is int and 0<=omit<=M and len(frames)==M)
    check(type(phase) is int and phase in (0,1))
    src=bytearray(248)
    HEADER.pack_into(src,0,tag(group),omit,phase,0)
    for j,v in enumerate(frames):
        if j==omit:
            continue
        for bank in range(1+phase):
            raw=bytes.fromhex(v[bank])
            check(len(raw)==8)
            pos=8+8*j+120*bank
            src[pos:pos+8]=raw
    return bytes(src)


def inputs(data):
    out=[]
    for group in GROUPS:
        x=data[group]
        for phase in range(1+int(x["advance"])):
            for omit in range(M+1):
                out.append(pack(group,x["frames"],omit,phase))
    return out


def reference(buf):
    check(len(buf)==248)
    key,drop,t,spare=HEADER.unpack_from(buf)
    check(spare==0 and key in (3400,3401,3402) and drop<=M and t in (0,1))
    a=b=0
    for j in range(M):
        anchor=8*(j+1)
        e=OBS.unpack_from(buf,anchor)
        r=OBS.unpack_from(buf,anchor+120)
        if j==drop:
            check(not any(e) and not any(r))
            continue
        check(e[:2]==(key,j) and e[2]<=PREFIX and e[3]==WAIT)
        if not t:
            check(not any(r))
        else:
            check(r[:3]==e[:3] and e[2]<=r[3]<=e[2]+B-PREFIX)
        a+=e[2]
        b+=r[3]
    size=M-(drop<M)
    lead=sign(PREFIX*size,a,FULL_START if size==M else START)
    end=sign(B*size,b,FULL_CUT if size==M else CUT) if t else 0
    command=lead if lead==end else 0
    n=size*B
    return OUTPUT.pack(int.from_bytes(buf[:8],"little"),a,b,lead%3,command%3,
                       ((b<<25)+n)//(2*n))


def example(early,final,missing=M,phase=1):
    n=M-(missing<M)
    check(0<=early<=n*PREFIX and early<=final<=n*(B-PREFIX)+early)
    restc=final-early
    records=[]
    for j in range(M):
        if j==missing:
            records.append([])
            continue
        p=min(early,PREFIX)
        q=min(restc,B-PREFIX)
        records.append([OBS.pack(3400,j,p,k).hex() for k in (WAIT,p+q)])
        early-=p
        restc-=q
    return pack("normal",records,missing,phase)


def cases():
    for drop in range(M+1):
        m=M-(drop<M)
        n=m*B
        d=FULL_CUT if drop==M else CUT
        for x in [6*m,2*m]:
            for z in (x-1,x,x+1):
                yield example(z,z,drop,0)
                for y in [d,n-d]:
                    for v in (y-1,y,y+1):
                        yield example(z,v,drop)
        yield example(0,0,drop)
        yield example(m*PREFIX,n,drop)
    rng=random.Random(3415)
    for _ in range(1024):
        omit=rng.randrange(16)
        rows=[]
        for j in range(M):
            a=rng.randrange(9)
            b=rng.randrange(4089)+a
            rows.append([OBS.pack(3400,j,a,k).hex() for k in (WAIT,b)])
        yield pack("normal",rows,omit,rng.randrange(2))


def replay(data,calls):
    good=bad=0
    template=b"z"*49
    def verify(p,nout=48):
        nonlocal good,bad
        code=0
        if len(p)!=248 or nout!=48:
            code=100
        else:
            try:
                answer=reference(p)
            except ValueError:
                code=101
        expected=template if code else answer+b"z"
        for who,fn in calls.items():
            result=create_string_buffer(template,len(template))
            rc=fn(p,len(p),result,nout)
            check(rc==code and result.raw==expected,"native disagreement "+who)
        if code:
            bad+=1
        else:
            good+=1
    items=inputs(data)
    for p in items:
        verify(p)
        key,j,phase,_=HEADER.unpack_from(p)
        action=OUTPUT.unpack(reference(p))[4]
        name="primary" if j==M else "without_"+str(j)
        check((0,4,-4)[action]==(data[GROUPS[key-3400]]["arms"][name] if phase else 0))
    samples=list(cases())
    for p in samples:
        before=good
        verify(p)
        check(before<good)
    check(bad==0)
    for pp in (items[0],items[15],items[16],items[31],items[47],items[-1]):
        for i in range(248*8):
            b=bytearray(pp)
            b[i//8]^=1<<(i%8)
            verify(bytes(b))
    for payload,length in [(b"",48),(pp[:-1],48),(pp+b".",48),(pp,47),(pp,49)]:
        verify(payload,length)
    return dict(accepted=good,rejected=bad,production=False,replayed=len(items),
                examples=len(samples),flips=248*8*6),items


def benchmark(data,items,calls,driver):
    raw=b"".join(items)
    expected=b"".join(reference(p) for p in items)
    out=create_string_buffer(len(expected))
    repeats=512
    times={k:[] for k in ["pack","python",*calls,"c_ffi","hia_ffi"]}
    for i in range(12):
        for name in (list(times) if i%2 else list(reversed(times))):
            t=now()
            if name=="pack":
                result=b"".join(inputs(data))
            elif name=="python":
                result=b"".join(reference(p) for p in items)
            elif name.endswith("_ffi"):
                f=calls[name[:-4]]
                z=create_string_buffer(48)
                parts=[]
                for p in items:
                    check(f(p,len(p),z,48)==0)
                    parts.append(z.raw)
                result=b"".join(parts)
            else:
                check(driver(calls[name],raw,len(items),out,repeats)==0)
                result=out.raw
            elapsed=now()-t
            check(result==(raw if name=="pack" else expected))
            if i>=2:
                times[name].append(elapsed/(len(items)*(repeats if name in calls else 1)))
    return dict(ns=times,medians={k:median(x) for k,x in times.items()},repeats=repeats)


def run(folder):
    src=(HERE/"history.json").read_bytes()
    check(digest(src)=="7b5935222bb7d1ba2c543b18004a7e24d5bafcf4e17f7112ee7b2ada1c391f66")
    data=json.loads(src)
    with TemporaryDirectory() as tmp:
        ids,cost,calls,driver=build(Path(tmp))
        report,items=replay(data,calls)
        report.update(build=ids,history=digest(src),packed=digest(b"".join(items)),
                      outputs=digest(b"".join(reference(p) for p in items)),
                      programs={f:digest((LOC/f).read_bytes()) for f in
                                ("gate.c","gate.hia","bench.py","../protocol.py")})
        times=benchmark(data,items,calls,driver)
        times.update(build_ns=cost)
        dump(folder/"parity.json",report)
        dump(folder/"times.json",times)
        print(report["accepted"],report["rejected"],times["medians"])


if __name__=="__main__":
    run(Path(sys.argv[1]))
