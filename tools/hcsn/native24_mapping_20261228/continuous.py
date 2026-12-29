"""Research-only continuous readout with binary32 arithmetic in HIA, no artifact authority."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import tempfile

import numpy as np
from .measure import inputs

EXTENT = 1 << 20


def program():
    here = Path(__file__).resolve().parent
    editor = (here.parent/'internal_edit_20261228'/'binary32_edit.hepta').read_bytes()
    add = editor[editor.index(b'fn add32('):editor.index(b'fn binary32_edit(')]
    code = (here/'continuous.hepta').read_bytes()
    header,body = code.split(b'\n',1)
    return header+b'\n'+add+body


def packed(rows):
    if rows.ndim!=2 or rows.shape[1]!=5 or len(rows)<1 or rows.dtype!='<f4':
        raise ValueError('requires F32 rows [mem factor, learn factor, bias, mem, learn]')
    m = np.abs(rows)
    if not ((m==0)|((m>=2.**-30)&(m<=4))).all():
        raise ValueError('binary32 working range')
    return rows.view('<u4').astype('<u8',order='C')


def reference(rows):
    a,b,c,x,y = rows.T
    left,right = a*x,b*y
    partial = left+right
    raw = partial+c
    return np.column_stack((left,right,partial,raw,np.where(raw<=0.,np.float32(0),np.minimum(raw,1.))))


class Readout:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path = Path(tmp)/'continuous.so'
        src = program()
        result = build_core(assemble_program(src),path,backend='native',kind='shared',
                            foreign_buffer_exports=(('continuous',EXTENT),))
        if not result['ok'] or result['artifact_sha256']!=sha256(path.read_bytes()).hexdigest():
            raise ValueError('build failure')
        self.build = {k:result[k] for k in ('profile','target','core_sha256','artifact_sha256',
                      'implementation_sha256','artifact_bytes','machine_text_bytes','exports')}
        self.build['source_sha256'] = sha256(src).hexdigest()
        self.lib = ct.CDLL(str(path.resolve()))
        self.fn = self.lib.continuous
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.fn.restype = ct.c_uint64

    def run(self,rows):
        data = packed(rows)
        answers = np.full_like(data,2**63)
        chunk = EXTENT//40
        for i in range(0,len(data),chunk):
            x,y = data[i:i+chunk],answers[i:i+chunk]
            if self.fn(x.ctypes.data,x.nbytes,y.ctypes.data,y.nbytes):
                raise ArithmeticError('core status')
        if (answers>=2**32).any():
            raise ArithmeticError('missing or invalid u32 result')
        return answers.astype('<u4').view('<f4')


def stress():
    rng = np.random.default_rng(20261229)
    a = rng.integers(97<<23,129<<23,(200000,5),dtype='<u4')
    a |= rng.integers(0,2,a.shape,dtype='<u4')<<31
    a = a.view('<f4')
    a[:50000,1] = -a[:50000,0]
    a[:50000,4] = a[:50000,3]
    a[:25000,2] = -0.
    a[50000:75000,2] = -(a[50000:75000,0]*a[50000:75000,3]+a[50000:75000,1]*a[50000:75000,4])
    c = a[:,2]
    c[(np.abs(c)<2.**-30)|(np.abs(c)>4)] = 0.
    e = 2.**-30
    edge = np.array([[1,1,0,1,2.**-24],[1.,1.,-1.,1.,2.**-24],
                     [1.+2.**-23,1.,0.,1.,2.**-24],[0.,0.,-0.,-1.,-1.],
                     [e,-e,e,e,-e],[4.,4.,4.,4.,4.],[4.,-4.,-4.,-4.,4.],
                     [1.5,1.5,0.,1+2.**-23,1+3.*2.**-23]],dtype='<f4')
    return np.vstack((a,edge))


def compare(core,rows):
    actual = core.run(rows)
    saved = reference(rows)
    bad = (actual.view('<u4')!=saved.view('<u4'))
    if bad.any():
        i,j = np.argwhere(bad)[0]
        raise ArithmeticError((i,j,rows[i],actual[i],saved[i]))
    return actual,dict(rows=len(rows),words=actual.size,
                       sha256=sha256(actual.tobytes()).hexdigest(),mismatches=int(bad.sum()))


def verify(source,receipts):
    index,theta,x,y = inputs(source,receipts)
    rows = np.column_stack((theta[:,[1,2,0]],x)).astype('<f4')
    with tempfile.TemporaryDirectory() as tmp:
        core = Readout(tmp)
        _,checks = compare(core,stress())
        actual,main = compare(core,rows)
        if not np.array_equal(actual[:,-1],y):
            raise ArithmeticError('published value')
        return dict(build=core.build,designed=checks,panels=main,
                    published_values=len(y),output_sha256=sha256(actual[:,-1].tobytes()).hexdigest(),
                    sections=[s['count'] for s in index])


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('receipts',type=Path)
    a = p.parse_args()
    print(json.dumps(verify(a.source,a.receipts),indent=2,allow_nan=False))
