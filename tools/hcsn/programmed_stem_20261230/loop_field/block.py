"""Materialize direct weights once. One forward step is exactly eight CSR/ReLU layers."""
from hashlib import sha256
import numpy as np
import os
if os.environ.get('LOOP_FIELD_BACKEND') in ('numpy','c'):
    from .portable import csr_matrix
else:
    from scipy.sparse import csr_matrix
from .weights import load


def materialize(spec):
    offsets, width = {}, 0
    for name, size in spec['inputs'].items():
        offsets[name] = slice(width, width+size)
        width += size
    initial_width = width
    matrices = []
    for layer in spec['layers']:
        data, rows, cols = [], [], []
        pos = 0
        for target, (size, incoming) in layer.items():
            offsets[target] = slice(width+pos, width+pos+size)
            for source, value in incoming.items():
                group = offsets[source]
                n = group.stop-group.start
                if group.stop > width or not (n == size or n == 1 or size == 1):
                    raise ValueError('non-causal layer or mismatched dimensions')
                if value == 0:
                    continue
                for j in range(max(n, size)):
                    coeff = j if value == 'index' else -j if value == '-index' else value
                    if coeff:
                        rows.append(pos+(0 if size == 1 else j))
                        cols.append(group.start+(0 if n == 1 else j))
                        data.append(coeff)
            pos += size
        m = csr_matrix((data, (rows,cols)), shape=(pos,width), dtype=np.int64)
        m.sort_indices()
        matrices.append(m)
        width += pos
    return offsets, matrices, initial_width, width


class Block:
    """Fixed-width residual circuit, including all gathers, comparisons and stores."""
    def __init__(self, variant='loop'):
        self.spec = load(variant)
        self.index, self.matrices, self.abi, self.width = materialize(self.spec)
        self.state = self.index['one'].start
        self.dynamic = self.abi - (self.state+1)
        if self.matrices[-1].shape[0] != self.state:
            raise ValueError('state mismatch')

    def info(self):
        h = sha256()
        for layer in self.matrices:
            for arr in (layer.shape, layer.indptr, layer.indices, layer.data):
                h.update(np.asarray(arr,dtype='<i8').tobytes())
        return dict(csr_digest=h.hexdigest(), layers=len(self.matrices), state=self.state,
                    workspace=self.width, controls=self.dynamic,
                    nnz=sum(m.nnz for m in self.matrices),
                    max_abs_weight=max(int(np.abs(m.data).max()) for m in self.matrices),
                    layer_shapes=[list(m.shape) for m in self.matrices],
                    bytes_csr=sum(m.indptr.nbytes+m.indices.nbytes+m.data.nbytes for m in self.matrices))

    def run(self, lengths, control, *, recurrent=True, trace=False):
        """Batched time-major control. Only the public input schedule is external."""
        batch = len(lengths)
        if control.dtype != np.int64 or control.shape[1:] != (self.dynamic,batch):
            raise ValueError('bad tape ABI')
        bank = np.zeros((self.width,batch), dtype=np.int64)
        bank[self.index['one']] = 1
        bank[self.index['score'].start] = 1
        bank[self.index['cursor']] = lengths
        output = np.empty((len(control),batch), dtype=np.int64)
        aux = [] if trace else None
        for step, event in enumerate(control):
            bank[self.state+1:self.abi] = event
            for matrix in self.matrices:
                n, base = matrix.shape
                y = bank[base:base+n]
                y[:] = matrix @ bank[:base]
                np.maximum(y,0,out=y)
            result = bank[-self.state:]
            output[step] = result[-1]
            if trace:
                aux.append(result.copy())
            if recurrent:
                bank[:self.state] = result
        return output, bank[:self.state].copy(), aux
