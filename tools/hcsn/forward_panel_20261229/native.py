"""Compile the HIA direct transition edit and validate its input domain."""
from pathlib import Path
from hashlib import sha256
import ctypes as ct
import numpy as np



class Native:
    def __init__(self,folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source=Path(__file__).with_name('transition.hepta').read_bytes()
        path=Path(folder)/'child.so'
        built=build_core(assemble_program(source),path,backend='native',kind='shared',
                         foreign_buffer_exports=(('transition_child',65536),))
        if not built['ok'] or built['artifact_sha256']!=sha256(path.read_bytes()).hexdigest():
            raise ValueError('native build')
        self.report={k:built[k] for k in ('profile','target','core_sha256','artifact_sha256',
                                         'artifact_bytes','machine_text_bytes','implementation_sha256')}
        self.report['source_sha256']=sha256(source).hexdigest()
        self.lib=ct.CDLL(str(path.resolve()))
        self.fn=self.lib.transition_child
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*2+(ct.c_uint64,ct.c_uint64)
        self.fn.restype=ct.c_uint64

    def apply(self,w,b,top,den):
        if (w.shape not in ((1024,),(2048,),(2560,)) or w.dtype!='<f4' or float(b)!=.5
                or type(top)!=int or type(den)!=int or not 0<=top<=den<=342 or not den):
            raise ValueError('expected PRED channel')
        src=w.view('<u4').astype('<u8')
        e=(src>>23)&255
        if np.any((e==255)|((e<3)&((src&0x7fffffff)!=0))):
            raise ValueError('requires normal parent and child or signed zero')
        dst=np.empty(len(src)+1,dtype='<u8')
        status=self.fn(src.ctypes.data,src.nbytes,dst.ctypes.data,dst.nbytes,top,den)
        if status or dst.max()>0xffffffff:
            raise ArithmeticError('HIA word')
        return dst.astype('<u4').view('<f4')


