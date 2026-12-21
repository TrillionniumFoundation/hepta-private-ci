"""Owned byte-level native chain; host never computes a replacement numeric output."""
import ctypes
import json
from pathlib import Path
import platform
import time
from build import MODULES,sha,require,source_manifest

class NativeGroup:
    def __init__(self,build,trace_path):
        require(platform.system()=="Linux" and platform.machine()=="x86_64","native target")
        self.build=Path(build);self.source=Path(__file__).resolve().parent
        self.receipt=json.loads((self.build/"BUILD_RESULT.json").read_text())
        require(self.receipt["status"]=="PASS" and self.receipt["source_files"]==source_manifest(self.source),"source/build identity")
        self.handles=[];self.functions={};self.calls=0
        self.counts={scope:{name:0 for name in MODULES} for scope in ("scientific","control")}
        self.native_ns={scope:{name:0 for name in MODULES} for scope in ("scientific","control")}
        self.trace=Path(trace_path).open("x")
        for name in MODULES:
            row=self.receipt["modules"][name];path=self.build/row["library"]
            require(sha(path)==row["library_sha256"],"native library identity")
            handle=ctypes.CDLL(str(path));self.handles.append(handle)
            fn=handle.f0;fn.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*3;fn.restype=ctypes.c_uint32
            self.functions[name]=fn

    def call(self,name,source,output,workspace,label,scope="scientific",expected_status=None):
        require(scope in self.counts and name in self.functions,"native call registry")
        before=(source,output,workspace)
        guards=[(bytes([0x92+i])*16,bytes([0xe2+i])*16) for i in range(3)]
        buffers=[ctypes.create_string_buffer(a+b+c,len(b)+32) for b,(a,c) in zip(before,guards)]
        args=[value for buf,b in zip(buffers,before) for value in (ctypes.addressof(buf)+16,len(b))]
        self.calls+=1;self.counts[scope][name]+=1
        expected=len(output) if expected_status is None else expected_status
        def record(event,data,borders,**extra):
            self.trace.write(json.dumps({"event":event,"call":self.calls,"module":name,"scope":scope,"label":label,
                "buffers_hex":[b.hex() for b in data],"guards_hex":[[a.hex(),b.hex()] for a,b in borders],**extra},sort_keys=True)+"\n")
            self.trace.flush()
        record("before",before,guards,expected_status=expected)
        started=time.perf_counter_ns();status=self.functions[name](*args)
        elapsed=time.perf_counter_ns()-started;self.native_ns[scope][name]+=elapsed
        memory=[bytes(b) for b in buffers]
        after=tuple(b[16:16+len(v)] for b,v in zip(memory,before))
        borders=[(b[:16],b[16+len(v):]) for b,v in zip(memory,before)]
        record("after",after,borders,status=status,native_ns=elapsed)
        require(status==expected,"native status")
        require(borders==guards and after[0]==source and after[2]==workspace,"input/guards changed")
        if status>=0xfffffffe:require(after==before,"rejection wrote a buffer")
        return after[1]

    def final_checks(self):
        require(self.receipt["source_files"]==source_manifest(self.source),"source changed")
        for row in self.receipt["modules"].values():
            require(sha(self.build/row["library"])==row["library_sha256"],"native library changed")
