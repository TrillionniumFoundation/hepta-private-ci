"""Local CPU diagnostics. Build checked kernels inside a temporary directory."""
from challenge import HERE,sha,check,Q
import ctypes as ct
from pathlib import Path
import subprocess
import numpy as np


class Compensated:
    def __init__(self,directory):
        out=Path(directory)/'branch.so'
        src=HERE/'compensated.c'
        flags=['-O3','-fPIC','-shared','-std=c11','-march=native','-fno-fast-math',
               '-ffp-contract=off','-fexcess-precision=standard']
        subprocess.run(['cc',*flags,str(src),'-lm','-o',str(out)],check=True)
        self.info=dict(source=sha(src),artifact=sha(out),flags=flags,
                       cc=subprocess.check_output(['cc','--version'],text=True).splitlines()[0])
        self.lib=ct.CDLL(str(out.resolve()))
        self.fn=self.lib.branch
        self.fn.argtypes=(ct.c_size_t,ct.c_size_t)+(ct.c_void_p,)*5+(ct.c_int,)
        self.fn.restype=None

    def apply(self,x,a,w,parent,single,enabled=True):
        n,d=x.shape
        check(a.shape==w.shape==(4,d) and parent.shape==(n,4) and type(enabled) is bool,'frame')
        x,a,w,parent=[np.ascontiguousarray(v,np.float32) for v in (x,a,w,parent)]
        out=np.empty_like(parent)
        fn=self.fn
        xp,ap,wp,yp,op=(v.ctypes.data for v in (x,a,w,parent,out))
        if single:
            for i in range(n):
                fn(1,d,xp+4*d*i,ap,wp,yp+16*i,op+16*i,int(enabled))
        else:
            fn(n,d,xp,ap,wp,yp,op,int(enabled))
        check(np.isfinite(out).all(),'finite')
        return out


class NativeProduct:
    def __init__(self,directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path=Path(directory)/'product.so'
        src=HERE/'product.hepta'
        build=build_core(assemble_program(src.read_bytes()),path,kind='shared',backend='native',
                         foreign_buffer_exports=(('product',160),))
        check(build['ok'] and sha(path)==build['artifact_sha256'],'product HIA')
        self.info={k:build[k] for k in ('core_sha256','artifact_sha256','implementation_sha256')}
        self.info['source']=sha(src)
        self.lib=ct.CDLL(str(path.resolve()))
        self.fn=self.lib.product
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*2
        self.fn.restype=ct.c_uint64

    def invoke(self,blocks):
        check(blocks.ndim==3 and blocks.shape[1:]==(4,5) and blocks.dtype==np.int64,'frames')
        check((blocks[:,:,0]==blocks[:,0:1,0]).all(),'mixed mode')
        blocks=np.ascontiguousarray(blocks,dtype='<i8')
        out=np.empty((len(blocks),4),dtype='<i8')
        x,y=blocks.ctypes.data,out.ctypes.data
        for i in range(len(blocks)):
            status=self.fn(x+i*160,160,y+i*32,32)
            check(status==0,'Q24 rejection')
        return out

    def run(self,x,old,enabled):
        check(type(enabled) is bool and x.shape==(len(old),3,32) and old.dtype==np.int64,
              'frame')
        fields=np.stack([x[:,0,4:8],x[:,1,4:8],x[:,2,24:28]],axis=-1)
        check(np.all((fields>=0)&(fields<=1)),'input domain')
        raw=np.empty((len(x),4,5),np.int64)
        raw[:,:,0]=int(enabled)
        raw[:,:,1:4]=np.rint(fields.astype('d')*Q).astype(np.int64)
        raw[:,:,4]=old
        result=self.invoke(raw)
        prod=(raw[:,:,1]+2*raw[:,:,2]-3*Q//2)*raw[:,:,3]
        expected=old+np.sign(prod)*(abs(prod)//(16*Q)) if enabled else old
        check(np.array_equal(result,expected),'integer result')
        return result
