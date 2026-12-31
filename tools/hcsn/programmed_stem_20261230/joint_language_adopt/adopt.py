"""Sealed source-local edits. Parent references and model selection live on this host."""
from pathlib import Path
from hashlib import sha256
from dataclasses import dataclass
import os, sys, json, tempfile

D=Path(__file__).resolve().parent
E=D.parent
B=E/'joint_books'
J=E/'joint_story_hia'
sha=lambda x:sha256(x).hexdigest()
blob=lambda x:json.dumps(x,sort_keys=True,indent=1,allow_nan=False).encode()+b'\n'
RG=(D/'REGISTER.json').read_bytes()
if not __debug__ or sha(RG)!='a45b564eff363643731be11309fe167a383df781b12e53f588422b6a48220c17':
    raise RuntimeError('debug mode and agreed registration required')
REG=json.loads(RG)
NAMES=tuple(str(w['id']) for w in REG['windows'])
KEYS=('brier','nll','accuracy')
WINDOW={str(w['id']):w for w in REG['windows']}
VERSIONS=json.loads((B/'BOOKS.json').read_bytes())
FILES=('PLAN_ZH.md','REGISTER.json','edit.hepta','native_adopt.py','adopt.py','decide.py','score.py')


def setup(work):
    os.environ.update(TMPDIR=str(D),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    tempfile.tempdir=str(D)
    for key,value in REG['pins'].items():
        assert sha((E/key).read_bytes())==value
    sys.path[:0]=[str(J),str(B),str(D)]
    global v,np,radix,acquire,smooth,sp,na
    import verify as v
    ref=v.admitted(work)
    import numpy as np, radix, acquire, smooth, sparse_read as sp
    import native_adopt as na
    assert list(ref['edits'])==list(map(str,REG['models']))
    assert list(map(str,acquire.IDS))==list(NAMES)
    assert np.dtype(na.ROW)==sp.ROW
    return ref


def select(work,name,part):
    # Files are verified and decoded according to the pinned edition. Only the designated slice escapes.
    w=WINDOW[name]
    raw=(work/'books31'/(name+'.txt')).read_bytes()
    assert sha(raw)==VERSIONS[name]['file']
    body=acquire.book(raw)
    n=len(body)
    assert n==w['bytes'] and sha(body)==VERSIONS[name]['book']
    mid=(n-32769)//2
    start=mid+32769+4096
    left=64*((7*start+(NAMES.index(name)+1)*(n-20483-start))//448)
    assert mid+32769<left and left+20483<=n
    assert w['middle']==[mid,mid+32769]
    for tag,num in zip(('observe','approve','blind'),REG['targets']):
        assert w[tag]==[left,left+num+1]
        left+=num+1
    lo,hi=w[part]
    return body[lo:hi]


def batch(clock,sequence):
    x=np.frombuffer(sequence,'u1')
    n=np.tile(np.arange(1,65),(len(x)-1)//64)
    heads=x[:-1].reshape(-1,64)
    keys,state=clock.contexts(heads)
    direct=radix.direct(heads)
    assert np.array_equal(keys,direct)
    return (x[:-1],x[1:].astype('i8'),n,keys),dict(context=sha(keys.tobytes()),state=state)


def raw_join(*images):
    # Host-only direct control. Stable counting independent from HIA open addressing / pair reduction.
    r=np.concatenate([np.frombuffer(x,sp.ROW,offset=4) for x in images])
    z=r[np.lexsort((r['column'],r['history'],r['order']))]
    different=np.logical_or.reduce([z[key][:-1]!=z[key][1:] for key in ('order','history','column')])
    i=np.r_[0,1+np.flatnonzero(different)]
    out=z[i]
    total=np.add.reduceat(z['value'].astype('u8'),i)
    assert total.max()<=100352
    out['value']=total
    return b'COL1'+out.tobytes()


def shift_weights(seq):
    x=np.frombuffer(seq,'u1')
    keys=radix.direct(x[:-1].reshape(-1,64))
    return sp.weights(keys,np.tile(np.arange(1,65),keys.shape[1]//64),x[1:])


def parent(work,name,ref):
    data=(work/'story31'/'fit01'/(name+'.col')).read_bytes()
    assert sha(data)==ref['edits'][name]['file']
    assert na.checked(np.frombuffer(data,sp.ROW,offset=4),51200)==data
    return data


@dataclass(frozen=True)
class Patch:
    source:str
    slot:int
    data:bytes


def combine(k,name,parts,expected):
    if len(parts)!=2 or {(a.source,a.slot) for a in parts}!={(name,0),(name,1)}:
        raise ValueError('segments')
    for a in parts:
        if sha(a.data)!=expected[a.slot]:
            raise ValueError('content')
    return k.combine(parts[0].data,parts[1].data,8192)


def rejects(f,*args):
    try:
        f(*args)
    except ValueError:
        return True
    raise AssertionError('expected rejection')


def branches(k,clock,work):
    receipt={}
    delta={}
    direct={}
    for name in NAMES:
        observation=select(work,name,'observe')
        (_,y,n,key),record=batch(clock,observation)
        left,right=segments=(observation[:4097],observation[4096:])
        # Each leaf sees only its own observed transitions. No gate rows or blind targets.
        parts=[Patch(name,i,k.observe(z)) for i,z in enumerate(segments)]
        expected=[sha(shift_weights(z)) for z in segments]
        delta[name]=combine(k,name,parts,expected)
        direct[name]=shift_weights(observation)
        assert delta[name]==combine(k,name,parts[::-1],expected)==direct[name]==sp.weights(key,n,y)
        a,b=parts
        bad=b.data[:-1]+bytes([b.data[-1]^1])
        for x in [a,Patch('unknown',1,b.data),Patch(name,1,bad),Patch(name,1,a.data)]:
            rejects(combine,k,name,[a,x],expected)
        assert sha(left+right[1:])==sha(observation)
        receipt[name]=dict(**record,observations=sha(observation),segments=expected,
            merged=sha(delta[name]),bytes=len(delta[name]),exact_direct=True,order_invariant=True,rejected=4)
    return delta,direct,receipt


def pooled(k,old,deltas):
    def sequence(order):
        active=old
        for i,label in enumerate(order,1):
            active=k.combine(active,deltas[label],51200+8192*i)
        return active
    result=sequence(NAMES)
    assert result==sequence(reversed(NAMES))==raw_join(old,*deltas.values())
    return result


class Owner:
    """A trusted local router. Snapshot authorization is an input, never inferred from bytes alone."""
    def __init__(self,baseline,table):
        self.epoch=0
        self.parent=baseline
        self.rules=table.copy()
        self.local={}

    def stage(self,expected,name,source,root,candidate):
        if (expected!=self.epoch or name!=source or root!=sha(self.parent)
                or self.rules.get(name)!=(sha(candidate),True) or name in self.local):
            raise ValueError('no local grant')
        self.local[name]=candidate
        self.epoch+=1

    def read(self,expected,name,scope):
        if expected!=self.epoch or name!=scope or (name!='parent' and name not in self.rules):
            raise ValueError('wrong read binding')
        return self.local.get(name,self.parent)

    def withdraw(self,expected,name):
        if expected!=self.epoch or name not in self.local:
            raise ValueError('not active')
        del self.local[name]
        self.epoch+=1


def means(items):
    rows=list(items)
    return {metric:float(np.mean([k[metric] for k in rows])) for metric in KEYS}


def difference(x,y):
    return {metric:x[metric]-y[metric] for metric in KEYS}


def local(gap):
    return bool(gap['brier']<=-REG['local']['min_brier_gain'] and gap['nll']<=REG['local']['max_nll_loss'])


def global_decision(gaps,old):
    tolerances=REG['global_old_validation']
    conditions=dict(no_book_lost=all(max(d['brier'],d['nll'])<=0 for d in gaps),
        mean_gate=means(gaps)['brier']<=-REG['local']['min_brier_gain'],
        old_brier=old['brier']<=tolerances['max_brier_loss'],old_nll=old['nll']<=tolerances['max_nll_loss'])
    return dict(reasons=conditions,approved=all(conditions.values()))


class Model:
    def __init__(self,raw,c,extras=False):
        from types import SimpleNamespace
        self.raw=raw
        blocks=sp.restore(raw,sha(raw))
        kn=smooth.continuation(blocks,8)
        self.kn=smooth.Model(kn,SimpleNamespace(original=c,discount=.75))
        self.compiled=b'COL1'+np.concatenate(kn).tobytes()
        self.identity=dict(raw=sha(raw),kn8=sha(self.compiled),raw_bytes=len(raw),kn_bytes=len(self.compiled))
        if extras:
            self.wb=sp.Sparse(blocks,c.alpha)
            b=blocks[1]
            bi=np.full((256,256),c.alpha)
            bi[b['history'],b['column']]+=b['value']
            self.bi=bi/bi.sum(axis=1,keepdims=True)

    def assess(self,data,aux=(),k=None):
        x,y,n,keys=data
        stats={m:sp.Summary() for m in ('kn8',*aux)}
        if k:
            frame=na.frame(self.compiled,k.program)
            audit=Audit()
        for i in range(0,len(y),448):
            z=slice(i,i+448)
            p=self.kn.conditional(keys[:,z],n[z])[0]
            stats['kn8'].add(p,y[z])
            if k:
                buf=k.predict(frame,n[z],x[z])
                hist=keys[:,z][np.minimum(8,n[z])-1,np.arange(len(n[z]))]
                assert np.array_equal(buf[:,258],hist)
                audit.add(buf,p,y[z])
            if 'bi' in aux:
                stats['bi'].add(self.bi[keys[0,z]],y[z])
            if 'wb8' in aux:
                for order,q,_ in self.wb.predict(keys[:,z],n[z],(4,8) if 'wb4' in aux else (8,)):
                    stats['wb'+str(order)].add(q,y[z])
        result={m:v.finish() for m,v in stats.items()}
        if k:
            result['native']=audit.finish()
        return result


class Audit:
    def __init__(self):
        self.top=self.shift=self.count=self.possible=0
        self.b=self.l=self.maxerr=self.mass=0.
        self.h=sha256()

    def add(self,buf,real,y):
        q=buf[:,:256].astype('f8')/na.Q
        self.h.update(buf.tobytes())
        real=real*(1-1e-6)+1e-6/256
        self.count+=len(y)
        self.maxerr=max(self.maxerr,float(abs(q-real).max()))
        self.mass=max(self.mass,float(abs(q.sum(axis=1)-1.).max()))
        assert self.maxerr<2.5/na.Q and np.array_equal(q.argmax(1),buf[:,256])
        self.top+=int((buf[:,256]==y).sum())
        gap=np.partition(buf[:,:256],-2,axis=1)[:,-2:]
        self.possible+=int((gap[:,1]-gap[:,0]<=4).sum())
        self.shift+=int((real.argmax(1)!=buf[:,256]).sum())
        py=q[np.arange(len(q)),y]
        self.b+=float(((q*q).sum(axis=1)+1-2*py).sum())
        self.l-=float(np.log(py).sum())

    def finish(self):
        return dict(count=self.count,accuracy=self.top/self.count,nll=self.l/self.count,
                    brier=self.b/self.count,max_abs=self.maxerr,max_norm_error=self.mass,
                    differences=self.shift,uncertain=self.possible,digest=self.h.hexdigest())

def chapter(work,clock,ref,split):
    lib=v.story.corpus_loader(work/'story31'/'corpus.py')
    chapters,_=lib.load_book(work/'story31'/'source.txt',ref['source'])
    batches=list(lib.evaluation_batches(chapters,lib.SPLITS[split],8,64))
    (x,y,n,hist),receipt=v.story.pack(clock,batches)
    assert receipt==ref['scores'][split]['receipt']
    return x,y,n,hist['clock']


def cached_deltas(k,clock,work,seal):
    ha,di,record=branches(k,clock,work)
    assert record==seal['observed']
    return ha,di
