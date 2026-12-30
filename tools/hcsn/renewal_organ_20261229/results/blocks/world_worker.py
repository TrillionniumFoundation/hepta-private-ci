"""One visible observation per request. No dataset, split, labels, path or world identifier."""
import os,sys,json,hashlib,math,base64
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]),str(HERE/'landing')]
import numpy as np
import world_coords as c
from world_roles import dot
from world_parser import plan,direct
from world_bind import infer,typo
from world_refine import propose
from world_dominance import guarded
from landing import repair
from mq_synapse import rows,seq
from core_small import step,check
ARMS=('edited','initial','literal','linear','field','safe','raw','board','retained','local','nearest','no_split','no_pair','raw_shape','erased')
def encode(p):
    return (json.dumps(p,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
def load(p):return json.loads((HERE/p).read_bytes())
class Model:
    def __init__(self):
        self.w,self.d=c.SPECS['0.1B']
        self.m=rows(self.w,self.d)
        self.proj=c.recover(HERE/'world_coords.json','0.1B')
        self.inv=np.float32(self.d**-.5)
        self.scale=np.float32(math.sqrt(self.w)/8)
        idx=np.arange(4096,dtype='i8')
        v=np.stack([idx%64,idx//64,idx*0,idx*0],1)
        unit=self.scan(v)
        def hydrate(b):
            p=b['readout'][str(self.d)]
            buf=base64.b64decode(p['f32'],validate=True)
            check(c.digest(buf)==p['sha'] and len(buf)==164,'projection')
            truth=tuple(dot(b['coefficients'],j)for j in range(4096))
            y=(unit@np.frombuffer(buf,dtype='<f4'))*self.inv
            check(np.max(abs(y-truth))<.1,'temporal')
            u=np.rint(y).astype('<i2')
            check(c.digest(u.tobytes())==b['scan'][str(self.d)]['sha'],'projection identity')
            return tuple(u.tolist())
        role=load('role_direct.json');binding=load('bind_head.json');edit=load('world_write.json')
        self.base={n:hydrate(q)for n,q in role.items()}
        self.bind={n:hydrate(q)for n,q in binding.items()}
        self.admit=[hydrate(bank)for bank in edit['banks']]
        self.coef=edit['banks'][-1]['coefficients']
        check(len(self.admit)==2 and all(v<=0 for v in self.admit[0][2048:]),'initial')
        self.baseplain={n:tuple(dot(q['coefficients'],j)for j in range(4096))for n,q in role.items()}
        self.bindplain={n:tuple(dot(q['coefficients'],j)for j in range(4096))for n,q in binding.items()}
    def scan(self,v,erase=False):
        a=seq(v)*self.scale
        a/=np.sqrt((a*a).sum(-1,keepdims=True)/self.w+np.float32(1e-6))
        drive=a@self.m['drive.weight'][:,:32].T+self.m['drive.bias']
        check((a@self.m['gate.weight'][:,:32].T+self.m['gate.bias']>110).all(),'gates')
        b=r=np.full((len(v),41),.5,'f4')
        for j in range(5):
            if erase:b=r=np.full_like(b,.5)
            b,r=step(b,r,drive[:,j])
        return 6*(b-.375)
    def project(self,cmd,erase=False):
        i,op,z=cmd
        x=np.asarray(z,dtype='i8')
        check(x.shape==(3,4) and x.min()>=-512 and x.max()<=511,'words')
        y=np.rint((self.scan(x%1024,erase)@self.proj.T)*self.inv).astype('i8')
        if erase:check(not y.any(),'zero')
        else:check(np.array_equal(y,c.truth(x)),'integer')
        return [i]+[val/256 for val in y[:,op].tolist()]
    def act(self,obs,requested):
        check(set(obs)=={'side','text','board','decoration'}and type(obs['text'])is str and
              obs['decoration']in ('blank','logo','digit')and type(obs['side'])in(int,float)and 0<obs['side']<2,'schema')
        b=obs['board']
        check(len(b)>=2 and all(type(v)is list and len(v)==3 and all(type(x)in (int,float) and math.isfinite(x)for x in v)for v in b),'coordinates')
        check(requested=='all'or requested in ARMS,'arm')
        todo=ARMS if requested=='all'else (requested,)
        typo.cache_clear()
        out={}
        cmd=infer(obs,self.base,'bind',self.bind)
        initial=self.project(cmd)
        nxt,key=propose(obs,cmd)
        edited=nxt if self.admit[1][key]>0 else initial
        for name in todo:
            if name=='edited':a=edited
            elif name=='initial':a=nxt if self.admit[0][key]>0 else initial
            elif name=='linear':
                alt=infer(obs,self.baseplain,'bind',self.bindplain)
                stepval,bits=propose(obs,alt)
                a=stepval if dot(self.coef,bits)>0 else direct(alt)
            elif name in ('literal','field'):a=direct(plan(obs,self.baseplain,name))
            elif name=='safe':a=nxt
            elif name=='raw':a=propose(obs,cmd,'raw')[0]
            elif name in ('board','retained'):a=guarded(obs,cmd,name)
            elif name in ('local','nearest'):a=repair(b,obs['side'],edited,mode=name)
            elif name in ('no_split','no_pair','raw_shape'):
                v=infer(obs,self.base,name,self.bind)
                item,bit=propose(obs,v)
                a=item if self.admit[1][bit]>0 else direct(v)
            elif name=='erased':a=self.project(cmd,True)
            else:raise ValueError('arm')
            check(len(a)==4 and type(a[0])is int and 0<=a[0]<len(b)and
                  all(type(x)in (float,int)and math.isfinite(x) and abs(x)<=16 for x in a[1:]),'action')
            out[name]=a
        typo.cache_clear()
        return out
def worker():
    model=Model()
    model.act(dict(board=[[0.,.1,0.],[.5,.1,.5]],side=.1524,text='Move 1 above 2.',decoration='digit'),'all')
    def no_more_files(event,args):
        if event in ('open','os.listdir','os.scandir','subprocess.Popen','os.system','socket.connect'):
            raise RuntimeError('unexpected IO during inference')
    sys.addaudithook(no_more_files)
    for buf in sys.stdin.buffer:
        arm,obs=json.loads(buf)
        out=model.act(obs,arm)
        sys.stdout.buffer.write(encode(out));sys.stdout.buffer.flush()
if __name__=='__main__':worker()
