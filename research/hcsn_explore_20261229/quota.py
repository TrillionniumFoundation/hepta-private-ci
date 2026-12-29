"""Ordinary price and probe quota are distinct. Only simulated local denials are considered."""
import ctypes as ct
from hashlib import sha256
from itertools import product
from pathlib import Path
import struct


class Quota:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src = Path(__file__).with_name('quota.hepta').read_bytes()
        path = Path(tmp)/'quota.so'
        info = build_core(assemble_program(src),path,backend='native',kind='shared',
                          foreign_buffer_exports=(('quota',1<<20),))
        assert info['ok'] and sha256(path.read_bytes()).hexdigest()==info['artifact_sha256']
        self.lib = ct.CDLL(str(path.resolve()))
        self.fn = self.lib.quota
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.fn.restype = ct.c_uint64
        self.info = {k:info[k] for k in ('core_sha256','artifact_sha256','target',
                                        'implementation_sha256','machine_text_bytes')}
        self.info['source_sha256']=sha256(src).hexdigest()

    def apply(self,ordinal,fee,spent,cap,used,prior,enabled):
        row = ordinal,fee,spent,cap,used,prior,enabled
        if (not all(type(x) is int for x in row) or not 1<=ordinal<=3080 or fee not in (2,3,6)
            or not 0<=spent<=12 or not 0<=used<=cap<=3080 or prior not in (0,1)
            or enabled not in (0,1)):
            raise ValueError('quota contract')
        raw = struct.pack('<7Q',*row)
        source = ct.create_string_buffer(raw,len(raw))
        dest = ct.create_string_buffer(24)
        assert self.fn(source,56,dest,24)==0 and source.raw==raw
        answer = struct.unpack('<3Q',dest.raw)
        probe = int(enabled and not prior and ordinal%4==1 and used+fee<=cap and spent+fee<=12)
        assert answer==(probe,used+fee*probe,spent+fee*probe)
        return answer

    def test(self):
        n = granted = invalid = 0
        for row in product((1,2,4,5,9,12,3080),(2,3,6),(1,3,6,9,12),(0,6,9,10,11,12),(0,1),(0,1)):
            n+=1
            granted+=self.apply(*row[:3],12,*row[3:])[0]
        legal=(1,3,3,12,6,0,1)
        for i,bad in enumerate((0,5,13,5,13,2,True)):
            try:
                self.apply(*legal[:i],bad,*legal[i+1:])
            except ValueError:
                invalid+=1
        assert invalid==7
        return dict(cases=n,granted=granted,invalid=invalid)
