"""Independent HIA execution of the continuous recurrences for the frozen readouts.
Use the original hia_kernel.py and compiled affine_step.hepta from the leased stem.
HIA covers hidden-state renewal and physical-memory scalar arithmetic, not dense projections or waveform analysis.
"""
from pathlib import Path
import hashlib,time,sys,json
import numpy as np
from grid_stem import affine_coefficients,load_core,run,front
from grid_model import views,read,act,sha,predict,NAMES
from grid_head import temporal,response

def kernel(source,build):
    if sha((source/'hia_kernel.py').read_bytes())!='1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad':raise ValueError('adapter')
    sys.path.insert(0,str(source.resolve()))
    from hia_kernel import NativeAffineStep
    f=NativeAffineStep(build)
    if f.receipt['source_sha256']!='f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f':raise ValueError('source')
    return f

class Parity:
    def __init__(self,engine):
        self.engine=engine
        self.rows={}
    def compare(self,k,x,y):
        if x.shape!=y.shape or not np.isfinite(x).all()or not np.isfinite(y).all():raise ValueError(k)
        same=np.count_nonzero(np.ascontiguousarray(x,dtype='<f8').view('<u8')!=np.ascontiguousarray(y,dtype='<f8').view('<u8'))
        r=self.rows.setdefault(k,dict(total=0,bit_differences=0,absmax=0.))
        r['total']+=int(x.size);r['bit_differences']+=int(same)
        r['absmax']=max(r['absmax'],float(np.max(abs(x-y))))
    def step(self,k,b,a,q):
        g={n:np.array(np.broadcast_to(q[n],b.shape),dtype='<f8',order='C')for n in ('db','g','rb','da','ra')}
        u,v=self.engine.step(b,a,g)
        self.compare(k+'_b',u,g['db']*b+g['g']*a+g['rb'])
        self.compare(k+'_a',v,g['da']*a+g['ra'])
        return u,v
    def stem(self,core,x,dt):
        # Feed every computed state into the next actual update. Compare complete trajectories too.
        n,t,p=x.shape
        b=np.full((n,2,64),.5);a=b.copy();mem=np.full((n,4,15),.5)
        def dense(v,k):return v@core[k+'.weight'].T+core[k+'.bias']
        trace=[]
        z=run(core,x,np.broadcast_to(dt[:,None]/t,(n,t)),trace=trace)
        seq=[]
        for j in range(t):
            h=dense(x[:,j],'input_projection')
            for i in (0,1):
                p='blocks.%d.'%i
                u=h/np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1.e-6)
                q=affine_coefficients(dense(u,p+'drive'),dense(u,p+'time'),.05,1.)
                b[:,i],a[:,i]=self.step('kernel',b[:,i],a[:,i],q)
                g=1+np.exp(-np.clip(dense(u,p+'gate'),-700,700))
                h=h+2**-.5*dense(6*(b[:,i]-.375)/g,p+'out')
            step=-core['rates'][None,None,:]*(dt/t)[:,None,None]
            drive=np.broadcast_to(b[:,1,:4,None],mem.shape)
            mem,_=self.step('physical',mem,drive,dict(db=np.exp(step),g=-np.expm1(step),rb=0.,da=0.,ra=0.))
            for tag,v,ref in zip(('boundary','ready','memory','hidden'),(b,a,mem,h),trace[j]):
                self.compare(tag,v,ref)
            seq.append(np.column_stack((h,2*(mem@core['memory_weights']-.5))))
        out=np.stack(seq,axis=1)
        self.compare('tap',out,z)
        return out
    def theta(self,x,dt,rates):
        n,t,p=x.shape
        eta=-rates[None,7:13]*dt[:,None]/t
        v=np.zeros((n,6,p))
        # Exact binary shift brings all 99 lanes into the adapter's [-8,8] operand domain.
        if np.max(abs(x))>512.:raise ValueError('scale')
        q=dict(db=np.exp(eta)[:,:,None],g=-np.expm1(eta)[:,:,None],rb=0.,da=0.,ra=0.)
        for j in range(t):
            v,_=self.step('theta',v,np.broadcast_to(x[:,j,None,:]/64.,v.shape),q)
        z=(64.*v/(-np.expm1(t*eta))[:,:,None]).reshape(n,-1)
        self.compare('theta_tap',z,temporal(x,dt,'theta',rates))
        return z
def replay(core,w,x,op,chunk=96):
    m,j=x['valid'].T
    targets=predict(core,w,x)
    results=[]
    for tag,mask in [('audio',m),('video',j)]:
        ix=np.flatnonzero(mask)
        streams=[]
        for start in range(0,len(ix),chunk):
            q=ix[start:start+chunk];t=x['T'][q]
            if tag=='audio':
                raw=x['A'][q,:,:31]
            else:
                _,raw,fac=views(x['V'][q]);t=t*fac
            v=front(raw,*w[tag+'_norm'])
            h=op.stem(core,v,t)
            y=v[:,:,1:]
            dx=np.diff(y,axis=1,prepend=y[:,:1])
            amp=np.stack((y.mean(2),np.mean(y*y,axis=2),np.mean(abs(dx),axis=2)),axis=2)
            clock=np.broadcast_to(np.column_stack((t,np.log(t),np.log(t)**2))[:,None,:],(*raw.shape[:2],3))
            if tag=='audio':
                dh=np.diff(h,axis=1,prepend=h[:,:1])
                f=np.concatenate((raw,y,dh[:,:,:27],h[:,:,64:],amp,clock),axis=2)
                streams.append(op.theta(f,t,core['rates']))
            else:
                f=np.concatenate((raw,h[:,:,:27],h[:,:,64:],dx,amp,clock),axis=2)
                streams.append(temporal(f,t,'cos5'))
            if start%(chunk*10)==0:print(tag,start+len(q),flush=True)
        results.append(np.vstack(streams))
    a,vh=results
    base,spec,fac=views(x['V'][j])
    zs=temporal(spec.astype(float),x['T'][j]*fac,'cos5')
    z0=temporal(base.astype(float),x['T'][j],'cos5')
    full=np.column_stack((a[j[m]],z0,zs,np.ones((len(z0),3))))
    verdict={}
    for name,s,mask in [('audio',response(w['audio'],a),m),('hcsn_video',response(w['hcsn_video'],vh),j),
            ('seed',full@w['seed'].astype(float).T,j),('edited',full@w['edited'].astype(float).T,j)]:
        old=targets['pred'][mask,NAMES.index(name)]
        got=act(s)
        verdict[name]=dict(n=len(got),changes=int((got!=old).sum()),smallest_gap=float(np.diff(np.sort(s,axis=1)[:,-2:],axis=1).min()))
    return dict(predictions=verdict,events=int(12*(m.sum()+j.sum())),parity=op.rows,native_calls=op.engine.calls,
        hia_source=op.engine.receipt['source_sha256'],elf=op.engine.receipt['build']['artifact_sha256'])
if __name__=='__main__':
    from grid_audio_scan import save
    core=load_core(sys.argv[1])
    w=read(Path(sys.argv[2]).read_bytes())
    with np.load(sys.argv[3],allow_pickle=False)as d:x={n:d[n]for n in ('A','V','T','valid')}
    op=Parity(kernel(Path(sys.argv[4]),Path(sys.argv[5])))
    save(sys.argv[6],replay(core,w,x,op))
