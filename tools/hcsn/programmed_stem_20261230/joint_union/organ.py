"""Cold read one compositional 37th block plus its companion. No digit or task labels."""
from pathlib import Path
import sys,struct,json,hashlib,contextlib
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/'joint_join')]
from reader import CLOCK,physical,Joined,check,sha,np,score,compact,model
sys.path[:0]=[str(E/'joint_listen'),str(E/'joint_belief_reversal')]
from micro import Micro
from guarded import votes,apply,evidence
M=json.loads((D/'MERGE.json').read_bytes())
def source(epc,work,variant='both'):
    check(variant in M['versions'],'branch')
    return physical(epc/'34.f32',34,CLOCK),physical(work/(variant+'.f32'),37,M['versions'][variant])
def region(data,a,b,which,present):
    r=data[a:b]
    if not present:
        check(not any(r),'foreign branch')
        return None
    p=M['changes'][which]
    check(p['offset']==a and p['length']==len(r) and p['sha']==sha(r),'segment')
    return r
class Cell:
    def __init__(self,a,b,name):
        check(name in M['versions'] and type(a)==bytes and type(b)==bytes,'binding')
        pin=M['versions'][name]
        check(sha(a)==pin['clock'] and sha(b)==pin['page'],'release')
        raw=np.packbits(np.frombuffer(b,'u1'),bitorder='little').tobytes()
        change=region(raw,6440,6528,0,name!='ear')
        ear=region(raw,7565,8717,1,name!='guard')
        self.ear=None if ear is None else Micro(ear)
        view=bytearray(b)
        view[6440*8:6528*8]=bytes(88*8)
        view[7565*8:8717*8]=bytes(1152*8)
        self.base=Joined(a,bytes(view),0)
        self.name=name
        self.epc=np.packbits(np.frombuffer(a,'u1'),bitorder='little').tobytes()[4092:4480]+raw[4864:5429]
        check(sha(self.epc)=='65b3fb44b3f50ea3aa8d3977f55ae37d61ac9b30df73fd87c13922fa45e5a77c')
        self.selector=None
        if change is not None:
            check(struct.unpack_from('<4sBBHH',change)==(b'RVR1',2,26,14,32))
            check(hashlib.sha256(change[:-32]).digest()==change[-32:])
            self.selector=change[10:24]
            extra=np.frombuffer(change,'<f4',8,24).reshape(2,2,2)
            self.r=np.concatenate([self.base.w[:,:,:24],extra],axis=2)
            check(np.array_equal(self.r[:,0],-self.r[:,1]))
    def decide(self,x):
        check(self.selector is not None,'no guard')
        check(type(x)==np.ndarray and x.dtype==np.int8 and x.ndim==2 and 0<len(x)<=32768)
        check(0<x.shape[1]<=128 and np.isin(x,(-1,1)).all())
        mass=evidence({'observe':self.base.kernel},x).sum(axis=2)
        v=votes(x,mass,self.selector)['guard']
        out={'vote':v}
        for j,u in enumerate(compact(self.base.cells,x)):
            h=model.features(u)
            out['ewma' if j else 'hcsn']=apply(h,self.r[j],v)[1]
        return out
    def hear(self,sound):
        check(self.ear is not None,'no hearing')
        return self.ear.hear_wav(sound)
def load(epc,work,name='both'):
    return Cell(*source(epc,work,name),name)
