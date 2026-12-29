"""Portable layout check and native x86_64 HIA writer for the four output fields."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import numpy as np
from .facts import check


class Writer:
    def __init__(self,work):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src=Path(__file__).with_name('object.hepta').read_bytes()
        out=Path(work)/'object.so'
        r=build_core(assemble_program(src),out,backend='native',kind='shared',
                     foreign_buffer_exports=(('object_row',256),))
        check(r['ok'] and sha256(out.read_bytes()).hexdigest()==r['artifact_sha256'],'native build')
        self.report={k:r[k] for k in ('target','artifact_bytes','core_sha256','artifact_sha256',
                                     'machine_text_bytes','implementation_sha256','profile')}
        self.report['source_sha256']=sha256(src).hexdigest()
        self.lib=ct.CDLL(str(out.resolve()))
        self.fn=self.lib.object_row
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*2
        self.fn.restype=ct.c_uint64

    def emit(self,ids):
        check(all(type(x) is int and 0<=x<2**32 for x in ids),'entity')
        src=np.array(ids,dtype='<u8')
        out=np.empty((len(src),32),dtype='<u8')
        for i in range(len(src)):
            check(not self.fn(src.ctypes.data+8*i,8,out.ctypes.data+256*i,256),'HIA write')
        check(np.all(out<2**32),'word')
        return out.astype('<u4').view('<f4')
