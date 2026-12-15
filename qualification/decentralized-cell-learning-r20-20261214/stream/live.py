"""Real R15 CLI plus a separate, checkable prefix-only shadow fit."""
from source_data import *
from contextlib import contextmanager
from tempfile import TemporaryDirectory
import subprocess

PROBE=500000
PERM=np.random.default_rng(14028).permutation(14)
class CLI:
    def __init__(self,path,create=True):
        env=dict(os.environ,R14=str(R14),PYTHONDONTWRITEBYTECODE='1')
        self.p=subprocess.Popen([sys.executable,'-B',str(R15/'bridge'/'sidecar.py'),str(path)]+(['--create'] if create else []),
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env)
        self.calls=0
        self.request_bytes=self.reply_bytes=0
    def ask(self,op,s=0,u=PROBE,g=0,expect=True,**fields):
        body=dict(op=op,source=s,user=u,generation=g,**fields)
        msg=json.dumps(body,separators=(',',':'))+'\n'
        self.p.stdin.write(msg)
        self.p.stdin.flush()
        reply=self.p.stdout.readline()
        self.calls+=1
        self.request_bytes+=len(msg)
        self.reply_bytes+=len(reply)
        obj=json.loads(reply)
        assert obj['ok']==expect,(op,s,u,g,expect,self.calls)
        return obj['result']
    def close(self):
        self.p.stdin.close()
        self.p.stdout.close()
        assert self.p.wait(timeout=30)==0

class Mirror:
    """The training input to this class is the committed action payload, never task metadata."""
    def __init__(self):
        self.stats=np.zeros((62,89),dtype='i8')
        self.sums=np.zeros((4,3),dtype='i8')
        self.native=np.zeros((22,36),dtype='i8')
        self.parts={}
        self.turns={}
    def add(self,key,ev):
        assert key not in self.parts and len(ev)%14==0
        X=np.array([list(map(int,w['flags']))+[1] for w in ev],dtype='i8')
        y=np.array([WORDS['actions'].index(w['action']) for w in ev],dtype='i8')
        assert y.max()<=1
        Y=np.eye(27,dtype='i8')[y]
        inc=X.T@np.column_stack([X,Y])
        a=X[::14][:,list(range(21))+[61]]
        b=y.reshape(-1,14)
        nat=a.T@np.column_stack((a,b))
        self.stats+=inc
        self.native+=nat
        self.parts[key]=(inc,nat)
    def terminal(self,key,fb):
        assert key in self.parts and key not in self.turns
        total=np.array([len(fb),sum(q['success'] for q in fb),sum(q['turns'] for q in fb)])
        self.sums[key[0]]+=total
        self.turns[key]=total
    def cut(self,key):
        if key in self.parts:
            a,b=self.parts.pop(key)
            self.stats-=a
            self.native-=b
            self.sums[key[0]]-=self.turns.pop(key)
    @property
    def count(self):return int(self.stats[61,61])
    def model(self,control='main'):
        assert self.count>0
        S=self.stats.copy()
        if control=='no_cross':
            S[35:61]=0
            S[:,35:61]=0
        if control=='shuffle':
            # Apply the same query permutation within each episode.
            # The target cross moments for interaction columns must move too.
            # Reconstruct them from raw per-sensor x query target increments, tracked separately.
            S[:,62:]=self.random_targets
        raw=np.linalg.solve(S[:,:62]+4*np.eye(62),S[:,62:]).T
        scale=1<<24
        while scale*np.abs(raw).sum(1).max()+64>8*(1<<24):scale*=.5
        q=(np.sign(raw)*np.floor(np.abs(raw)*scale+.5)).astype('i8')
        return q
    def controls(self,z):
        if not self.count:return dict(no_cross='0'*14,shuffle='0'*14,native='0'*14)
        a=matrix(z)
        v={k:vector(((a@self.model(k).T).argmax(1)==1).astype(int)) for k in ('shuffle','no_cross')}
        b=self.native
        w=np.linalg.solve(b[:,:22]+4*np.eye(22),b[:,22:])
        features=np.array(list(map(int,z))+[1])
        v['native']=vector((features@w>.5).astype(int))
        return v

