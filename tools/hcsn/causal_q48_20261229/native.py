"""Native bridge for the local HIA v9 Q48 calculation. No host-side aggregation."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack

HERE = Path(__file__).resolve().parent
SIZE = 151
LIMIT = 1<<64
MASS = 1<<48
HIA_SHA256 = '8df8735a4fdcae3eb1d85a56f8a98eb6e2dc671fa4673840e77f17b3e375c3f6'
FROZEN_Q48_SHA256 = 'cfdff796931c4e2f1e624c0a30d844f57605dd693cd3ebc8d5de70dbbf0f172a'
LENGTHS = {'q48_round':40,'q48_aggregate':40,'q48_compile':3656}


def require(valid, message):
    if not valid:
        raise ValueError(message)


def state(x):
    require(type(x) is int and abs(x)<=LIMIT,'Q61 state')
    return pack('<3Q',int(x<0),abs(x)>>64,abs(x)&(LIMIT-1))


def unpack_result(raw):
    sign,hi,lo = unpack('<3Q',raw[:24])
    mag = hi*LIMIT+lo
    require(sign in (0,1) and mag<=LIMIT and not (sign and mag==0),'noncanonical')
    return int.from_bytes(raw[24:40],'little',signed=True), -mag if sign else mag


class Native:
    def __init__(self,folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src = (HERE/'q48.hepta').read_bytes()
        require(sha256(src).hexdigest()==HIA_SHA256,'changed HIA source')
        program = assemble_program(src)
        exports = tuple((f['name'],8192) for f in program.as_dict()['functions'] if f['name'] in LENGTHS)
        require(len(exports)==len(LENGTHS),'native entrypoints')
        file = Path(folder)/'q48.so'
        require(not file.exists(),'existing output')
        result = build_core(program,file,backend='native',kind='shared',foreign_buffer_exports=exports)
        require(result['ok'] and result['artifact_sha256']==sha256(file.read_bytes()).hexdigest(),'build')
        self.build = {k:result[k] for k in ('core_sha256','artifact_sha256','artifact_bytes','object_sha256',
                      'implementation_sha256','exports','foreign_buffer_exports','machine_text_bytes')}
        self.build['hia_source_sha256'] = sha256(src).hexdigest()
        self.lib = ct.CDLL(str(file.resolve()))
        self.calls = {}
        for name,_ in exports:
            fn = getattr(self.lib,name)
            fn.argtypes = ct.c_void_p,ct.c_uint64,ct.c_void_p,ct.c_uint64
            fn.restype = ct.c_uint64
            self.calls[name] = 0

    def invoke(self,name,raw,out_length=None):
        require(name in self.calls and type(raw) is bytes and len(raw)<=8192,'native input')
        n = LENGTHS[name] if out_length is None else out_length
        require(type(n) is int and 0<=n<=8192,'output length')
        src = ct.create_string_buffer(raw)
        dst = ct.create_string_buffer(n+8)
        signature = b'Q48CHECK'
        dst[n:] = signature
        code = getattr(self.lib,name)(src,len(raw),dst,n)
        self.calls[name] += 1
        require(src.raw==raw+b'\0' and dst[n:]==signature and code>>32==0,'buffer boundary')
        return code, dst[:n] if code==0 else None

    def checked(self,name,raw):
        code,data = self.invoke(name,raw)
        require(code==0,name+' rejected, status '+str(code))
        return data

    def aggregate(self,weights,values):
        require(type(weights) is bytes and len(weights)==1208 and len(values)==SIZE,'shape')
        packet = weights+b''.join(map(state,values))
        return unpack_result(self.checked('q48_aggregate',packet))

    def rounded(self,acc):
        require(type(acc) is int and -(1<<127)<=acc<(1<<127),'accumulator encoding')
        return unpack_result(self.checked('q48_round',acc.to_bytes(16,'little',signed=True)))

    def compile(self,wire,*,frozen=True):
        """Consume exactly 151 little-endian F64 words. Return the untouched HIA prefix."""
        raw = self.checked('q48_compile',wire)[:1208]
        if frozen:
            require(sha256(raw).hexdigest()==FROZEN_Q48_SHA256,'not the frozen integer bank')
        return raw
