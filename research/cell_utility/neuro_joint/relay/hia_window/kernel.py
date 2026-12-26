"""Binary64 input pairs. The scalar budget and all output costs are in 2**-48 units."""
import ctypes
from hashlib import sha256
from math import nextafter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from prefix import root
from ..model import check
from ..window_gate.kernel import ERROR,FALLBACK,M,Q,formula
from ..window_gate.session import project


HERE = Path(__file__).resolve().parent
EXPORTS = (("batch",8192),)
U64,PTR = ctypes.c_uint64,ctypes.c_void_p


def program_text():
    base = (HERE/"../window_gate/gate.hepta").read_text()
    prior = (HERE/"../../../hia_online/diagonal.hepta").read_text()
    helpers = prior[prior.index("fn hr_read("):]
    check(helpers.count('"value":4')==1,"word width")
    helpers = helpers.replace('write32','write64').replace('"value":4','"value":8')
    return (base+"\n"+helpers+"\n"+(HERE/"batch.hia").read_text()).encode()


def scalar(p,q,b,kernel):
    s,costs = np.empty(len(p)),np.empty((len(p),2),np.int64)
    fallback = clipped = 0
    for j,(a,c) in enumerate(zip(p,q,strict=True)):
        s[j],costs[j,0],costs[j,1],same,cut = project(a,c,b,kernel)
        fallback += int(same)
        clipped += int(cut)
    return s,costs,fallback,clipped


def compare(a,b):
    check(np.array_equal(a[0].view("<u8"),b[0].view("<u8")) and np.array_equal(a[1],b[1])
          and a[2:]==b[2:],"batch mismatch")


def examples():
    rng = np.random.default_rng(2412914)
    values = [-0.,0.,nextafter(0.,1.),2.**-1022,2.**-27,nextafter(2.**-25,0.),
              .5/Q,1.5/Q,2.5/Q,3.5/Q,.5,nextafter(.5,1.),nextafter(1.,0.),1.]
    edge = np.array([(p,q) for p in values for q in values],"<f8")
    for b in (0,1,Q-1,Q,2*Q,M//50,M):
        yield edge,b
    for n in (1,3,17,38,64,128,255,256):
        for b in (1,M//50,int(rng.integers(1,M))):
            yield rng.random((n,2)),b


def invalid():
    rows = np.array([[.5,.25],[0.,1.]],"<f8")
    valid = rows.tobytes()
    for raw,b,cap in ((b"",1,0),(valid[:-1],1,48),(valid,0,47),(valid,0,49),
                      (valid,M+1,48),(bytes(16*257),0,257*24)):
        yield raw,b,cap,100
    for field in range(2):
        for v in (-nextafter(0.,1.),-1.,nextafter(1.,2.),np.nan,np.inf,-np.inf):
            bad = rows.copy()
            bad[-1,field] = v
            yield bad.tobytes(),M//50,48,101


class Batch:
    def __init__(self,scalar_native):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_agent_buffers import reference_observation
        from hepta.hia_program_native import build_program_machine
        start = perf_counter_ns()
        source = program_text()
        images = []
        for _ in range(2):
            program = assemble_program(source)
            with TemporaryDirectory(prefix="hia_batch_") as tmp:
                path = Path(tmp)/"batch.so"
                record = build_program_machine(program,path,linker="ld",foreign_buffer_exports=EXPORTS)
                image = path.read_bytes()
                check(sha256(image).hexdigest()==record["artifact_sha256"],"image")
                images.append((program.sha256,image))
                self.lib = ctypes.CDLL(str(path))
        check(images[0]==images[1],"machine bytes")
        self.entry = self.lib.batch
        self.entry.argtypes = (PTR,U64,PTR,U64,U64)
        self.entry.restype = U64
        split = perf_counter_ns()
        valid,tests,interpreted = [],[],0
        for x,b in examples():
            p,q = x.T
            a = self.convert(p,q,b)
            compare(a,scalar(p,q,b,formula))
            compare(a,scalar(p,q,b,scalar_native))
            valid.append((x.tobytes(),b))
        for raw,b,cap,status in invalid():
            before = bytes([165])*cap
            result,data = self.raw(raw,b,before)
            check(result==status and data==before,"partial writes")
            tests.append((raw,b,before))
        middle = perf_counter_ns()
        digest = []
        for raw,b,initial in tests+[(r[:16*5],b,bytes(24*min(5,len(r)//16))) for r,b in valid[:12]]:
            result,output = self.raw(raw,b,initial)
            args = [dict(bytes_hex=raw.hex()),dict(bytes_hex=initial.hex()),b]
            expected = reference_observation(program,dict(function="batch",arguments=args),EXPORTS,
                                             steps=10_000_000,heap=16*1024*1024)
            check(expected["status"]=="returned" and expected["values"]==[result] and
                  expected["buffers"][0]["sha256"]==sha256(raw).hexdigest() and
                  expected["buffers"][1]["sha256"]==sha256(output).hexdigest(),"Core")
            interpreted += 1
            digest.append([result,sha256(output).hexdigest()])
        self.times = dict(build_twice=split-start,synthetic=middle-split,core=perf_counter_ns()-middle)
        self.identity = dict(core=program.sha256,source=sha256(source).hexdigest(),
                             image=sha256(image).hexdigest(),size=len(image),
                             valid=len(valid),examples=sum(len(v[0])//16 for v in valid),
                             invalid=len(tests),interpreted=interpreted,checks=root(digest))

    def raw(self,raw,b,before):
        source = ctypes.create_string_buffer(raw)
        destination = ctypes.create_string_buffer(before)
        status = self.entry(source,len(raw),destination,len(before),b)
        check(source.raw[:len(raw)]==raw and status>>32==0,"ABI")
        return status,destination.raw[:len(before)]

    def convert(self,p,q,b):
        check(0<len(p)<=256 and p.shape==q.shape==(len(p),) and type(b) is int and 0<=b<=M,
              "batch shape")
        x = np.empty((len(p),2),"<f8")
        x[:,0],x[:,1] = p,q
        out = np.empty((len(p),3),"<u8")
        status = self.entry(x.ctypes.data,x.nbytes,out.ctypes.data,out.nbytes,b)
        check(status==0,"batch admission")
        words = out[:,0]
        check(np.all(words<ERROR),"batch output")
        costs = out[:,1:].astype(np.int64)-M
        check(costs.min()>=-M and costs.max()<=b and (costs.max(axis=1)>=0).all(),"costs")
        fallback = words==FALLBACK
        s = np.where(fallback,q,words.astype(float)/Q)
        clipped = np.count_nonzero((~fallback)&(words!=np.rint(p*Q)))
        return s,costs,int(fallback.sum()),int(clipped)
