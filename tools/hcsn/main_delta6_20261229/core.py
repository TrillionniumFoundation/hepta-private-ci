"""Exact conversion to a signed lattice once centered coefficients have been verified."""
from pathlib import Path
from hashlib import sha256
import numpy as np
import ctypes as c
from ..multihop_20261229.facts import check


class Row:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source=Path(__file__).with_name('restore.hepta').read_bytes()
        path=Path(tmp)/'restore.so'
        r=build_core(assemble_program(source),path,backend='native',kind='shared',
                     foreign_buffer_exports=(('restore_ref',1240),))
        check(r['ok'] and sha256(path.read_bytes()).hexdigest()==r['artifact_sha256'],'build')
        self.meta={k:r[k] for k in ['profile','target','machine_text_bytes','artifact_bytes','core_sha256',
                                    'artifact_sha256','implementation_sha256']}
        self.meta['source_sha256']=sha256(source).hexdigest()
        self.lib=c.CDLL(str(path.resolve()))
        self.fn=self.lib.restore_ref
        self.fn.argtypes=(c.c_void_p,c.c_uint64)*2
        self.fn.restype=c.c_uint64

    def restore(self,field,scale):
        check(field.shape==(155,75) and np.isfinite(field).all() and scale in (40,2),'shape')
        f=field.T*(scale*155)
        rounded=np.rint(f)
        check(np.max(abs(rounded))<2**30 and np.max(abs(f-rounded))<1e-6,'off lattice')
        packed=np.ascontiguousarray(rounded,dtype='<i8')
        out=np.empty((75,154),dtype='<i8')
        for index in range(75):
            rc=self.fn(packed[index].ctypes.data,1240,out[index].ctypes.data,1232)
            check(rc==0,'reference or range')
        check(np.array_equal(out*155,packed[:,:-1]-packed[:,[-1]]),'native')
        return out.T/scale
