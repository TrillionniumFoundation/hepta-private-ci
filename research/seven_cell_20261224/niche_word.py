"""Lossless 384-byte count store with separate prediction and feedback calls."""
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
from struct import pack,pack_into,unpack_from
import subprocess
import sys
import tempfile

from room_data import check,digest,encode
from site_data import HERE,read,write
from bikes_native import pin
from niche_native import BAD,P,kt,parts
from site_native import keep


def reference(word,m):
    n,s=word&65535,word>>16
    if s>n or m>2 or (m!=0 and n==65535):
        return BAD
    return (kt(n+(s<<32))<<32)+word+int(m!=0)+int(m==2)*65536


def compress(words):
    check(len(words)==96 and all(0<=parts(w)[1]<=parts(w)[0]<=65535 for w in words),"counts")
    return b"".join(pack("<HH",*parts(w)) for w in words)


def expand(buf):
    check(len(buf)==384,"state length")
    return [n+(s<<32) for n,s in (unpack_from("<HH",buf,i) for i in range(0,384,4))]


class Packed:
    def __init__(self,folder,state):
        so=Path(folder).resolve()/"niche_word.so"
        check(digest(so.read_bytes())==read(HERE/"word_build.json")["modules"]["niche_word"]
              ["shared_sha256"],"binary")
        self.call=ct.CDLL(str(so)).niche_word
        self.call.argtypes=[ct.c_uint64]*2
        self.call.restype=ct.c_uint64
        check(compress(expand(state))==state,"canonical state")
        self.state=bytearray(state)
        self.trace=sha256()
        self.count=0

    def step(self,key,m):
        check(type(key)==int and 0<=key<96 and m in (0,1,2),"domain")
        (old,)=unpack_from("<I",self.state,4*key)
        value=self.call(old,m)
        check(value==reference(old,m),"word parity")
        self.count+=1
        self.trace.update(pack("<BIbQ",key,old,m,value))
        if value==BAD:
            return None
        if m:
            pack_into("<I",self.state,4*key,value&0xffffffff)
        return value>>32

    def run(self,keys,y):
        ans=[]
        check(y is None or len(keys)==len(y),"label coverage")
        for j,k in enumerate(keys):
            p=self.step(k,0)
            check(p is not None,"prediction")
            ans.append(p)
            if y is not None:
                check(y[j] in (0,1) and self.step(k,1+y[j])==p,"update")
        return dict(scores=ans,calls=self.count,trace=self.trace.hexdigest(),state=digest(self.state))


def child(lib,source,events,target,receipt):
    task=read(events)
    buf=Path(source).read_bytes()
    check(task["state"]==digest(buf),"checkpoint identity")
    core=Packed(lib,buf)
    report=core.run(task["keys"],task["y"])
    keep(Path(target),bytes(core.state))
    write(Path(receipt),report)


def replay(lib):
    inputs=read(HERE/"seoul_inputs.json")
    freeze=read(HERE/"seoul_freeze.json")
    results=read(HERE/"seoul_results.json")
    check(results["freeze"]==pin(freeze) and pin(inputs)==freeze["inputs"],"study")
    labels=read(HERE/"seoul_outcomes.json")["y"]
    check(pin(labels)==results["labels"],"outcomes")
    keys=inputs["keys"]
    warm=Packed(lib,bytes(384))
    train=warm.run(keys[:4320],inputs["train"])
    checkpoint=bytes(warm.state)
    check(expand(checkpoint)==freeze["training"]["words"][72:],"warm count parity")
    fixed=Packed(lib,checkpoint)
    static=fixed.run(keys[4320:],None)
    check(fixed.state==checkpoint and pin(static["scores"])==results["fixed"]["full"]["stream"],
          "static parity")
    sequential=Packed(lib,checkpoint)
    online=sequential.run(keys[4320:],labels)
    check(pin(online["scores"])==results["online"]["full"]["stream"] and
          pin(dict(plan=[4]*24,words=expand(sequential.state)))==results["finished"]["full"],
          "online parity")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        path=root/"0.bin"
        keep(path,checkpoint)
        got=[]
        reports=[]
        for i,(a,b) in enumerate(((0,2219),(2219,4439)),1):
            out,src,rec=root/f"{i}.bin",root/f"{i}.json",root/f"result{i}.json"
            task=dict(state=digest(path.read_bytes()),keys=keys[4320+a:4320+b],y=labels[a:b])
            write(src,task)
            subprocess.run([sys.executable,"-B",HERE/"niche_word.py",lib,path,src,out,rec],
                           check=True,timeout=60)
            report=read(rec)
            check(report["state"]==digest(out.read_bytes()) and len(out.read_bytes())==384,
                  "saved state")
            reports.append(pin(report))
            got+=report["scores"]
            path=out
        check(path.read_bytes()==sequential.state and got==online["scores"],"two fresh processes")
    tests=Packed(lib,bytes(384))
    samples=rejects=0
    for n,s,m in product([0,1,32768,65534,65535],[0,1,32768,65534,65535,65536,2**48-1],[0,1,2,3,BAD]):
        w=(s<<16)+n
        z=tests.call(w,m)
        check(reference(w,m)==z,"edge")
        samples+=1
        rejects+=int(z==BAD)
    rng=random.Random(560)
    for i in range(8192):
        n=rng.randrange(65536)
        w=n+(rng.randrange(n+1)<<16)
        m=rng.randrange(3)
        check(tests.call(w,m)==reference(w,m),"random")
    cap=Packed(lib,b"\xff"*384)
    old=bytes(cap.state)
    check(cap.step(0,0) is not None and cap.step(0,1) is None and cap.step(95,2) is None and
          old==cap.state,"capacity refusal")
    def compact(r):
        return {**r,"scores":pin(r["scores"])}
    return dict(freeze=pin(freeze),bytes=len(checkpoint),training=compact(train),static=compact(static),
                sequential=compact(online),restart=reports,edges=samples,refused=rejects,random=8192)


if __name__=="__main__":
    if len(sys.argv)==2:
        sys.stdout.buffer.write(encode(replay(sys.argv[1])))
    else:
        child(*sys.argv[1:])
