"""Hand-programmed HCSN readout for a bounded synthetic instruction language."""
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
tempfile.tempdir=str(HERE)
PINS={
    'WEIGHTS.json':'5d9081490927fa8f2197d70bc8e44c2e7b46644ab080c47e21628f9f6bd9b235',
    '../stem.py':'ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25',
    '../hia_theta.py':'f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7'
}
for file,expected in PINS.items():
    if sha256((HERE/file).read_bytes()).hexdigest()!=expected:
        raise ValueError('model binding mismatch')
import stem

ARMS=('hia48','f64','no_theta','theta_only','reset','zero','static_positions','no_repeat',
      'no_orbit','ignore_after','dt0.5','dt1.35','dt1.65','dt3')


def parameters():
    """Compile sparse positive group gates to dense threshold rows once, without examples."""
    config=json.loads((HERE/'WEIGHTS.json').read_bytes())
    words=config['vocabulary']
    width=len(words)
    role_names=sorted(set(config['roles']))
    roles=np.eye(len(role_names))[list(map(role_names.index,config['roles']))]
    accepts=np.zeros((len(config['templates']),4,len(role_names)))
    for j,pattern in enumerate(config['templates']):
        for t,c in enumerate(pattern[::-1]):
            accepts[j,t,role_names.index(c)]=1.
    target=np.zeros((width,len(config['outputs'])))
    for i,j in enumerate(config['action_selector']):
        if j>=0:
            target[i,j]=1.
    gates=[]
    bias=[]
    selectors=[]
    for outer in config['outer_requires']:
        for orbit in config['orbit_requires']:
            for op in config['steps']:
                # OR within a row's role group, AND across disjoint grammar roles.
                groups=[x for x in [outer,orbit,op['require'],op['content']] if x]
                row=np.zeros(width)
                for group in groups:
                    row[group]+=1.
                gates.append(row)
                bias.append(config['threshold_gap']-len(groups))
                m=np.zeros_like(target)
                m[op['content']]=target[op['content']]
                selectors.append(m)
    return config,dict(token=np.eye(width),roles=roles,accept=accepts,gate=np.asarray(gates),
            bias=np.asarray(bias),action=np.asarray(selectors),connector=np.array(config['connector'],float),
            feature=np.array(config['clock']['feature_weights']),cuts=np.array(config['clock']['cutoffs']))


