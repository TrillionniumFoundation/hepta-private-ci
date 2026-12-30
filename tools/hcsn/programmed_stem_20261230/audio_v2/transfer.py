"""Speaker-disjoint editor selection and new-utterance evaluation for FSDD."""
import base64
import hashlib
import io
from itertools import product
import json
from pathlib import Path
import sys
import wave
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import audio_cell as v1
import stem

GROUPS = ('theo','yweweler')
CONTROL = ('full','raw','attention','reset','no_theta','no_projection')
TUNE = list(product((.25,.5,.75,1.),(.75,1.),(.5,1.),(False,True),(0.,.05,.5)))
UPDATE = list(product((8,2),(0.,.25,.5,1.)))
sha = v1.sha


def check(condition):
    if not condition:
        raise ValueError('audio transfer evidence mismatch')


def stamp():
    return dict(transfer=sha(Path(__file__).read_bytes()),
                protocol=sha((HERE/'PROTOCOL_ZH.md').read_bytes()),
                v1=v1.stamp(), v1_lock=sha(v1.LOCK.read_bytes()),pins=v1.PINS)


def order(name):
    return sha(('audio-causal-v2:'+name).encode())


def names_for(s):
    names=[]
    for digit in range(10):
        key=lambda n:sha(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode())
        names+=sorted((f'{digit}_{s}_{j}.wav' for j in range(50)),key=key)[2:10]
    return sorted(names,key=order)


def read_new(folder,pins,s):
    names=names_for(s)
    x=np.zeros((80,4096),np.float32)
    lengths=np.empty(80,np.int32)
    for i,n in enumerate(names):
        b=(folder/n).read_bytes()
        tag=hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()
        check(pins[n]==(len(b),tag))
        with wave.open(io.BytesIO(b)) as w:
            check((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,8000,'NONE'))
            lengths[i]=min(w.getnframes(),4096)
            z=np.frombuffer(w.readframes(4096),'<i2')
            check(len(z)==lengths[i])
            x[i,:len(z)]=z.astype(np.float32)/32768
    return x,lengths


def encode(d,scale,coef,arm='full'):
    paired=np.concatenate([scale*d,d-coef*d.mean(1,keepdims=True)],2).clip(-1,1)
    if arm=='raw':
        h=paired
    elif arm=='attention':
        h=stem.attention(paired)
    elif arm=='no_theta':
        h=stem.recurrent(paired,use_theta=False)[0]
    else:
        if arm=='reset':
            paired=paired.reshape(-1,1,32)
        h=stem.recurrent(paired)[0]
        b,a,t=np.split(h,3,axis=2)
        h=np.concatenate([.5*(b+t),a],axis=2)
    return h.reshape(len(d),-1)


def fit(h,y,alpha,project,ridge):
    center=h.mean(0)
    scale=np.maximum(h.std(0),1e-6)**alpha
    z=(h-center)/scale
    means=z.reshape(-1,20,z.shape[1]).mean(1)
    q=np.empty((0,z.shape[1]))
    if project:
        _,sigma,v=np.linalg.svd(means,full_matrices=False)
        q=v[sigma>1e-8]
    x=v1.unit(z-(z@q.T)@q)
    target=np.eye(10)[y]-.1
    if ridge:
        beta=target.T@np.linalg.solve(x@x.T+ridge*np.eye(len(x)),x)
    else:
        beta=v1.unit(target.T@x)
    w=np.vstack((center,scale,beta-(beta@q.T)@q)).astype('<f4')
    check(np.isfinite(w).all() and (w[1]>0).all())
    actual_means=((h-w[0])/w[1]).reshape(-1,20,z.shape[1]).mean(1)
    return w,dict(rank=len(q),max_group_dot=float(abs(actual_means@w[2:].T).max()))


