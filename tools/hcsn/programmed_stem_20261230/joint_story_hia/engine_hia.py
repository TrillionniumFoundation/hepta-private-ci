from pathlib import Path
from hashlib import sha256
import ctypes as ct
import sys
D=Path(__file__).resolve().parent
sha=lambda x:sha256(x).hexdigest()


class Kernel:
    def __init__(self,work,folder):
        compiler=D.parent/'action_native'
        for name,key in [('probe.py','368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a'),
                         ('DEPENDENCIES.json','d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad')]:
            assert sha((compiler/name).read_bytes())==key
        sys.path.insert(0,str(compiler))
        from probe import prepare
        _,native=prepare((work/'deps').resolve())
        from hepta import hia_agent_assembly
        source=(D/'predict.hepta').read_bytes()
        core=hia_agent_assembly.assemble_program(source.decode())
        obj=native.emit_program_machine(core,foreign_buffer_exports=(('predict',1<<20),('inspect',1<<20)))
        lib=folder/'predict.so'
        native.compile_program_machine(obj,program=core,output=lib,linker='ld')
        self.identity=dict(source=sha(source),core=core.sha256,object_bytes=len(obj.object_bytes),
                           object=sha(obj.object_bytes),elf=sha(lib.read_bytes()))
        self.lib=ct.CDLL(str(lib.resolve()))
        self.inspect=self.lib.inspect
        self.inspect.argtypes=[ct.c_void_p,ct.c_size_t]*2
        self.inspect.restype=ct.c_uint64
        self.fn=self.lib.predict
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*4
        self.fn.restype=ct.c_uint64

Q=1<<44

class Weights:
    def __init__(self,program,code,raw,key):
        if sha(program)!=code or sha(raw)!=key:
            raise ValueError("unrecognized bytes")
        if len(program)!=52 or raw[:4]!=b'COL1' or len(raw)<=980004 or len(raw)>980004+(1<<20) or (len(raw)-4)%14:
            raise ValueError("layout")
        self.raw=raw
        self.identity=key
        self.a=program+raw[:980004]
        self.b=raw[980004:]


class Native(Kernel):
    def predict(self,w,n,x,mode):
        import numpy as np
        import struct
        assert 1<=len(n)<=480 and len(n)==len(x)
        pair=np.column_stack([np.asarray(n,"<u8"),np.asarray(x,"<u8")])
        req=struct.pack("<Q",mode)+pair.tobytes()
        out=ct.create_string_buffer(2072*len(n))
        code=self.fn(w.a,len(w.a),w.b,len(w.b),req,len(req),out,len(out))
        if code:
            if code!=1 or any(out.raw):
                raise RuntimeError("native error or partial output")
            raise ValueError("rejected request")
        return np.frombuffer(out.raw,"<u8").reshape(-1,259)