class Program:
    """A local evaluator with a bounded cache of numeric primitives, never command answers."""
    def __init__(self,arm='hia48'):
        if arm not in ARMS:
            raise ValueError('unknown model')
        self.arm=arm
        self.cfg,w=parameters()
        self.words={x:i for i,x in enumerate(self.cfg['vocabulary'])}
        self.size=len(self.words)
        self.calendar=self.cfg['clock']
        self.dt=float(arm[2:]) if arm.startswith('dt') else self.calendar['dt']
        if arm=='theta_only':
            w['feature'][:2]=0
        if arm=='no_theta':
            w['feature'][2]=0
        if arm=='no_repeat':
            w['bias'].reshape(3,4,3)[1:]=-100.
        if arm=='no_orbit':
            w['bias'].reshape(3,4,3)[:,1:]=-100.
        if arm=='ignore_after':
            w['connector']=abs(w['connector'])
        self.w=w
        for x in w.values():
            x.flags.writeable=False
        self.cache={}
        self.calls=0
        self.order_errors=0
        self.evaluations=0
        self.margin=float('inf')
        self.levels={}

    def _terminal(self,ids):
        # The neural readout sees only the terminal state; no tap into intermediate positions.
        n,t=ids.shape
        drives=self.calendar['amplitude']*self.w['token'][ids]
        if self.arm=='zero':
            return np.zeros((n,self.size))
        if self.arm=='reset':
            drives=drives[:,-1:]
        backend='hia48' if self.arm=='hia48' else 'f64'
        both=np.concatenate((drives,-drives))
        z,calls=stem.recurrent(both,backend=backend,dt=self.dt,use_theta=self.arm!='no_theta')
        self.calls+=int(calls)
        delta=(z[:n,-1]-z[n:,-1]).reshape(n,-1,self.size)
        return np.einsum('bkc,k->bc',delta,self.w['feature'][:delta.shape[1]])

    def _slots(self,ids):
        n,t=ids.shape
        expected=np.zeros((n,4,self.size))
        expected[:,:t]=self.w['token'][ids[:,::-1]]
        if self.arm=='static_positions':
            # The explicit four-slot shift register is a deliberately strong static control.
            return expected
        value=self._terminal(ids)
        distance=value[...,None]-self.w['cuts']
        self.margin=min(self.margin,float(np.min(abs(distance))))
        count=(distance>0).sum(axis=2)
        decoded=(count[:,None,:]==np.arange(4,0,-1)[None,:,None]).astype(float)
        self.order_errors+=int(np.sum(np.any(expected!=decoded,axis=(1,2))))
        for j in range(t):
            measured=value[np.arange(n),ids[:,t-j-1]]
            key=(t,j)
            lo,hi=self.levels.get(key,(float('inf'),-float('inf')))
            self.levels[key]=(min(lo,float(measured.min())),max(hi,float(measured.max())))
        return decoded

    def _compile(self,keys):
        ids=np.array(keys,int)
        n,t=ids.shape
        slots=self._slots(ids)
        self.evaluations+=n
        w=self.w
        sums=slots.sum(axis=2)
        formed=np.all(sums==(np.arange(4)<t),axis=1)
        roles=slots@w['roles']
        gram=np.all(roles[:,None,:,:]==w['accept'][None,:,:,:],axis=(2,3)).any(axis=1)
        active=slots.sum(axis=1)
        gate=(active@w['gate'].T+w['bias'])>0
        actions=np.einsum('bw,jwk->bjk',active,w['action'])
        routes=active@w['connector']
        for i,key in enumerate(keys):
            output=None
            if formed[i] and gram[i]:
                tokens=actions[i,gate[i]]
                if 1<=len(tokens)<=24 and np.all(tokens.sum(axis=-1)==1):
                    output=tuple(self.cfg['outputs'][int(x)] for x in tokens.argmax(axis=-1))
            elif formed[i] and t==1 and abs(routes[i])==1:
                output=int(routes[i])
            self.cache[key]=output

    def _groups(self,text):
        if type(text) is not str or len(text)>1800 or not text.isascii():
            return None
        seq=text.split()
        if not 1<=len(seq)<=self.cfg['max_tokens']:
            return None
        try:
            coded=[self.words[x] for x in seq]
        except KeyError:
            return None
        groups=[]
        start=0
        for j,k in enumerate(coded):
            if self.w['connector'][k]!=0:
                if not 1<=j-start<=4:
                    return None
                groups.extend((tuple(coded[start:j]),(k,)))
                start=j+1
        if not 1<=len(seq)-start<=4 or len(groups)//2>=self.cfg['max_clauses']:
            return None
        groups.append(tuple(coded[start:]))
        # A role cannot occur twice within a well-formed clause. Reject duplicate tokens
        # before applying the single-pulse physical response bound.
        if any(len(g)!=len(set(g)) for g in groups):
            return None
        return groups

    def predict(self,texts):
        batch=[self._groups(x) for x in texts]
        missing={k for row in batch if row is not None for k in row if k not in self.cache}
        for size in range(1,5):
            keys=sorted(k for k in missing if len(k)==size)
            for start in range(0,len(keys),256):
                self._compile(keys[start:start+256])
        results=[]
        for row in batch:
            if row is None:
                results.append(None)
                continue
            items=[self.cache[k] for k in row]
            if any(type(a) is not tuple for a in items[::2]) or any(type(a) is not int for a in items[1::2]):
                results.append(None)
                continue
            queue=deque([items[0]])
            for route,part in zip(items[1::2],items[2::2]):
                (queue.append if route>0 else queue.appendleft)(part)
            results.append(tuple(x for part in queue for x in part))
        return results

    def audit(self):
        return dict(ordered_channels=self.size,unique_numeric_inputs=self.evaluations,
            hia_lerp_calls=self.calls,position_errors=self.order_errors,
            threshold_margin=None if not np.isfinite(self.margin) else round(self.margin,12),
            parameters=sum(x.size for x in self.w.values()),
            weight_sha256=stem.fingerprint(*self.w.values()))


def predict(text,arm='hia48'):
    return Program(arm).predict([text])[0]