class BiasEditor:
    """An episode's sole mutable parameters. No label or future sample passed."""
    def __init__(self,k,gamma,bound):
        check((k,gamma) in UPDATE and np.isfinite(bound) and bound>0)
        self.k,self.gamma,self.bound=k,gamma,bound
        self.total=np.zeros(10)
        self.count=0

    def bias(self):
        return -self.gamma*self.total/(self.k+self.count)

    def predict_then_edit(self,row):
        check(row.shape==(10,) and np.isfinite(row).all() and abs(row).max()<=self.bound+1e-12)
        b=self.bias()
        out=row+b
        self.total+=row
        self.count+=1
        post=self.bias()
        check(abs(post).max()<=self.gamma*self.bound*self.count/(self.k+self.count)+1e-12)
        check(abs(post-b).max()<=2*self.gamma*self.bound/(self.k+self.count)+1e-12)
        return out


def stream(logits,rule,bound):
    editor=BiasEditor(*rule,bound)
    return np.stack([editor.predict_then_edit(row) for row in logits]),editor.bias()


def train_data(root):
    x,l,y,m=v1.read_split(root,'fit')
    check(m['pcm_sha256']==json.loads(v1.LOCK.read_text())['train']['pcm_sha256'])
    check(m['lengths_sha256']==json.loads(v1.LOCK.read_text())['train']['lengths_sha256'])
    return v1.drives(x,l),y,m


def folds(h,y,spec):
    names=v1.names_for('fit')
    for s in range(4):
        val=np.arange(len(y))//20==s
        idx=np.array(sorted(np.flatnonzero(val),key=lambda i:order(names[i])))
        w,_=fit(h[~val],y[~val],*spec[2:])
        yield v1.score(h[idx],w),y[idx],float(np.linalg.norm(w[2:].astype(float),axis=1).max())


def controls(d,y,spec):
    weights={}
    diag={}
    for arm in CONTROL:
        w,a=fit(encode(d,*spec[:2],arm),y,spec[2],spec[3] and arm!='no_projection',spec[4])
        weights[arm]=w
        diag[arm]=dict(sha256=sha(w.tobytes()),width=w.shape[1],**a)
    return weights,diag


def best(rows):
    return max(range(len(rows)),key=lambda i:(sum(rows[i]),min(rows[i]),-i))


def freeze(root,out):
    d,y,meta=train_data(root)
    states={}
    counts=[]
    for spec in TUNE:
        config=spec[:2]
        if config not in states:
            states[config]=encode(d,*config)
        counts.append([int((a.argmax(1)==b).sum()) for a,b,_ in folds(states[config],y,spec)])
    spec=TUNE[best(counts)]
    f=list(folds(states[spec[:2]],y,spec))
    adaptive=[[int((stream(a,r,L)[0].argmax(1)==b).sum()) for a,b,L in f] for r in UPDATE]
    rule=UPDATE[best(adaptive)]
    weights,diag=controls(d,y,spec)
    orig=v1.representation(d,'full')[0]
    prev=[]
    for i in range(4):
        m=np.arange(80)//20==i
        logits=v1.score(orig[m],v1.edit(orig[~m],y[~m]))
        prev.append(int((logits.argmax(1)==y[m]).sum()))
    active=weights['full']
    limit=float(np.linalg.norm(active[2:].astype(float),axis=1).max())
    old=set(v1.names_for('test')+v1.names_for('validation')+v1.names_for('fit'))
    for s in GROUPS:
        check(len(set(names_for(s))-old)==80)
    out.mkdir(exist_ok=True,parents=True)
    artifact=dict(shape=active.shape,format='12 x 512 f32le, mean scale and ten projected prototypes',
                  payload=base64.b64encode(zlib.compress(active.tobytes(),9)).decode())
    v1.write_once(out/'weights.json',artifact)
    lock=dict(schema='hepta.fsdd.transfer.v2',sources=stamp(),training=meta,summary=diag,
              candidate_order='scale,center,alpha,project,ridge',selected=spec,
              development=dict(folds=counts,v1=prev,v2=counts[best(counts)],
                               adaptive=adaptive,causal=adaptive[best(adaptive)]),
              rule=rule,row_norm_bound=limit,ledger_sha256=sha((out/'weights.json').read_bytes()),
              ordered_inputs_sha256={s:sha('\n'.join(names_for(s)).encode()) for s in GROUPS})
    v1.write_once(out/'LOCK.json',lock)
    print(spec,counts[best(counts)],rule,adaptive[best(adaptive)],diag['full'])


