"""One common supervised controller, four matched physical proposals."""
from pathlib import Path
import ctypes as C
import os
import subprocess
from energy import (ARMS,HERE,check,sha,np,cap,blend,Q,HIA,Increment,clamp,SCALE)
from independent import FLAGS

PACK=HERE.parent/'learn_weight_hia_20261229'/'pack.hepta'
PACK_HASH='704e2b616bff4ee2703ec7559ef4257d5e60fed185f4386038ecd453cd8720e8'
RATE=np.array([.5,.125])[:,None]


class Writer:
    def __init__(self,repo,directory):
        from tools.hcsn.analytic_q42_20261229.evaluate import build
        check(sha(PACK.read_bytes())==PACK_HASH,'weight converter')
        self.hia=HIA(repo,directory)
        self.owner,self.artifact=build(PACK,directory/'pack.so')
        self.packer=self.owner.pack_weight
        self.packer.argtypes=[C.c_uint64]*4
        self.packer.restype=C.c_uint64
        so=directory/'loop.so'
        subprocess.run(['g++',*FLAGS,'-fPIC','-shared',str(HERE/'words.cpp'),'-o',str(so)],check=True)
        self.library=C.CDLL(str(so))
        self.pack=self.library.batch
        self.pack.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_int]
        self.pack.restype=C.c_int
        self.verify=self.library.verify
        self.verify.argtypes=[C.c_void_p]*3
        self.verify.restype=C.c_double
        self.path=directory/'current.f32'

    def write(self,desired):
        check(desired.shape==(4,3,1025) and abs(desired).max()<=1.,'word support')
        scaled=np.ascontiguousarray(np.rint(desired*SCALE),dtype='<i8')
        f32=np.empty(desired.shape,dtype='<f4')
        check(self.pack(self.packer,scaled.ctypes.data,f32.ctypes.data,scaled.size)==0,'HIA packing')
        with self.path.open('wb') as f:
            check(f.write(f32.tobytes())==f32.nbytes,'PRED')
            f.flush()
            os.fsync(f.fileno())
        recovered=np.fromfile(self.path,dtype='<f4').reshape(f32.shape)
        check(recovered.tobytes()==f32.tobytes(),'disk readback')
        return recovered,scaled

    def check_output(self,H,W,values):
        check(all(a.flags.c_contiguous and a.dtype==np.dtype('<f4') for a in (H,W,values)),'buffers')
        check(H.shape==(4,3,1024) and W.shape==(4,3,1025) and values.shape==(3,5),'layout')
        peak=self.verify(H.ctypes.data,W.ctypes.data,values.ctypes.data)
        check(0<=peak<1e-5,'dot product')
        return peak


def read(H,W):
    return np.sum(H*W[...,:-1],axis=-1,dtype='<f4')+W[...,-1]


def outputs(H,W):
    return np.ascontiguousarray(np.column_stack([read(H,W).T,read(H[2],W[3])]))


def basis(model,dct):
    U=model.tensor('input_projection.weight')[:,4:16].astype(float)
    B=np.column_stack((U/4.,dct(1024,range(32,56)).T))
    gap=float(np.max(abs(B.T@B-np.eye(36))))
    check(gap<1e-6,'basis')
    return np.ascontiguousarray(B),gap


class Control:
    def __init__(self,dct):
        self.encoder=dct(32,range(1,5)).T
        self.neutral=np.r_[np.zeros(16),np.ones(16)]
        self.state=np.zeros((3,2,4))
        self.older=np.zeros_like(self.state)
        self.frames=np.zeros((2,4))
        self.A=np.tile(4*np.eye(16),(3,1,1))
        self.v=np.zeros((3,16))
        self.branches=[Increment() for _ in ARMS]
        self.cost=np.zeros((3,4,5))
        self.next=0
        self.pending=None

    def start(self,j,r,frames,b,q,B):
        check(self.next==j and self.pending is None,'prior')
        self.older+=RATE*(r[:,None]-self.older)
        for v in frames:self.frames+=RATE*(v-self.frames)
        m=np.column_stack((self.older.reshape(3,8),np.tile(self.frames.reshape(1,8),(3,1))))
        cheap=np.empty((3,3))
        for i,s in enumerate([slice(0,8),slice(8,None),slice(None)]):
            u=np.linalg.solve(self.A[:,s,s],self.v[:,s,None])[...,0]
            beta=cap(u)
            cheap[:,i]=b+blend(beta,m[:,s])
        coefficients=[branch.estimate(self.A,u) for branch in self.branches]
        desired=np.empty((4,3,1025))
        for k,(P,g,a) in enumerate(coefficients):
            v=g*a[:,None]
            rest=beta-(P@v[...,None])[...,0]
            c=np.column_stack((q.astype(float)/(2*Q),v,rest))
            desired[k,:,:-1]=(c@B.T)/4.
            desired[k,:,-1]=.5
        self.pending=(b,m,cheap,coefficients)
        return desired

    def adapt(self,batch,raw,x,B):
        check(self.pending is not None and len(self.pending)==4,'start')
        b,m,cheap,coefficients=self.pending
        low=(batch.astype(float)-self.neutral)@self.encoder
        for r in low.transpose(1,0,2):self.state+=RATE*(r[:,None]-self.state)
        z=np.vstack((self.state.reshape(1,3,8),raw.astype(float)@B[:,12:20]/4.))
        f=z/np.sqrt(1e-8+np.sum(z*z,axis=2,keepdims=True))
        initial=np.concatenate([np.zeros((1,3,1024)),raw.astype(float)])
        H=np.empty_like(initial,dtype='<f4')
        delta=np.empty((3,4))
        alpha=np.empty((3,4))
        for k,(P,g,a) in enumerate(coefficients):
            h=initial[k]
            value=np.column_stack((2*x-1,f[k],m))
            H[k]=h-(h@B)@B.T+4*(value@B.T)
            delta[:,k]=blend(g,f[k]-(m[:,None]@P)[:,0])
            alpha[:,k]=a
        nominal=cheap[:,2:3]+alpha*delta
        self.pending=(b,m,cheap[:,2],f,delta)
        return H,nominal,cheap,m,f,delta,alpha

    def mix(self,a,cheap,physical):
        check(self.pending is not None and len(self.pending)==5,'missing readout')
        values=np.empty_like(self.cost)
        values[:,:,:4]=np.column_stack([a,clamp(cheap)])[:,None]
        values[:,:,4]=clamp(physical[:,:4])
        post=np.exp(-.5*(self.cost-self.cost.min(axis=-1,keepdims=True)))
        w=post/post.sum(axis=-1,keepdims=True)
        self.pending=(*self.pending,values)
        return blend(w,values)

    def close(self,j,y,mask):
        check(self.next==j and self.pending is not None and len(self.pending)==6,'settlement')
        b,m,M,features,delta,values=self.pending
        for k,op in enumerate(self.branches):
            op.close(m,features[k],y-b,y-M,delta[:,k],mask)
        self.A[mask]+=m[mask,:,None]*m[mask,None,:]
        self.v[mask]+=m[mask]*(y[mask]-b[mask])[:,None]
        self.cost[mask]+=(values[mask]-y[mask,None,None])**2
        self.pending=None
        self.next+=1
