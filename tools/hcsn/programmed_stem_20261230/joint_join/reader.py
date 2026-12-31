"""Decode a single pinned pair. No original switching coefficients or speech settings are loaded."""
from pathlib import Path
import sys,json,struct,hashlib,contextlib,os,tempfile
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/'joint_emit'),str(E/'joint_say'),str(E/'joint_belief_hia')]
from tasks import CLOCK,FIELDS,physical,Session
from consume import Emitter,native
from cold import Reader,epc_view
from capsule import pack
from compute import Native
from binding import package,compact,load,model,S,SIGNS
from proof import budget

def check(ok,key='join'):
    if not ok:raise ValueError(key)
def sha(b):return hashlib.sha256(b).hexdigest()
def score(h,w):
    pair=h@w.astype(float).T
    return pair[:,1]-pair[:,0]

PINS=json.loads((D/'PINS.json').read_bytes())
SAV=json.loads((E/'joint_say'/'SAV1.json').read_bytes())
CODE=json.loads((E/'joint_belief_hia'/'RESULTS.json').read_bytes())['compiled']['28']
def pages(folder,out,active,full):
    check(type(active)==int and active in (0,1))
    if full:return tuple((out/(str(active)+'_'+str(i)+'.dense')).read_bytes() for i in (34,37))
    return (physical(folder/'34.f32',34,CLOCK),
            physical(out/(str(active)+'.f32'),37,PINS['versions'][active]))

class Joined:
    def __init__(self,clock,page,active):
        check(type(active)==int and active in (0,1),'version')
        pin=PINS['versions'][active]
        check(type(clock)==bytes and type(page)==bytes and sha(clock)==pin['clock'] and sha(page)==pin['page'],'release')
        data=pack(page)
        check(not any(data[5429:5504]+data[6440:6528]+data[7565:]),'reserved')
        record=data[5504:6440]
        check(sha(record)==pin['record'] and hashlib.sha256(record[:-32]).digest()==record[-32:],'record')
        check(struct.unpack_from('<4sBBBBI',record)==(b'JBA1',1,active,12,28,892),'header')
        self.enabled=bool(active);self.radius=record[6]
        body=record[12:-32]
        check(sha(body)==PINS['body'],'body')
        self.w=np.frombuffer(body,'<f4',112).reshape(2,2,28)
        self.kernel=np.frombuffer(body,'<f4',32,448).reshape(2,4,2,2)
        self.red=np.frombuffer(body,'<f4',7,576)
        self.memory=2*np.unpackbits(np.frombuffer(body,'u1',32,604).reshape(4,8),axis=1,bitorder='little').astype('i2')-1
        self.q28=body[636:]
        check(np.array_equal(self.w[:,0],-self.w[:,1]) and np.isfinite(self.w).all(),'weights')
        check(np.array_equal(self.kernel.sum(axis=(0,2)),np.ones((4,2))),'mass')
        check(len(self.q28)==256,'packet')
        self.voice=Reader(clock,page,pin,SAV)
        parent=FIELDS['versions'][1]
        self.emitter=Emitter(clock,epc_view(page,pin,parent),{'34':pin['clock'],'37':parent['page'],'weight':parent['weight']})
        self.cells=load()
    def restored(self):
        # Reconstitute the entire signed shadow classifier and filter bank from the 256-byte record.
        f=np.frombuffer(self.q28,'<u8')
        delta=np.full(60,-0.)  # Frozen F32 classes encode the 52 inactive pairs as (+0,-0).
        delta[list(S)]=np.ldexp(f[:8].astype(float),-29)*SIGNS
        w=np.array([-delta,delta],'<f4')/2
        check(sha(w.tobytes())=='30b50c6c27ce0d08457ae0fb30b8c909fc6f4170b03a5c8d4ce7fee150629ed5')
        return w,f[8:].reshape(12,2).astype(float)/100
    def status(self,x):
        check(type(x)==np.ndarray and x.ndim==2 and x.dtype==np.int8 and 0<len(x)<=16384 and 0<x.shape[1]<=128,'symbols')
        check(np.isin(x,(-1,1)).all(),'signs')
        obs=x.copy()
        state=np.full((len(obs),4,2),.125)
        for t in obs.T:
            k=self.kernel[(t>0).astype('u1')]
            raw=k[:,:,:,0]*state[:,:,None,0]+k[:,:,:,1]*state[:,:,None,1]
            state=raw/raw.sum(axis=(1,2),keepdims=True)
        flat=state.sum(axis=2)@self.red[:4].astype(float)>=0
        vote=np.zeros(len(obs),'i1')
        if self.enabled and obs.shape[1]>=64:
            sim=obs[:,-64:].astype('i2')@self.memory.T
            up=sim.max(axis=1)
            down=-sim.min(axis=1)
            vote=np.where(np.maximum(up,down)>=64-2*self.radius,np.sign(up-down),0).astype('i1')
        out={'vote':vote}
        for j,u in enumerate(compact(self.cells,obs)):
            feat=model.features(u)
            w=self.w[j]
            g=flat&(np.abs(score(feat,w[:,:24]))<=self.red[4])
            h=np.column_stack((feat,g[:,None]*feat[:,[0,3]]))
            old=score(h,w[:,:26])
            full=np.column_stack((h,vote,(vote!=0)*old/(2*float(w[0,27]))))
            pred=score(full,w)
            check(np.array_equal(pred[vote==0],old[vote==0]),'locality')
            out['ewma' if j else 'hcsn']=pred
            if not j:out['features']=feat
        return out
    def exact(self,x,h):
        w,theta=self.restored()
        p,d=theta.T
        a=b=np.full((len(x),12),1/24)
        for t in x.T:
            pos=(t>0)[:,None]
            up=((1-d)*a+d*b)*np.where(pos,p,1-p)
            dn=((1-d)*b+d*a)*np.where(pos,1-p,p)
            m=(up+dn).sum(axis=1,keepdims=True)
            a,b=up/m,dn/m
        return score(np.column_stack((h,a-b,(a-b)/(a+b),(a+b)*h[:,0:1])),w)
    @contextlib.contextmanager
    def run(self,work):
        old=tempfile.tempdir
        env=os.environ.get('TMPDIR')
        active=False
        try:
            with tempfile.TemporaryDirectory() as tmp:
                functions,proof=native(work,Path(tmp),self.emitter)
                task=Session(self.emitter,functions)
                unit=Native(tmp,self.q28,(28,))
                check(unit.receipt==CODE,'native object')
                active=True
                def infer(symbols,*,shadow=False):
                    check(active,'closed')
                    x=np.array(symbols,copy=True)
                    y=self.status(x)
                    h=y.pop('features')
                    if shadow:
                        check(x.shape[1] in (64,96,128),'horizon')
                        z=unit.run(package(x,h))[:,48:50].astype('<i8')
                        margin=z[:,0]-z[:,1]
                        fix=np.abs(margin)<=budget(28,x.shape[1])['margin_integer']
                        value=np.ldexp(margin.astype(float),-57)
                        if fix.any():value[fix]=self.exact(x[fix],h[fix])
                        y.update(q28=value,fallback=fix)
                    return y
                def solve(line):
                    check(active,'closed')
                    return task.answer(line)
                def announce(value):
                    check(active and type(value)==int and 0<=value<10000,'range')
                    return self.voice.render([10]+list(map(int,str(value))))
                yield infer,solve,announce,proof
        finally:
            active=False
            tempfile.tempdir=old
            if env is None:os.environ.pop('TMPDIR',None)
            else:os.environ['TMPDIR']=env
