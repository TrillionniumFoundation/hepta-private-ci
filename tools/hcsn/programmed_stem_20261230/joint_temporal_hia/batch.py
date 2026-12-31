"""One v9 foreign-buffer call for a bounded, versioned sequence of temporal events."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import struct
import sys
import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_temporal'))
from model import Reader, validate, require

SOURCE = '083b7ce78e4ff9a98315e34e4777fbcad43da652868bc13eec2c643f660a25c1'
TABLE = '4b1f138520ddb234e24e063addfa84cf2ab1163fdc4b64166396e879d4eec39b'
PARENT = '196a6a95bfc000c8a4b97036a5d5a296c3aca3d9a76fe67a18cf4245c67ed0af'
MAX = 4096
STATE = struct.Struct('<8s32sQ64Q')
PROGRESS = struct.Struct('<QQ')
EVENT = struct.Struct('<BBBBI')
HEADER = b'HXTSTA01'


def sha(x):
    return sha256(x).hexdigest()


class Kernel:
    def __init__(self,deps,folder,*,lookup=False):
        name = 'table' if lookup else 'batch'
        compiler = D.parent/'action_native'
        for p,expected in {
                'probe.py':'368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a',
                'DEPENDENCIES.json':'d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad'
        }.items():
            require(sha((compiler/p).read_bytes())==expected)
        sys.path.insert(0,str(compiler))
        from probe import prepare
        _,emitter = prepare(deps.resolve())
        from hepta import hia_agent_assembly
        source = (D/(name+'.hepta')).read_bytes()
        require(sha(source)==(TABLE if lookup else SOURCE))
        core = hia_agent_assembly.assemble_program(source.decode())
        obj = emitter.emit_program_machine(core,foreign_buffer_exports=(('batch',1<<20),))
        libraries = [folder/(name+'_one.so'),folder/(name+'_two.so')]
        for lib in libraries:
            emitter.compile_program_machine(obj,program=core,output=lib,linker='ld')
        binary = libraries[0].read_bytes()
        require(binary==libraries[1].read_bytes())
        self.identity = dict(source=sha(source),core=core.sha256,object_bytes=len(obj.object_bytes),
                             object_sha256=sha(obj.object_bytes),elf_bytes=len(binary),elf=sha(binary))
        self.fn = ct.CDLL(str(libraries[0].resolve())).batch
        self.fn.argtypes = [ct.c_void_p,ct.c_size_t]*3
        self.fn.restype = ct.c_uint64
        self.calls = 0

    def invoke(self,w,r,d):
        self.calls += 1
        return self.fn(w,len(w),r,len(r),d,len(d))


def packet(state,events,*,first=None):
    require(type(state) is bytes and len(state)==STATE.size)
    require(type(events) in (tuple,list) and 1<=len(events)<=MAX)
    if first is None:
        first = struct.unpack_from('<Q',state,40)[0]+1
    require(type(first) is int and 1<=first<1<<32)
    parts = [state,PROGRESS.pack(first,len(events))]
    for evt in events:
        require(type(evt) in (tuple,list) and len(evt)==4)
        c,t,r,elapsed = evt
        validate(c,t,r,elapsed)
        parts.append(EVENT.pack(c,t,r,0,elapsed))
    return b''.join(parts)


def outputs(data):
    return np.frombuffer(data,'u1',offset=STATE.size).reshape(-1,8)[:,:5]


class Engine:
    """Only committed state is retained. The owner must serialize its calls."""
    def __init__(self,kernel,bits,*,expected=PARENT):
        reader = Reader(bits)
        require(reader.identity==expected)
        self.kernel = kernel
        self.identity = bytes.fromhex(reader.identity)
        self.model = self.identity + np.packbits(bits,bitorder='little').tobytes()
        origin = int(reader.init[1]@(1<<np.arange(6))) | (int(reader.init[0]@(1<<np.arange(6)))<<6)
        self.cold = STATE.pack(HEADER,self.identity,0,*([origin]*64))
        self.reset()

    def reset(self):
        self.state = self.cold

    def run(self,events,*,first=None):
        command = packet(self.state,events,first=first)
        target = ct.create_string_buffer(STATE.size+8*len(events))
        code = self.kernel.invoke(self.model,command,target)
        if code:
            if code != 1 or any(target.raw):
                raise RuntimeError('native trap or partial output')
            raise ValueError('native rejection')
        result = target.raw
        self.state = result[:STATE.size]
        return outputs(result).copy()


class TableEngine(Engine):
    """Same checked transport, analytically generated direct transition table, class only."""
    def __init__(self,kernel):
        from controls import Table
        table = Table()
        payload = b'HXTABL01'+b''.join(a.tobytes() for a in
                    (table.age,table.update,table.read,table.order,table.terms))+bytes(8)
        self.identity = bytes.fromhex(sha(payload))
        self.model = self.identity+payload
        require(len(self.model)==24784)
        self.kernel = kernel
        self.cold = STATE.pack(HEADER,self.identity,0,*([0]*64))
        self.reset()
