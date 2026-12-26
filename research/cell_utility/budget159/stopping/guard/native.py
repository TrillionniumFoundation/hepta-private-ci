"""Assemble pinned upstream HIA. Use only explicitly allocated local buffers."""
import ctypes as C
from hashlib import sha256
from math import isfinite
from pathlib import Path
from struct import pack,unpack
from tempfile import TemporaryDirectory

from recheck.milestone20 import distance
from recheck.milestone22 import PATCH,STOP,threshold
from ...reproduce import read,require
from ..inverse.native import WORK,MARK

STOPPER = "first_stopping_threshold_rn64"
WRITER = "apply_bias3_with_exact_radius"
PINS = {
    STOPPER:(STOP+"STOPPING_THRESHOLD.hia","9394c59b48203ba1a8c925dac9fb006d5a95fd523cee90765c911b6b6f422053",
             "e5d83353f891562f86c9b5082037cbdaec2692ebe7135b4a9577de8333e22324",
             "f01b45e3f0240f05e21572e52b6e16f3f69e08fafcc823963f4f937ac257420c",41,2),
    WRITER:(PATCH+"BIAS3_PATCH.hia","19f731cde74951f46e5f7548fd375edd21da77b2246ff6d69df34cb2718b5256",
            "391f836e8c10fa523639c26628b1ec970065d14ef0635d7ce85a77e41169f363",
            "ab13ab7e3939cde1ff60c80bdbc260dfe60eaf50ecd9f23c51e5798b82207448",3168,5),
}


def compile_kernel(source,fn):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    name,h,core,expected,maximum,count = PINS[fn]
    raw = (source/name).read_bytes()
    require(sha256(raw).hexdigest()==h,"HIA source")
    program = assemble_program(raw.decode())
    require(program.sha256==core,"Core identity")
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"program.so"
        meta = build_program_machine(program,path,linker="ld",foreign_buffer_exports=((fn,maximum),))
        image = path.read_bytes()
        require(sha256(image).hexdigest()==meta["artifact_sha256"]==expected,"native identity")
        kernel = getattr(C.CDLL(str(path)),fn)
        kernel.argtypes = (C.c_void_p,C.c_uint64)*count
        kernel.restype = C.c_uint32
    return kernel,dict(source=h,core=core,image=expected,bytes=len(image))


def args(parts):
    arrays = [C.create_string_buffer(s,len(s)) for s in parts]
    return tuple(arg for arr in arrays for arg in (arr,len(arr)))


def invoke(kernel,inputs):
    q = args(inputs)
    status = kernel(*q)
    return (status,)+tuple(b.raw for b in q[::2])


def calibrate(source,kernel):
    cases = read(source/STOP,"ORACLE.saved.json")["cases"]
    require(len(cases)==60,"menu")
    for case in cases:
        body,out = (bytes.fromhex(x["bytes_hex"]) for x in case["arguments"])
        require(len(body)<=41 and len(out)<=17,"envelope")
        code,buf = threshold(body,out)
        require(invoke(kernel,(body,out))==(code,body,buf),"stopping menu")
    return len(cases)


def packet(parent,after,radius):
    require(len(parent)==len(after)==32 and parent[24:]==after[24:],"fourth word")
    return b"".join(parent[k:k+8]+after[k:k+8] for k in range(0,24,8))+pack("<d",radius)


def expected(parts):
    body,parent,model,work,out = parts
    def refuse(code):
        return (code,)+parts
    if tuple(map(len,parts))!=(56,32,32,3168,8):
        return refuse(3)
    for k in range(0,32,8):
        if parent[k:k+8]!=model[k:k+8]:
            return refuse(5)
        if not isfinite(unpack("<d",model[k:k+8])[0]):
            return refuse(1)
    if parent[:24]!=b"".join(body[k:k+8] for k in range(0,48,16)):
        return refuse(5)
    code,inside,workspace = distance(body,[56,3168,8])
    if code:
        return refuse(code)
    target = b"".join(body[k+8:k+16] for k in range(0,48,16))+parent[24:]
    return (0 if inside else 6,body,parent,target if inside else model,workspace,pack("<Q",inside))


def exchange(kernel,parts):
    truth = expected(parts)
    actual = invoke(kernel,parts)
    require(actual==truth,"status, parent, model, workspace or inside byte")
    return actual


def patch(kernel,parent,after,radius):
    return exchange(kernel,(packet(parent,after,radius),parent,parent,WORK,MARK))


def negatives(kernel,parent,after,radius):
    body = packet(parent,after,radius)
    cases = [(5,(body,parent,after,WORK,MARK)),(5,(body,after,after,WORK,MARK)),
             (1,(body[:-8]+pack("<d",float("inf")),parent,parent,WORK,MARK)),
             (4,(body[:-8]+pack("<d",-radius),parent,parent,WORK,MARK))]
    parts = (body,parent,parent,WORK,MARK)
    for i,x in enumerate(parts):
        cases.append((3,parts[:i]+(x[:-1],)+parts[i+1:]))
    for offset in range(0,32,8):
        p = parent[:offset]+bytes([parent[offset]^1])+parent[offset+1:]
        cases.append((5,(body,parent,p,WORK,MARK)))
    for code,q in cases:
        r = exchange(kernel,q)
        require(r[0]==code and r[3]==q[2],"refusal")
    return len(cases)