def load(out):
    lock=json.loads((out/'LOCK.json').read_text())
    check(lock['sources']==stamp())
    raw=(out/'weights.json').read_bytes()
    check(sha(raw)==lock['ledger_sha256'])
    weights=zlib.decompress(base64.b64decode(json.loads(raw)['payload'],validate=True))
    check(sha(weights)==lock['summary']['full']['sha256'])
    w=np.frombuffer(weights,dtype='<f4').reshape(12,512)
    return lock,w


def logits(x,lengths,out=HERE):
    lock,w=load(Path(out))
    return v1.score(encode(v1.drives(x,lengths),*lock['selected'][:2]),w)


def counts_for(p,y):
    correct=p==y
    return dict(correct=int(correct.sum()),digit_counts=np.bincount(y[correct],minlength=10).tolist(),
                sha256=sha(p.astype('u1').tobytes()))


def comparison(a,b,y):
    return dict(first_only=int(((a==y)&(b!=y)).sum()),second_only=int(((b==y)&(a!=y)).sum()))


def evaluate(root,out,folder,pins_file):
    lock,w=load(out)
    spec,rule=lock['selected'],lock['rule']
    d,y,m=train_data(root)
    weights,diag=controls(d,y,spec)
    check(np.array_equal(weights['full'],w) and diag==lock['summary'])
    pin_bytes=pins_file.read_bytes()
    check(sha(pin_bytes)==v1.PINS)
    pins={n:(nbytes,blob) for n,nbytes,blob in json.loads(pin_bytes)['records']}
    rows={}
    for s in GROUPS:
        names=names_for(s)
        check(sha('\n'.join(names).encode())==lock['ordered_inputs_sha256'][s])
        x,l=read_new(folder,pins,s)
        events=v1.drives(x,l)
        scores={a:v1.score(encode(events,*spec[:2],a),v) for a,v in weights.items()}
        scores['v1']=v1.logits(x,l)
        fixed=scores['full']
        check(np.array_equal(fixed,logits(x,l,out)))
        updated,bias=stream(fixed,rule,lock['row_norm_bound'])
        scores['causal']=updated
        prefix,_=stream(fixed[:41],rule,lock['row_norm_bound'])
        check(np.array_equal(prefix,updated[:41]))
        check(np.array_equal(stream(fixed,(8,0.),lock['row_norm_bound'])[0],fixed))
        pred={a:v.argmax(1) for a,v in scores.items()}
        truth=np.array([int(n[0]) for n in names])
        rows[s]=dict(rows=len(x),pcm_sha256=sha(x.astype('<f4').tobytes()),post_bias=bias.tolist(),
                     lengths_sha256=sha(l.astype('<i4').tobytes()),
                     prefix_41_equal=True,zero_edit_restores=True,
                     results={a:counts_for(p,truth) for a,p in pred.items()},
                     full_vs_v1=comparison(pred['full'],pred['v1'],truth),
                     causal_vs_full=comparison(pred['causal'],pred['full'],truth))
    totals={a:sum(row['results'][a]['correct'] for row in rows.values()) for a in pred}
    def wins(a,b):
        return all(row['results'][a]['correct']>row['results'][b]['correct'] for row in rows.values())
    result=dict(schema='hepta.fsdd.transfer-results.v2',lock_sha256=sha((out/'LOCK.json').read_bytes()),
                numpy=np.__version__,groups=rows,totals=totals,strict_static_improvement=wins('full','v1'),
                strict_causal_improvement=wins('causal','full'),general_RSI_demonstrated=False)
    v1.write_once(out/'RESULTS.json',result)
    print(totals)


if __name__=='__main__':
    phase,*paths=sys.argv[1:]
    {'freeze':freeze,'evaluate':evaluate}[phase](*map(Path,paths))