class Session:
    def __init__(self,path):
        self.path=path
        assert json.loads((HERE/'schema.json').read_text())==WORDS
        (path/'schema.json').write_text(json.dumps(WORDS))
        self.client=CLI(path)
        self.sequence=0
        self.meter=[]
        self.gens={}
        self.rev=[0]*4
        self.m=Mirror()
        self.m.random_targets=np.zeros((62,27),dtype='i8')
        self.extra={}
        self.authorize(0,PROBE)
    def close(self):
        c=self.client
        c.close()
        self.meter.append([c.calls,c.request_bytes,c.reply_bytes])
    def restart(self):
        self.close()
        self.client=CLI(self.path,False)
    def ask(self,op,s,u,**kw):
        return self.client.ask(op,s,u,self.gens.get((s,u),0),**kw)
    def authorize(self,s,u):
        for role in ('user','provider'):
            assert self.ask('grant',s,u,role=role)
    def observe(self,s,u,ev):
        count=self.ask('observe',s,u,events=ev)
        assert count==len(ev)
        self.rev[s]+=1
        self.m.add((s,u),ev)
        a=np.array([list(map(int,q['flags']))+[1] for q in ev],dtype='i8')
        y=np.array([int(q['action']=='include') for q in ev]).reshape(-1,14)
        val=a.T@np.eye(27,dtype='i8')[y[:,PERM].ravel()]
        self.extra[s,u]=val
        self.m.random_targets+=val
    def feedback(self,s,u,fb):
        assert self.ask('terminal',s,u,outcomes=fb)==len(fb)
        self.rev[s]+=1
        self.m.terminal((s,u),fb)
    def withdraw(self,s,u):
        g=self.gens.get((s,u),0)
        receipt=self.ask('retire',s,u,role='user')
        self.rev[s]+=1
        assert receipt==[self.rev[s],0,True] and receipt==self.ask('status',s,u)
        self.ask('grant',s,u,role='provider',expect=False)
        self.m.cut((s,u))
        if (s,u) in self.extra:self.m.random_targets-=self.extra.pop((s,u))
        self.gens[s,u]=g+1
    def read(self,zs,reader=0):
        flags=[q for z in zs for q in queries(z)]
        self.sequence+=1
        assert len(flags)<=1024
        body=self.ask('predict',0,PROBE,reader=reader,request=self.sequence,flags=flags,expect=bool(self.m.count))
        if not self.m.count:
            assert body is None
            return dict(count=0,model=None,revisions=list(self.rev),terminals=[[0,0,0] for _ in range(4)],
                        pred=['0'*14 for _ in zs])
        q=self.m.model()
        assert body['schema']==SCHEMA and body['count']==self.m.count
        assert body['model']==r14_digest(q) and body['terminals']==self.m.sums.tolist()
        assert body['revisions']==self.rev,(body['revisions'],self.rev)
        pred=(np.vstack([matrix(z) for z in zs])@q.T).argmax(1)
        assert (pred<2).all()
        assert [WORDS['actions'][i] for i in pred]==body['actions']
        return dict(count=self.m.count,model=bound(body['model']),revisions=list(self.rev),
                    terminals=self.m.sums.tolist(),pred=[vector(row) for row in pred.reshape(-1,14)])

@contextmanager
def session():
    with TemporaryDirectory(dir=HERE) as temp:
        store=Session(Path(temp))
        try:yield store
        finally:store.close()

if __name__=='__main__':
    with session() as a:
        z='0'*21
        assert a.read([z])['model'] is None
        a.authorize(0,0)
        e,f=events(z,[dict(source=0,i=0,trial=0,ok=1,y=[0,1]*7,turns=87)])
        a.observe(0,0,e)
        before=a.read([z])
        a.feedback(0,0,f)
        after=a.read([z],1)
        assert before['model']==after['model']
        a.withdraw(0,0)
        assert a.read([z])['model'] is None
        print('smoke passed')
