"""A direct-lane HIA replay of the sparse child, independent of batching and reversal."""
import numpy as np
from voice_ops import check,word,sha
from six_encoding import CENTER,SCALE
from six_field import compare,expand
from six_wave import analysis
from grid_stem import run,front,affine_coefficients
def differences(x,y):
    check(x.shape==y.shape and x.dtype==y.dtype,'layout')
    typ='<u'+str(x.dtype.itemsize)
    return int(np.sum(np.ascontiguousarray(x).view(typ)!=np.ascontiguousarray(y).view(typ)))
class Replay:
    def __init__(self,core,k):
        self.c,self.k=core,k;self.rows={}
    def same(self,key,x,y):
        n=differences(x,y)
        rec=self.rows.setdefault(key,[0,0,0.])
        rec[0]+=x.size;rec[1]+=n;rec[2]=max(rec[2],float(np.max(abs(x.astype(float)-y))))
        check(n==0,key+str(rec))
    def stream(self,x,dt=.01):
        c=self.c;k=self.k.engine;t=len(x)
        trace=[]
        ref=run(c,x[None],np.full((1,t),dt),trace=trace)[0]
        b=np.full((2,64),.5);a=b.copy();mem=np.full((4,15),.5)
        result=[]
        for j,u in enumerate(x):
            h=np.r_[u[1:],.75,0.-u[1:],-.75]
            for i in (0,1):
                p='blocks.%d.'%i
                f=h/np.sqrt(1e-6+np.mean(h*h))
                drive=c[p+'drive.bias'].copy()
                drive[:31]+=.25*f[:31]
                drive[32:63]+=.25*f[32:63]
                q=affine_coefficients(drive,c[p+'time.bias'],.05,1.)
                b[i],a[i]=k.step(b[i],a[i],q)
                mix=6*(b[i]-.375)/2
                d=.25*mix[:31]-.25*mix[32:63]
                h[:31]+=2**-.5*d;h[32:63]-=2**-.5*d
            z=-dt*c['rates']
            drive=np.broadcast_to(b[1,:4,None],mem.shape)
            broad=lambda z:np.broadcast_to(z,mem.shape)
            m=dict(db=broad(np.exp(z)),g=broad(-np.expm1(z)),rb=broad(0.),da=broad(0.),ra=broad(0.))
            mem,_=k.step(mem,drive,m)
            for name,v,original in zip(('boundary','ready','memory','hidden'),(b,a,mem,h),trace[j]):
                self.same(name,v,original[0])
            result.append(h.copy())
        v=np.stack(result)
        self.same('hidden_final',v,ref[:,:64])
        return self.k.diff(v[:,:31],x[:,1:]).reshape(t,31)
    def clip(self,z):
        t=len(z)
        raw=z.astype(float)/512.
        x=front(raw[None],CENTER,SCALE)[0]
        y=x[:,1:]
        d=self.stream(x)
        b=self.stream(x[::-1].copy())[::-1]
        diff=self.k.diff(d,b).reshape(t,31)
        self.same('directed_difference',diff,d-b)
        lag=lambda a,i:a[np.clip(np.arange(t)+i,0,t-1)]
        slope=2*(lag(y,2)-lag(y,-2))+(lag(y,1)-lag(y,-1))
        acc=lag(slope,2)-lag(slope,-2)
        feat=np.column_stack((raw,y,slope,acc,lag(y,-6)+lag(y,6),diff)).astype('<f4')
        ref=dict(compare(self.c,z[None],np.array([t]),('hdiff','hboth')))
        self.same('all186',feat,ref['hdiff'][0])
        self.same('last31',feat[:,155:],ref['hboth'][0,:,186:])
        self.same('both_sum',(d+b).astype('<f4'),ref['hboth'][0,:,155:186])
        rev=dict(compare(self.c,z[::-1][None],np.array([t]),('hdiff',)))['hdiff'][0,::-1].copy()
        rev[:,62:93]*=-1;rev[:,155:]*=-1
        check(np.array_equal(feat,rev),'sign reversal')
        self.rows['reversal_only_signed_zero']=self.rows.get('reversal_only_signed_zero',0)+differences(feat,rev)
        return feat
