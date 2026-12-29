"""A protected extra input for a specific authored relation, additive readout only."""
from pathlib import Path
import argparse
import ctypes as C
import json
import tempfile
import struct
import numpy as np
from tensor import HERE,NAME,encode,sha,check,verified_model
from design import holdout,probes,ROW,RATE
from program import episodes
Q=1<<24
SOURCE='1e69faf2409fcc3fa67adbc70d80b62f91c3386f5f7d7fbf824d79842b172d80'


class Native:
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        data=(HERE/'opposition.hepta').read_bytes()
        check(sha(data)==SOURCE,'source')
        with tempfile.TemporaryDirectory() as tmp:
            lib=Path(tmp)/'kernel.so'
            built=build_core(assemble_program(data),lib,kind='shared',backend='native',
                             foreign_buffer_exports=(('opposition',16),))
            check(built['ok'] and sha(lib.read_bytes())==built['artifact_sha256'],'build')
            self.h=sha(lib.read_bytes())
            self.f=C.CDLL(str(lib)).opposition
        self.f.argtypes=(C.c_void_p,C.c_uint64)*2
        self.f.restype=C.c_uint64

    def raw(self,b,n):
        dest=C.create_string_buffer(b'?'*n,n)
        rc=self.f(b,len(b),dest,n)
        return rc,dest.raw

    def pair(self,x,y):
        rc,v=self.raw(struct.pack('<QQ',int(x)+Q,int(y)+Q),8)
        check(rc==0,'bad coordinate')
        product=struct.unpack('<Q',v)[0]
        check(product==max(0,-int(x)*int(y)),'wrong sign or product')
        return product/(Q*Q)


def head(model):
    port=np.zeros((28,1),'<f4')
    port[ROW,0]=RATE
    return np.hstack((model.head,port))


def load(size,raw):
    m=verified_model(size)
    check(raw==encode(head(m)),'unregistered head')
    return m,np.frombuffer(raw,dtype='<f4',offset=8+struct.unpack_from('<Q',raw)[0]).reshape(28,m.d+2)


def oppose(v,peer,engine=None):
    check(np.max(abs(v))<=1 and np.max(abs(peer))<=1,'domain')
    a=np.rint(v.astype('d')*Q).astype('i8')
    b=np.rint(peer.astype('d')*Q).astype('i8')
    if engine is None:
        return np.maximum(-a*b,0).astype('f')/(Q*Q*1.)
    return np.array([engine.pair(i,j) for i,j in zip(a.flat,b.flat,strict=True)],'f').reshape(a.shape)


def forward(model,rows,x,engine=None):
    check(np.array_equal(model.head,rows[:,:-1]),'identity')
    h,_=model.run(x)
    old=model.predict(h)
    e=oppose(x[:,:,0],x[:,:,8],engine).astype('f')
    # Separate accumulation preserves every other head's exact reduction order.
    change=e[:,:,None]*rows[:,-1]
    result=old.copy()
    result[:,:,6,0]+=change[:,:,ROW]
    return old,result,change


def check_native(engine):
    count=0
    for i in [-Q,-1,0,1,Q]:
        for j in [-Q,-1,0,1,Q]:
            engine.pair(i,j)
            count+=1
    for data,n in [(bytes(15),8),(bytes(17),8),(bytes(16),7),(bytes(16),9),
                   (struct.pack('<QQ',2*Q+1,Q),8),(struct.pack('<QQ',Q,2**64-1),8)]:
        rc,body=engine.raw(data,n)
        check(rc!=0 and body==b'?'*n,'non-atomic rejection')
    return count


def test(size,out,engine):
    m=verified_model(size)
    raw=encode(head(m))
    out.mkdir(exist_ok=False)
    path=out/'learn.safetensors'
    with path.open('xb') as f:f.write(raw)
    m,rows=load(size,path.read_bytes())
    tests={}
    for name,x in [('anchors',probes()),('known',holdout()),('fresh',episodes(7713401,64,16))]:
        orig,got,field=forward(m,rows,x,engine)
        ref=RATE*np.maximum(0,-x[:,:,0].astype('d')*x[:,:,8])
        diff=got.astype('d')-orig
        actual=diff[:,:,6,0].copy()
        diff[:,:,6,0]=0
        check(not np.any(diff),'cross-head')
        check(np.array_equal(field[:,:,ROW],(RATE*oppose(x[:,:,0],x[:,:,8])).astype('f')),'portable')
        check(not np.any(actual[ref==0]),'inactive')
        err=abs(actual-ref)
        check(err.max()<1e-6,'readout error')
        tests[name]=dict(n=ref.size,active=int((ref>0).sum()),max=float(err.max()),
                         mae=float(err.mean()),cross_head_changes=0)
    r=dict(size=size,shape=list(rows.shape),sha256=sha(raw),base=sha(encode(m.head)),tests=tests,
           source=SOURCE,artifact=engine.h,executed_actions=0,authority='DENY_ALL')
    with (out/'port.json').open('x') as f:json.dump(r,f,indent=2)
    print(r)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=['0.1B','0.5B','1B'])
    p.add_argument('out',type=Path)
    a=p.parse_args()
    native=Native()
    check_native(native)
    test(a.size,a.out,native)
