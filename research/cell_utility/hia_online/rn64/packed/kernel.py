"""Link a batched HIA extension against the exact reviewed word program."""
from hashlib import sha256
from pathlib import Path
import struct
from ..replay import require

HERE = Path(__file__).parent
CORE = "0e8c205830e100e6ab421d3e32a6aabb6686c6a7c7e08348bda35e87395cb1d6"
IMAGE = "7e0522a85051a52717b51662c25b790787b5958c5c43b7c3d36ef18fd841e781"
ENTRY = "head159_batch"
EXPORTS = ((ENTRY,32768),)


def build(src,tmp):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hepta.hia_agent_service import _signatures
    source = (src/"PRIMITIVES.hia").read_text().rstrip()+"\n"+(HERE/"batch.hia").read_text()
    program = assemble_program(source)
    require(program.sha256==CORE,"program")
    path = tmp/"packed.so"
    receipt = build_program_machine(program,path,linker="ld",foreign_buffer_exports=EXPORTS)
    image = path.read_bytes()
    require(len(image)==42992 and sha256(image).hexdigest()==IMAGE==receipt["artifact_sha256"],"native")
    return program,image,_signatures(program,EXPORTS)


def case(raw,capacity,code,result):
    require((not code and len(result)==capacity) or (code and not result),"result size")
    sentinel = b"\xa5"*capacity
    def buf(n,kind,s):
        return dict(argument=n,kind=kind,byte_length=len(s),sha256=sha256(s).hexdigest())
    return dict(function=ENTRY,arguments=[dict(bytes_hex=raw.hex()),dict(bytes_hex=sentinel.hex())],
                expected=dict(status="returned",values=[code],
                              buffers=[buf(0,"readbuf",raw),buf(1,"mutbuf",sentinel if code else result)]))


def run(kernel,rows,core=False):
    from hepta.hia_agent_runner import run_native_batch,run_reference_batch
    program,image,signatures = kernel
    opts = dict(timeout_ms=120000,memory_bytes=512*1024*1024,foreign_buffer_exports=EXPORTS)
    reply = (run_reference_batch(program,rows,**opts) if core else
             run_native_batch(image,signatures,rows,**opts))
    require(reply["status"]=="returned" and reply["termination_confirmed"],reply["status"])
    info = reply["report"]
    require(info["artifact_sha256"]==(CORE if core else IMAGE),"identity")
    require(info["complete"] and info["completed_cases"]==len(rows),"incomplete")
    for i,(entry,out) in enumerate(zip(rows,info["observations"],strict=True)):
        need = entry["expected"]
        require(not out.get("mismatch",False) and {k:out[k] for k in need}==need,f"batch {i}")
    return dict(process_wall_ns=int(reply["wall_ns"]),native_ffi_ns=int(info.get("total_native_ns","0")))


def checked_case(raw,capacity,ref):
    if capacity%24 or not 1<=capacity//24<=64 or len(raw)!=1272+448*(capacity//24):
        return case(raw,capacity,3,b"")
    output = bytearray()
    for i in range(capacity//24):
        start = 1272+i*448
        features = raw[start:start+424]
        for j in range(3):
            total = ref.dot53_bytes(raw[j*424:(j+1)*424]+features)
            status = ref.result_status(total)
            if status:
                return case(raw,capacity,status,b"")
            parent, = struct.unpack_from("<Q",raw,start+424+8*j)
            answer = ref.add_words(parent,total)
            status = ref.result_status(answer)
            if status:
                return case(raw,capacity,status,b"")
            output.extend(struct.pack("<Q",answer))
    return case(raw,capacity,0,bytes(output))


def tests(ref):
    zero = bytes(1720)
    rows = [(zero,24),(zero[:-1],24),(zero+b"x",24),(zero,23),(zero,25),
            (b"",0),(bytes(1272),0),(bytes(1272+65*448),65*24)]
    for n in (1,2):
        buf = bytearray(1272+n*448)
        for j in range(3):
            struct.pack_into("<d",buf,424*j+8*j,1.+j)
        for i in range(n):
            struct.pack_into("<3d",buf,1272+448*i,.5,-1.25,1.5)
        rows.append((bytes(buf),24*n))
        for where in (0,1272,1272+448*n-8):
            for invalid in (float("inf"),float("-inf"),float("nan")):
                damaged = buf.copy()
                struct.pack_into("<d",damaged,where,invalid)
                rows.append((bytes(damaged),24*n))
        struct.pack_into("<d",buf,1272+448*(n-1)+16,float.fromhex("0x1.fffffffffffffp1023"))
        rows.append((bytes(buf),24*n))
    return [checked_case(raw,size,ref) for raw,size in rows]
