"""Optional local CSR for the fixed circuit, without SciPy. No decoder operations."""
import ctypes
from functools import lru_cache
import os
from pathlib import Path
import subprocess
import tempfile
import numpy as np


@lru_cache(maxsize=1)
def native():
    # Explicit opt-in only. Keep all compiler scratch and output next to the source.
    base = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        target = Path(tmp)/'csr.so'
        subprocess.run(['cc','-std=c99','-O3','-fPIC','-shared',str(base/'csr.c'),
                        '-o',str(target)],check=True,cwd=base,env=dict(os.environ,TMPDIR=tmp))
        library = ctypes.CDLL(str(target))
        multiply = library.loop_field_matmul
        i32 = np.ctypeslib.ndpointer(dtype=np.int32,ndim=1,flags='C_CONTIGUOUS')
        i64 = np.ctypeslib.ndpointer(dtype=np.int64,ndim=1,flags='C_CONTIGUOUS')
        matrix = np.ctypeslib.ndpointer(dtype=np.int64,ndim=2,flags='C_CONTIGUOUS')
        multiply.argtypes = [ctypes.c_int,ctypes.c_int,i32,i32,i64,matrix,matrix]
        multiply.restype = None
        return multiply


class csr_matrix:
    """Small fixed-format CSR subset for the generated matrices."""
    def __init__(self, values, shape, dtype=np.int64):
        data, (i,j) = values
        self.shape = tuple(shape)
        r,c = self.shape
        if not (0 < r < 2**31 and 0 < c < 2**31 and len(data) == len(i) == len(j) < 2**31
                and dtype == np.int64):
            raise ValueError('dimensions')
        i,j = np.asarray(i,dtype=np.int64),np.asarray(j,dtype=np.int64)
        if np.any(i<0) or np.any(i>=r) or np.any(j<0) or np.any(j>=c):
            raise ValueError('coefficient outside declared matrix')
        keys = i*c+j
        order = np.argsort(keys)
        keys,first = np.unique(keys[order],return_index=True)
        combined = np.add.reduceat(np.asarray(data,dtype=np.int64)[order],first)
        keys,self.data = keys[combined!=0],combined[combined!=0]
        rows = keys//c
        self.indices = (keys%c).astype(np.int32)
        self.indptr = np.zeros(r+1,dtype=np.int32)
        self.indptr[1:] = np.cumsum(np.bincount(rows,minlength=r))
        self.indptr.flags.writeable = self.indices.flags.writeable = False
        self.nnz = len(self.data)

    def sort_indices(self):
        # Sorted in the constructor.
        return None

    def tocsr(self):
        return self

    def _rows(self):
        return np.repeat(np.arange(self.shape[0]),np.diff(self.indptr))

    def _locate(self, pair):
        i,j = pair
        lo,hi = self.indptr[i:i+2]
        local = self.indices[lo:hi]
        k = np.searchsorted(local,j)
        return lo+k if k < len(local) and local[k] == j else None

    def __setitem__(self,pair,value):
        k = self._locate(pair)
        if k is None or not value:
            raise ValueError('only existing nonzero edges are editable')
        self.data[k] = value

    def __getitem__(self,item):
        if not isinstance(item,tuple):
            item = (item,slice(None))
        if all(isinstance(q,(int,np.integer)) for q in item):
            k = self._locate(item)
            return self.data[k] if k is not None else 0
        mapped,shape = [],[]
        for size,ids,selector in zip(self.shape,(self._rows(),self.indices),item):
            selected = np.arange(size)[selector]
            target = np.full(size,-1,dtype=np.int64)
            target[selected] = np.arange(len(selected))
            shape.append(len(selected))
            mapped.append(target[ids])
        rows,cols = mapped
        keep = (rows>=0) & (cols>=0)
        return csr_matrix((self.data[keep],(rows[keep],cols[keep])),shape)

    def __sub__(self,other):
        if self.shape != other.shape:
            raise ValueError('shape')
        rows = np.concatenate((self._rows(),other._rows()))
        cols = np.concatenate((self.indices,other.indices))
        values = np.concatenate((self.data,-other.data))
        return csr_matrix((values,(rows,cols)),self.shape)

    def __matmul__(self,x):
        if (x.dtype != np.int64 or x.ndim!=2 or x.shape[0]!=self.shape[1] or
                not x.flags.c_contiguous or not 0 < x.shape[1] < 2**31):
            raise ValueError('wrong right operand')
        y = np.zeros((self.shape[0],x.shape[1]),dtype=np.int64)
        if os.environ.get('LOOP_FIELD_BACKEND') == 'c':
            native()(self.shape[0],x.shape[1],self.indptr,self.indices,self.data,x,y)
        else:
            keep = np.flatnonzero(np.diff(self.indptr))
            products = self.data[:,None] * x[self.indices]
            y[keep] = np.add.reduceat(products,self.indptr[keep],axis=0)
        return y