def sets():
    rng=np.random.default_rng(3226)
    center=np.rint(512*CENTER).astype('<i2')
    z=analysis(np.zeros(6400))
    t=np.arange(9600)/16000.
    wave=analysis(.4*np.sin(2*np.pi*(120*t+360*t*t))+.5*np.sign(np.sin(2*np.pi*t*997)))
    high=np.tile(np.where(np.arange(31)%2,32715,-32715),(29,1)).astype('<i2')
    high[1::2]*=-1
    return [center[None],np.zeros((2,31),'<i2'),np.tile(center,(19,1)),z,high,
         np.vstack([np.full((5,31),-32768),np.full((12,31),32767)]).astype('<i2'),
         wave,rng.integers(-32715,32716,(57,31),dtype='<i2'),
         rng.integers(-2,3,(58,31),dtype='<i2'),rng.integers(-4096,4097,(127,31),dtype='<i2')]
def checkclips(op):
    clips=sets()
    features=[op.clip(z)for z in clips]
    c=op.c
    rec=dict(lengths=list(map(len,clips)),order=['center1','zero2','center19','silencePCM','near_end','outside_wire_wave_range','chirpPCM','uniform','tiny','long'])
    rec['max_abs_hdiff']=[float(np.abs(v[:,155:]).max())for v in features]
    rec['clips_sha']=sha(np.vstack(clips).tobytes())
    rec['readout_sha']=sha(np.vstack(features).tobytes())
    lens=np.array(list(map(len,clips)))
    n,t=len(lens),max(lens)+9
    for tag,pad in [('lo',-32768),('hi',32767)]:
        z=np.full((n,t,31),pad,dtype='<i2')
        for i,v in enumerate(clips):z[i,:len(v)]=v
        batch=dict(compare(c,z,lens,('hdiff',)))['hdiff']
        for i,v in enumerate(features):op.same('right_pad_'+tag,v,batch[i,:len(v)])
        # Also pad the reversed logical clip from the opposite physical side.
        a=z.copy()
        for i,b in enumerate(clips):a[i,:len(b)]=b[::-1]
        back=dict(compare(c,a,lens,('hdiff',)))['hdiff']
        for i,v in enumerate(features):
            r=back[i,:len(v)][::-1].copy()
            r[:,62:93]*=-1;r[:,155:]*=-1
            check(np.array_equal(v,r),'reverse padding')
        # Counterexample: reverse the whole padded axis instead of the actual length.
        x=front(z.astype(float)/512.,CENTER,SCALE)
        old=run(c,x[:,::-1],np.full((n,t),.01))[:,::-1,:31]-x[:,:,1:]
        good=run(c,x,np.full((n,t),.01))[:,:,:31]-x[:,:,1:]
        bad=(good-old).astype('<f4')
        rec['naive_reverse_wrong_frames_'+tag]=sum(int(np.sum(np.any(v[:,155:]!=bad[i,:len(v)],axis=1)))for i,v in enumerate(features))
    order=np.arange(n)[::-1]
    off=np.r_[0,np.cumsum(lens[order])]
    actual=expand(c,np.vstack([clips[i]for i in order]),off,['hdiff'])['hdiff']
    op.same('packed_other_order',actual,np.vstack([features[i]for i in order]))
    rec['clock']=[]
    for z in clips:
        j=len(z);dt=.01*j/j
        if dt==.01:continue
        x=front(z[None].astype(float)/512.,CENTER,SCALE)
        a=[];b=[]
        y=run(c,x,np.full((1,j),.01),trace=a)
        v=run(c,x,np.full((1,j),dt),trace=b)
        rec['clock'].append(dict(length=j,dt=dt.hex(),hidden_changed=differences(y[:,:,:64],v[:,:,:64]),
                modes_changed=sum(differences(s[2],r[2])for s,r in zip(a,b)),tap_changed=differences(y[:,:,64:],v[:,:,64:])))
    return rec,features
