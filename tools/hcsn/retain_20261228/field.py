"""0.1B local head, independent bipolar field, plus equal-address direct storage."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import math
import numpy as np

from ..standalone_20261228.hcsn import Model, dct_modes, hash_array, require
from ..identity_20261228.identity import pack, unpack_sparse

COUNT, SOURCES, OFFSET, EMPTY, D, Q = 80, 3, 733, 16, 1024, 1 << 40
BLOCK = 'blocks.0.drive.weight'
NUM = COUNT*SOURCES
ENC = np.array([[1 if a & (1<<j) else -1 for j in range(4)] for a in range(16)] +
               [[0,0,0,0]], dtype='<i8')


def small(a,limit):
    require(type(a) is int and 0<=a<limit,'range')
    return a


def query(k,lexicon):
    return pack([divmod(small(k,COUNT),3)],lexicon,40,'sparse')


def key(code,lexicon):
    require(type(code) is np.ndarray and code.shape==(40,),'40 words')
    seq,_ = unpack_sparse(code,lexicon)
    require(seq is not None and len(seq)==1,'one address required')
    return small(3*seq[0][0]+seq[0][1],COUNT)


def merge(values):
    active = set(values)-{EMPTY}
    if len(active)==1:
        return 'found',int(next(iter(active)))
    return ('conflict' if active else 'empty'),None


def symbols(v):
    require(v.ndim==2 and v.shape[1]==4,'four bipolar lanes')
    blank = (v==0).all(axis=1)
    require((blank|(((v==-6)|(v==2)).all(axis=1))).all(),'not bipolar or empty')
    return np.where(blank,EMPTY,(v==2)@np.array([1,2,4,8])).astype('u1')


class Accumulator:
    def __init__(self,out):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name('accumulate.hepta').read_bytes()
        lib = Path(out)/'accumulate.so'
        meta = build_core(assemble_program(source),lib,backend='native',kind='shared',
                          foreign_buffer_exports=(('accumulate',1<<20),))
        require(meta['ok'] and sha256(lib.read_bytes()).hexdigest()==meta['artifact_sha256'],'HIA build')
        self.meta = {k:meta[k] for k in ('profile','target','core_sha256','implementation_sha256',
                                         'object_sha256','artifact_sha256','artifact_bytes')}
        self.meta['source_sha256'] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(lib.resolve()))
        self.fn = self.lib.accumulate
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*3
        self.fn.restype = ct.c_uint64
        self.calls = 0

    def __call__(self,addr,diff,field):
        for a,shape,limit in [(addr,(D,),1<<30),(diff,(4,),2),(field,(4,D),1<<39)]:
            require(a.shape==shape and a.dtype=='<i8' and a.flags.c_contiguous and
                    ((a>=-limit)&(a<=limit)).all(),'invalid HIA input')
        require(field.flags.writeable and not np.shares_memory(field,addr)
                and not np.shares_memory(field,diff),'buffer layout')
        ref = field + diff[:,None]*addr
        status = self.fn(addr.ctypes.data,addr.nbytes,diff.ctypes.data,diff.nbytes,
                         field.ctypes.data,field.nbytes)
        require(status==0 and np.array_equal(field,ref),'HIA mismatch')
        self.calls += 1


class Stem(Model):
    """Model.decode reads the selected matrix. No side value table is queried."""
    def __init__(self,models,edits):
        super().__init__(models,edits,'0.1B','first')
        self.origin = super().tensor(BLOCK)
        self.selected = self.origin
        self.cached = {k:super(Stem,self).tensor(k) for k in (
            'input_projection.weight','input_projection.bias','blocks.0.drive.bias',
            'blocks.0.time.weight','blocks.0.time.bias')}
        _,self.lexicon = self.decode(np.arange(OFFSET))
        require(self.width==D and hash_array(self.lexicon)==self.lexicon_digest,'retained language field')
        self.parent = hash_array(self.origin)

    def tensor(self,name):
        if name==BLOCK:
            self.used.add(name)
            self.modified.add(name)
            return self.selected
        if name in self.cached:
            self.used.add(name)
            return self.cached[name]
        return super().tensor(name)


class Physical:
    kind = b'Q40DRV01'
    width = 4*D*8+D*D*4

    def __init__(self,model,core):
        self.model,self.core = model,core

    def materialize(self,field):
        # Always rebase on the immutable phrase matrix, never accumulate F32 drift.
        revised = self.model.origin.copy()
        factors = (field.astype(float)/Q).astype('<f4')
        for i in range(4):
            revised[2*i::8] += factors[i]
            revised[2*i+1::8] -= factors[i]
        return field.tobytes()+revised.tobytes()

    def initial(self):
        return self.materialize(np.zeros((4,D),dtype='<i8'))

    def select(self,body):
        require(len(body)==self.width,'physical size')
        self.model.selected = np.frombuffer(body,offset=4*D*8,dtype='<f4').reshape(D,D)

    def read(self,body,slots):
        self.select(body)
        return symbols(self.model.decode(OFFSET+slots)[1])

    def update(self,body,slot,old,new):
        field = np.frombuffer(body,count=4*D,dtype='<i8').reshape(4,D).copy()
        addr = dct_modes(D,[40+OFFSET+slot])[0]
        direction = np.rint(addr*(.4*Q/math.sqrt(.75*D))).astype('<i8')
        self.core(direction,ENC[new]-ENC[old],field)
        return self.materialize(field)


class Table:
    kind = b'TABLE001'
    width = NUM

    def initial(self):
        return bytes([EMPTY])*NUM

    def read(self,body,slots):
        return np.frombuffer(body,dtype='u1')[slots]

    def update(self,body,slot,old,new):
        require(body[slot]==old,'old symbol')
        return body[:slot]+bytes([new])+body[slot+1:]
