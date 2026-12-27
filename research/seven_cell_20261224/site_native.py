"""Bounded interface to the original A1 HIA images and the current Rust Stem."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from room_data import check,digest,encode
from site_data import HERE, read

Q = 1<<24
QUERY = [Q//2,-Q//2]*6
KEY = [-Q//4,Q//4,Q//4]*4
BASE = [0]*24+[Q//2]
PINS = {
    "eligibility.so":"be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8",
    "update.so":"c6c4ed10821f92f5ded74ae07bc4d6840a66457d26c314b004dd51f8c7448300",
    "fraction_oracle.py":"95127f9e0b6b2e1bf7d4235bc30c8dbb3ecedfdd09897d921447566840d924ab",
    "signed_oracle.py":"fe5961985bfc42f252af13562ce6f0f9fe0b2ec0b37cd281dbdf200c0ceb222b",
    "wire.py":"379f97ae0756a80f2addc1e6144e332e0466b06089826e272c8321e9389b6ebd",
}
SIZES = {"eligibility":(2120,1736),"update":(5584,592)}


def keep(path,raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def bound(root,name):
    p = root/name
    check(digest(p.read_bytes())==read(HERE/"site_views.json")["pins"][root.name+"/"+name],
          "view identity")
    return read(p)


def case(sample,model):
    x = []
    for r in sample["values"]:
        check(all(y%2==0 and abs(y)<=349524 for y in r),"grid")
        x.append(r+[(r[i]-r[(i+1)%6])//2 for i in range(6)])
    return dict(x=x,theta=model["theta"],query=QUERY,key=KEY)


def snapped(raw):
    return ct.create_string_buffer(b"\xd3"*32+raw+b"\x6b"*32,len(raw)+64)


class Native:
    def __init__(self,directory,exe,abi,expected):
        self.root = directory
        self.root.mkdir(exist_ok=False)
        self.exe = exe.resolve(strict=True)
        self.abi = abi.resolve(strict=True)
        self.pinned = expected
        self.count,self.ns = Counter(),Counter()
        self.calls = []
        self.batches = []
        self.check_files()
        check(sys.dont_write_bytecode,"use python -B")
        sys.path.insert(0,str(self.abi))
        import wire
        import fraction_oracle
        import signed_oracle
        self.wire,self.rat,self.intref = wire,fraction_oracle,signed_oracle
        for module in (wire,fraction_oracle,signed_oracle):
            check(Path(module.__file__).resolve().parent==self.abi,"reference path")
        self.fn = {}
        for name in SIZES:
            call = ct.CDLL(str(self.abi/(name+".so"))).f0
            call.argtypes = [ct.c_void_p,ct.c_size_t]*3
            call.restype = ct.c_uint32
            self.fn[name] = call
        keep(directory/"initial.json",encode(dict(abi=PINS,exe=self.pinned)))

    def check_files(self):
        check(digest(self.exe.read_bytes())==self.pinned,"executable")
        for k,v in PINS.items():
            check(digest((self.abi/k).read_bytes())==v,"native dependency "+k)

    def call(self,name,raw):
        n,m = SIZES[name]
        check(len(raw)==n,"input size")
        self.wire.verify_binding(raw)
        dst = self.root/f"native-{len(self.calls):04d}-{name}"
        dst.mkdir()
        source,reply,work = snapped(raw),snapped(b"\xa5"*m),snapped(b"")
        before = [bytes(q) for q in (source,reply,work)]
        keep(dst/"begin",raw)
        started = time.monotonic_ns()
        code = self.fn[name](ct.byref(source,32),n,ct.byref(reply,32),m,ct.byref(work,32),0)
        self.ns[name] += time.monotonic_ns()-started
        self.count[name] += 1
        after = bytes(reply)
        keep(dst/"result",code.to_bytes(4,"little")+bytes(source)+after+bytes(work))
        check(code==m and bytes(source)==before[0] and bytes(work)==before[2]
              and after[:32]==before[1][:32] and after[-32:]==before[1][-32:],"return or guard")
        out = after[32:-32]
        self.calls.append([name,digest(raw),digest(out),code])
        return out

    def heads(self,key,rows,models,*,separate=False,trials=False):
        self.check_files()
        data = encode(dict(samples=rows,models=models,separate=separate,trials=trials))
        slot = self.root/key
        slot.mkdir()
        keep(slot/"request.json",data)
        start = time.monotonic_ns()
        raw = subprocess.check_output([self.exe],input=data,timeout=60)
        self.ns["reader_process"] += time.monotonic_ns()-start
        keep(slot/"result.json",raw)
        out = json.loads(raw)
        n = len(rows)*(len(models) if separate else 1)
        check(out["request"]==digest(data) and out["authority"]=="DENY_ALL" and
              out["forwards"]==n and out["macs"]==n*1152 and
              out["rejections"]==5*int(trials) and len(out["heads"])==len(models),"reader")
        for r,seen in zip(rows,out["records"],strict=True):
            check(r["row"]==seen["row"] and len(seen["receipts"])==(len(models) if separate else 1),
                  "reader source")
            for model,score in zip(models,seen["scores"],strict=True):
                oracle = self.intref.forward_and_eligibility(case(r,model))
                check(oracle["score"]==score,"real Reader vs independent q24")
        self.count.update(forwards=n,macs=n*1152,reader_scores=len(rows)*len(models),
                          attention_pairs=len(rows)*len(models)*136,rejected=out["rejections"],
                          processes=1)
        self.batches.append(dict(key=key,request=digest(data),result=digest(raw),forwards=n,
                                 heads=out["heads"],encoder=out["encoder"]))
        return out

    def feature(self,r,model,report,index,head_index):
        w = self.wire
        c = case(r,model)
        obs = report["records"][index]
        nums = QUERY+KEY+c["theta"]
        x = sum(c["x"],[])
        context = sha256(encode([report["request"],report["heads"][head_index],obs])).digest()
        params = sha256(w.pack(nums)).digest()
        body = w.header(w.ELIG_INPUT_MAGIC,1,context,params,sha256(w.pack(x)).digest())
        raw = w.bind_frame(body+nums+x)
        reply = self.call("eligibility",raw)
        row = w.decode_eligibility(raw,reply)
        rational = self.rat.analyze(c)
        integer = self.intref.forward_and_eligibility(c)
        check(all(row[k]==integer[k]==rational[k] for k in row),"native geometry")
        score = obs["scores"][head_index]
        check(score==integer["score"]==rational["score"],"causal score")
        return dict(phi=row["phi"],score=score,source_id=context,
                    eligibility_id=sha256(reply).digest())

    def update(self,key,theta,parent,records):
        raw = self.wire.encode_update(key,theta,parent,records,query=QUERY,key=KEY)
        out = self.wire.decode_update(raw,self.call("update",raw))
        exact = self.rat.update(theta,parent,records)
        integer = self.intref.update(theta,parent,records)
        check(exact==out and all(out[k]==integer[k] for k in out),"gradient and projection")
        return out["theta"]

    def finish(self):
        self.check_files()
        keep(self.root/"calls.json",encode(self.calls))
        return dict(counts=dict(self.count),elapsed_ns=dict(self.ns),
                    calls=digest(encode(self.calls)),readers=self.batches,exe=self.pinned)
