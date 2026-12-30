"""Small edit window over a physically immutable 0.1B snapshot.

Ordered F32 storage is preserved. The versioned block identifier is independent
of the old flat hash; verification against the old hash requires a separate pass.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from struct import pack
from types import MappingProxyType
from time import monotonic_ns
import numpy as np

if __package__:
    from . import order_editor as o
else:
    from tools.hcsn.grounded_stem_20261230 import order_editor as o

OUT = o.f.OUT
FORMAT = "hepta.plastic.block.v1"
PREFIX = FORMAT.encode() + b"\x00"
SHAPE = (o.CONTEXTS, o.K)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def wire(x):
    return json.dumps(x, sort_keys=True, separators=(",",":"), allow_nan=False).encode()


def immutable(array):
    """Separate the data from all writable aliases and from external files."""
    return np.frombuffer(array.tobytes(order="C"),dtype=array.dtype).reshape(array.shape)


def bytes_of(array):
    return memoryview(array).cast("B")


def descriptor(array):
    return (array.dtype.str, array.shape, array.strides, array.nbytes)


def valid_table(t):
    require(isinstance(t,np.ndarray) and t.dtype == np.dtype("<i8") and t.shape == SHAPE,
            "only a 4 by 8 int64 policy may be proposed")
    require(t.min() >= 0 and t.max() <= o.LIMIT,"policy exceeds the frozen range")


def windows(matrix):
    """Eight disjoint intervals in the row-major 1024 by 1024 target tensor."""
    require(matrix.dtype.str=="<f4" and matrix.flags.c_contiguous and matrix.shape==(1024,1024),
            "wrong physical output layout")
    rows = range(*o.DST.indices(matrix.shape[0]))
    cols = range(*o.SRC.indices(matrix.shape[1]))
    require(len(rows)==8 and len(cols)==4 and rows.step==cols.step==1,"edit shape changed")
    width = 4*len(cols)
    return tuple((r*matrix.strides[0]+4*cols.start,width) for r in rows)


def block_hash(kind, offset, raw):
    h = sha256(PREFIX+kind+pack(">QQ",offset,len(raw)))
    h.update(raw)
    return h.digest()


def root(static, positions, rows):
    h = sha256(PREFIX+b"snapshot"+bytes.fromhex(static))
    for offset, data in zip(positions,rows,strict=True):
        require(len(data)==16,"partial row")
        h.update(block_hash(b"policy",offset,data))
    return h.hexdigest()


@dataclass(frozen=True)
class Snapshot:
    w: object
    config: object
    x: np.ndarray
    initial: np.ndarray
    factor: float

    @property
    def table(self):
        return self.w[OUT][o.DST,o.SRC].T

    def read(self):
        # Original, unshortened four-context 24-layer computation.
        return o.Controller.read(self)


class Mother:
    """Read-only weights with no resident writeable tensor, materialized per edit."""
    def __init__(self,controller):
        self.program = controller.m.f.program
        self.config = controller.config
        require((self.config.width,self.config.layers)==(1024,24),"unexpected trunk")
        self.x = immutable(controller.x)
        self.initial = immutable(controller.initial)
        self.factor = controller.factor
        model = {}
        layout = []
        self.constant = []
        self.protected = []
        total = 0
        for spec in self.program.specs:
            name = spec.name
            src = controller.w[name]
            require(src.dtype.str=="<f4" and src.shape==spec.shape and src.flags.c_contiguous,
                    "source tensor layout")
            arr = immutable(src)
            model[name] = arr
            data = bytes_of(arr)
            spans = []
            if name == OUT:
                self.target_layout = descriptor(arr)
                self.ranges = windows(arr)
                self.positions = tuple(total+i for i,_ in self.ranges)
                lo = 0
                for off,width in self.ranges + ((arr.nbytes,0),):
                    fixed = data[lo:off]
                    digest = block_hash(b"fixed",total+lo,fixed)
                    spans.append([lo,len(fixed),digest.hex()])
                    self.protected.append((lo,off,total+lo,digest))
                    if width:
                        spans.append([off,width,None])
                    lo = off+width
            else:
                self.constant.append((name,arr,descriptor(arr)))
                spans = [[0,arr.nbytes,block_hash(b"fixed",total,data).hex()]]
            layout.append([name,arr.dtype.str,list(arr.shape),total,spans])
            total += len(data)
        require(len(model)==len(controller.w)==len(layout) and total==403296368,"incomplete mother")
        self.constant = tuple(self.constant)
        self.protected = tuple(self.protected)
        self.nbytes = total
        self.static = sha256(PREFIX+b"static"+wire(layout)).hexdigest()
        self.w = MappingProxyType(model)
        self.base = self._view(model[OUT])
        require(not self.base.table.any() and self.flat(self.base)==controller.digest,"wrong zero parent")
        self.empty = self.check(self.base,np.zeros(SHAPE,dtype="<i8"))

    def _view(self,target):
        return Snapshot(MappingProxyType({**self.w,OUT:target}),
                        self.config,self.x,self.initial,self.factor)

    def flat(self,state):
        """Original unmodified flat ordered-F32 SHA256. Always reads the full model."""
        return o.f.a.digest(state.w,self.program)

    def check(self,state,expected):
        valid_table(expected)
        require(state.config is self.config and state.x is self.x and
                state.initial is self.initial and state.factor==self.factor,"wrong readout")
        require(len(state.w)==len(self.w),"tensor count")
        for name,array,layout in self.constant:
            require(state.w.get(name) is array and not array.flags.writeable
                    and descriptor(array)==layout,"unrecognized parent tensor")
        dst = state.w[OUT]
        require(descriptor(dst)==self.target_layout and not dst.flags.writeable,"target layout")
        buf = bytes_of(dst)
        for lo,hi,offset,digest in self.protected:
            require(block_hash(b"fixed",offset,buf[lo:hi])==digest,"outside permitted block")
        cells = [buf[off:off+width] for off,width in self.ranges]
        require(b"".join(cells)==expected.T.astype("<f4").tobytes(),"stale physical table")
        return root(self.static,self.positions,cells)

    def commit(self,proposal,times=None):
        """Construct a new snapshot. Publish only after the caller checks its seal."""
        start = monotonic_ns()
        valid_table(proposal)
        # This 8x4 F32 staging array is the entire mutable weight payload.
        patch = np.array(proposal.T,dtype="<f4",order="C",copy=True)
        require(patch.nbytes==128,"wrong patch size")
        src = bytes_of(self.w[OUT])
        chunks = []
        for i,(lo,hi,_,_) in enumerate(self.protected):
            chunks.append(src[lo:hi])
            if i < len(patch):
                chunks.append(bytes_of(patch[i]))
        payload = b"".join(chunks)
        require(len(payload)==self.w[OUT].nbytes,"materialization length")
        matrix = np.frombuffer(payload,dtype="<f4").reshape(self.w[OUT].shape)
        state = self._view(matrix)
        mid = monotonic_ns()
        out,err = state.read()
        end = monotonic_ns()
        require(np.array_equal(out,proposal),"physical proposal mismatch")
        if times is not None:
            times["materialize"] += mid-start
            times["forward"] += end-mid
        return state,out,err

    def transact(self,current,expect,seal,proposal):
        """Checked copy-on-write operation for standalone use."""
        require(self.check(current,expect)==seal,"stale parent identifier")
        new,out,err = self.commit(proposal)
        return new,self.check(new,proposal),out,err


def rejection_cases(mother,state,t,seal):
    """Use isolated damaged copies only. No changes to any source file or array."""
    from dataclasses import replace
    tests = []
    def reject(label, fn):
        try:
            fn()
        except (ValueError,TypeError):
            tests.append(label)
            return
        raise AssertionError("negative accepted: "+label)

    key = mother.constant[0][0]
    reject("immutable_parent_data",lambda:state.w[key].setflags(write=True))
    reject("immutable_output_row",lambda:state.table.setflags(write=True))
    def replace_binding():
        state.w[key] = state.w[key]
    reject("immutable_mapping",replace_binding)
    reject("bad_parent_id",lambda:mother.transact(state,t,"0"*64,t))
    reject("wrong_shape",lambda:mother.transact(state,t,seal,np.zeros((8,4),dtype="<i8")))
    reject("outside_range",lambda:mother.transact(state,t,seal,t*0+o.LIMIT+1))
    def check_copy(name,offset):
        payload = bytearray(bytes_of(state.w[name]))
        payload[offset] ^= 1
        data = np.frombuffer(bytes(payload),dtype="<f4").reshape(state.w[name].shape)
        w = MappingProxyType({**state.w,name:data})
        return mother.check(replace(state,w=w),t)
    reject("substituted_parent_tensor",lambda:check_copy(key,0))
    reject("unapproved_inside_change",lambda:check_copy(OUT,mother.ranges[0][0]))
    for i,(lo,hi,_,_) in enumerate(mother.protected):
        require(lo<hi,"empty protected region")
        reject("outside_region_"+str(i),lambda:check_copy(OUT,hi-1))
    require(mother.check(state,t)==seal,"negative control leaked")
    return tests
