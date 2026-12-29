"""HIA sparse gate parity, without labels. Build only the included program."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np
from .identity import N,Q,WIDTHS,require,rows,pack,unpack_sparse,variants
from .predict import inputs,physical,Model


class Gate:
    def __init__(self,work):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source = Path(__file__).with_name('q24_identity.hepta').read_bytes()
        out = work/'gate.so'
        b = build_core(assemble_program(source),out,backend='native',kind='shared',
                       foreign_buffer_exports=(('q24_identity',1<<20),))
        require(b['ok'] and sha256(out.read_bytes()).hexdigest()==b['artifact_sha256'],'build')
        self.report = {k:b[k] for k in ('profile','target','core_sha256','implementation_sha256',
                                         'object_sha256','artifact_sha256','artifact_bytes')}
        self.report['source_sha256'] = sha256(source).hexdigest()
        self.lib = ct.CDLL(str(out.resolve()))
        self.fn = self.lib.q24_identity
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*3
        self.fn.restype = ct.c_uint64

    @staticmethod
    def table(weights,meta):
        positive,weak = meta
        grid = np.zeros((N,4,3),dtype='<i8')
        grid[:,:,0] = weights*Q
        grid[:,:,1] = weak
        for i in range(N):
            for c in range(4):
                if weights[i,c]>0:
                    grid[i,c,2] = sum(1<<(j-1) for j in positive[i][c])
        return grid

    def invoke(self,code,table,weights):
        seq,raw = unpack_sparse(code,weights)
        if seq is None:
            return None,raw
        require(code.flags.c_contiguous and table.flags.c_contiguous
                and table.shape==(N,4,3) and table.dtype==np.dtype('<i8'),'HIA buffer')
        y = np.full((len(code)-12,4),-1,dtype='<i8')
        err = self.fn(code.ctypes.data,code.nbytes,table.ctypes.data,table.nbytes,
                      y.ctypes.data,y.nbytes)
        require(err==0 and (y[len(seq):]==-1).all(),'HIA gate')
        a = np.zeros_like(raw)
        actual = y[:len(seq)].astype('<f4')/np.float32(Q)
        for (_,t),v in zip(seq,actual,strict=True):
            a[t] += v
        return actual,a


def check(gate,size,patterns,models,edits):
    events,words,writes = inputs(patterns,edits)
    m = Model(models,edits,size,'first')
    weights,meta = physical(m,words,writes)
    table = gate.table(weights,meta)
    report = {}
    for width in WIDTHS:
        active,skip,n,routed = 0,0,0,0
        for seq in events:
            code = pack(seq,weights,width,'sparse')
            values,a = gate.invoke(code,table,weights)
            raw,reference,_,_ = variants(code,weights,meta)
            require(np.array_equal(a,reference),'HIA evidence mismatch')
            if values is None:
                skip += 1
                continue
            require(np.array_equal(values,rows(seq,weights,meta)),'HIA contribution mismatch')
            active += 1
            n += values.size
            routed += int(not np.array_equal(a,raw))
        support = [tuple(divmod(k,3) for k in range(width-12)),
                   tuple(divmod(k,3) for k in range(width-11)),((N-1,2),)]
        for j,seq in enumerate(support):
            code = pack(seq,weights,width,'sparse')
            values,a = gate.invoke(code,table,weights)
            require((values is None)==(j==1) and np.array_equal(a,variants(code,weights,meta)[1]),
                    'HIA edge cases')
        report[width] = dict(invocations=active,overflow=skip,contributions=n,
                             changed_evidence_patterns=routed,edge_cases=len(support))
    return dict(**m.identity,widths=report,table_bytes=table.nbytes,
                table_sha256=sha256(table.tobytes()).hexdigest())


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('patterns','models','edits'):
        p.add_argument(k,type=Path)
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as work:
        gate = Gate(Path(work))
        data = [check(gate,s,args.patterns,args.models,args.edits) for s in ('0.1B','0.5B','1B')]
        print(json.dumps(dict(build=gate.report,models=data),indent=2,sort_keys=True))
