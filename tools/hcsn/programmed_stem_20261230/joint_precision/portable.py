"""Portable compact packets and a CPU reader that needs no raw checkpoint after decoding."""
from pathlib import Path
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from storage import HERE,Layout,Store,DT,ETA,C,h,encode,restore
from study import Execution


def info(key):
    if key not in ('05','10'):
        raise ValueError('tier')
    return json.loads((HERE/('PRECISION_'+key+'.json')).read_bytes())


def record(st,i,pars,base,child):
    parts=[]
    if not i:
        parts.extend((st.lift.tobytes(),st.read.tobytes()))
    for key in ('drive','time','gate'):
        if key=='gate' or not i:
            parts.extend(encode(x,'f16').tobytes() for x in pars[key])
    parts.append(encode(st.blend.T@base,'f16').tobytes())
    patch=b'' if child is None else encode(st.blend.T@child,'f16').tobytes()
    return b''.join(parts),patch


def pack(work,key):
    st=Store(Path(work),key)
    base,delta=bytearray(),bytearray()
    for i in range(st.g.L):
        part,patch=record(st,i,*st.layer(i))
        base.extend(part)
        delta.extend(patch)
    return bytes(base),bytes(delta)


class Compact:
    def __init__(self,key,packet,overlay=None):
        spec=info(key)['compact']
        if type(packet) is not bytes or len(packet)!=spec['bytes'] or h(packet)!=spec['base']:
            raise ValueError('base packet')
        if overlay is not None and (type(overlay) is not bytes or h(overlay)!=spec['overlay']):
            raise ValueError('overlay packet')
        self.g=g=Layout(key)
        self.offset=0
        def read(kind,shape):
            count=int(np.prod(shape))
            arr=np.frombuffer(packet,kind,count,self.offset).reshape(shape)
            self.offset+=arr.nbytes
            return arr
        self.lift=read(DT,(g.W,32))
        self.reader=read(DT,(C,g.W))
        self.blend=np.ascontiguousarray(self.reader.T*np.float32(ETA))
        def pair(n):
            return read('<f2',(n,g.W)),read('<f2',(n,))
        self.shared=dict(drive=pair(g.N),time=pair(g.N))
        self.blocks=[(pair(128),read('<f2',(C,g.W))) for _ in range(g.L)]
        if self.offset!=len(packet):
            raise ValueError('malformed storage')
        if overlay is not None:
            coeff=np.frombuffer(overlay,'<f2').reshape(C,g.W)
            self.blocks[29]=(self.blocks[29][0],coeff)

    def endpoints(self,mode):
        return self.lift,self.reader,None

    def layer(self,i):
        gate,coeff=self.blocks[i]
        pars={k:tuple(restore(v,'f16') for v in values)
              for k,values in dict(self.shared,gate=gate).items()}
        return pars,self.blend@restore(coeff,'f16')

    def scores(self,ids):
        """Matching-layer projection for the requested event addresses."""
        ix=np.asarray(ids)
        g=self.g
        if (ix.dtype.kind not in 'iu' or ix.ndim!=1 or not 0<len(ix)<=g.W*g.numtypes or
                int(ix.min())<0 or int(ix.max())>=g.W*g.numtypes):
            raise ValueError('address outside format')
        ex=Execution(self,'compact',np.array([0]))
        ex.add(self,'compact')
        for i in np.unique(ix//g.W):
            if i<g.L:
                ex.project(i,*self.layer(i),None)
        return ex.heads['compact']['scores'].reshape(-1,C)[ix]
