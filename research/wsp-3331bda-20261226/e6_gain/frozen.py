"""Read only the two released E6 arms, their TRAIN support and pinned verifier."""
import sys,json,hashlib,io,zipfile,gzip,importlib.util
from pathlib import Path
from fractions import Fraction as F
import numpy as np
PINS={'Q46_pmf':'56baa4e4b59fb629eed91374fa3f8b67485d4aee4d85c952e2c4135cad017db0',
      'B17_pmf':'4aba4d4eb26aa1c27f76619cac02b110547f283596033335cd79521045215cb9',
      'B17_changes':'ab45039bd0b90c2fb5d9c7b30cb2ed16d45cbedf09eb549cdd39b3c518ae8d8d',
      'B17_report':'8193f656ed731fff8034e6c89212a1b6a1ecc4624f0c7a28cd86eb50a98b68c5',
      'Q46_report':'fbf47207df16fe9df4a4821d48e8d0770427f5d2cab3cd560a2f7496ab907518'}
def sha(b):return hashlib.sha256(b).hexdigest()
def bind(p,d):
    data=p.read_bytes()
    if sha(data)!=d:raise ValueError(p.name)
    return data
def pack(d):return (json.dumps(d,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
def dump(p,d):
    b=pack(d)
    if p.is_file():assert p.read_bytes()==b
    else:
        with p.open('xb') as f:f.write(b)
    return sha(b)
def module(p):
    spec=importlib.util.spec_from_file_location('pinned',p)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
def head(o):
    n=o['network']
    return [tuple(map(F,row+[b])) for row,b in zip(n['w2'],n['b2'],strict=True)]
class Frozen:
    def __init__(self,b):
        if not (__debug__ and sys.dont_write_bytecode):raise ValueError('use python3 -B')
        p=b/'evaluate_composed_candidate.py'
        bind(p,'ff3c4ae8d16b3292ce050f06a830b61e9ddf7fd46a9e9bae95da447761b1fdc0')
        e=self.e=module(p)
        r=self.r={k:Path(v) for k,v in json.loads((b/'REQUEST.private.json').read_bytes()).items() if type(v) is str}
        data={k:bind(r[k],d) for k,d in PINS.items()}
        self.arc=bind(r['archive'],e.ARCHIVE_PIN[1])
        self.parent=p=json.loads(gzip.decompress(bind(r['parent'],e.PARENT_PIN[1])))
        qs,bs=[gzip.decompress(r[k].read_bytes()) for k in ('Q46','B17')]
        assert sha(qs)==e.Q_CANONICAL and sha(bs)==e.B_CANONICAL
        self.q=q=json.loads(qs)
        self.b=t=json.loads(bs)
        assert (e.changed_words(p,q),e.changed_words(p,t))==(46,17)
        for o in [q,t]:
            assert all(pack(o[k])==pack(p[k]) for k in p if k!='network')
            assert all(pack(o['network'][k])==pack(p['network'][k]) for k in p['network'] if k not in ('w2','b2'))
        w,y,z=map(head,(p,q,t))
        assert w[3]==y[3] and w[:3]==z[:3] and len(w)==4 and all(len(row)==49 for row in w)
        self.W=w
        self.D=[[b-a for a,b in zip(u,v,strict=True)] for u,v in zip(w,y[:3]+z[3:],strict=True)]
        self.squares=(e.norm2(p,q),e.norm2(p,t))
        assert 0<sum(self.squares)<1
        shared=r['shared_tools']
        for f,chk in e.HELPER_PINS.items():bind(shared/f,chk[1])
        assert 'shared147_recovery_v2' not in sys.modules
        sys.path.insert(0,str(shared))
        self.verify=v=module(shared/'verify_actor_and_pmf.py')
        assert Path(v.m.__file__).resolve()==(shared/'shared147_recovery_v2.py').resolve()
        self.bank,_,_=v.m.load(r['archive'])
        self.keys=sorted(self.bank)
        assert len(self.keys)==1386
        changes=json.loads(data['Q46_report'])['changes']+json.loads(data['B17_changes'])
        self.edits={row['feature_ref']:row['candidate'] for row in changes}
        assert len(self.edits)==len(changes)==8
        for row in changes:
            state=self.bank[row['feature_ref']]
            assert row['parent']==state['original']!=row['candidate'] and row['candidate'] in state['legal']
        self.targets={k:self.edits.get(k,self.bank[k]['original']) for k in self.keys}
        self.refs={k:{a['world']:a for a in json.loads(gzip.decompress(data[k+'_pmf']))} for k in ('Q46','B17')}
        assert all(set(o)=={f'{i:04}' for i in range(128)} for o in self.refs.values())
        self.terms=[]
        self.h=[]
        for key in self.keys:
            row=self.bank[key]
            h=row['h']
            self.h.append(h)
            self.terms.append(([sum(a*b for a,b in zip(wi,h,strict=True)) for wi in M] for M in [self.W,self.D]))
            self.terms[-1]=tuple(self.terms[-1])
        self.H=np.asarray(self.h,float)
        self.Y,self.V=np.asarray(self.terms,float).transpose(1,0,2)
        self.A=np.asarray([self.targets[k] for k in self.keys])
        self.L=np.array([[a in self.bank[k]['legal'] for a in range(6)] for k in self.keys])
    def scores(self,z):
        u=np.tanh(.5*z[:,3])
        return np.c_[np.zeros(len(u)),z[:,:3],-u,u]
    def predict(self,z):
        return np.where(self.L,self.scores(z),-np.inf).argmax(1)
if __name__=='__main__':
    f=Frozen(Path(sys.argv[1]))
    a=f.predict(f.Y)
    print([float(d) for d in f.squares],float(abs(f.Y[:,3]).max()),float(abs(f.V[:,3]).max()))
    print(sum(a!=[f.bank[k]['original'] for k in f.keys]),[int(sum(f.predict(f.Y+f.V*t)!=a)) for t in ([1,1,1,0],[0,0,0,1],[1,1,1,1])])
    from collections import Counter
    print(Counter((int(i),int(j)) for i,j in zip(a,f.A) if i!=j),Counter(str(row['legal']) for row in f.bank.values()))
