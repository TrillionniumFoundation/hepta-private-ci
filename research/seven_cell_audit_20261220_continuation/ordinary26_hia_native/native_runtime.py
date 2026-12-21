"""Call the unchanged product HIA dot entry; all buffers belong to this caller."""
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import struct
import time

def require(condition,message):
    if not condition:
        raise ValueError(message)

class NativeDot:
    def __init__(self,build,trace_path):
        require(platform.system()=="Linux" and platform.machine()=="x86_64","native target")
        build=Path(build)
        receipt=json.loads((build/"BUILD_RESULT.json").read_text())
        require(receipt["status"]=="PASS","native build failed")
        library=build/receipt["library"]
        require(hashlib.sha256(library.read_bytes()).hexdigest()==receipt["library_sha256"],"native library changed")
        self.library_sha256=receipt["library_sha256"]
        self.handle=ctypes.CDLL(str(library))
        self.function=self.handle.f0
        self.function.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*3
        self.function.restype=ctypes.c_uint32
        self.trace=Path(trace_path).open("x")
        self.calls=0
        self.native_ns=0
        self.durations=[]

    def raw(self,source,output,workspace,label,expect_rejection=False):
        before=(source,output,workspace)
        guards=[(bytes([0x91+i])*16,bytes([0xd1+i])*16) for i in range(3)]
        buffers=[ctypes.create_string_buffer(a+b+c,len(b)+32) for b,(a,c) in zip(before,guards)]
        args=[v for buf,b in zip(buffers,before) for v in (ctypes.addressof(buf)+16,len(b))]
        self.calls+=1
        def record(event,data,borders,**extra):
            self.trace.write(json.dumps({"event":event,"call":self.calls,"label":label,
                "buffers_hex":[b.hex() for b in data],"guards_hex":[[a.hex(),b.hex()] for a,b in borders],**extra},sort_keys=True)+"\n")
            self.trace.flush()
        record("before",before,guards,expect_rejection=expect_rejection)
        started=time.perf_counter_ns()
        status=self.function(*args)
        elapsed=time.perf_counter_ns()-started
        self.native_ns+=elapsed
        self.durations.append(elapsed)
        memory=[bytes(b) for b in buffers]
        after=tuple(b[16:16+len(v)] for b,v in zip(memory,before))
        borders=[(b[:16],b[16+len(v):]) for b,v in zip(memory,before)]
        record("after",after,borders,status=status,native_ns=elapsed)
        require(borders==guards and after[0]==source and after[2]==workspace,"input/guards changed")
        if expect_rejection:
            require(status==0xffffffff and after==before,"nontransactional rejection")
        else:
            require(status==len(output),"native output status")
        return after[1]

    def dot(self,weights,features,label):
        source=struct.pack("<26h",*map(int,weights))
        workspace=struct.pack("<26h",*map(int,features))
        output=self.raw(source,b"\x6d"*16,workspace,label)
        value,tail=struct.unpack("<QQ",output)
        require(tail==0,"native phase tail")
        return int(value)-(1<<40)
