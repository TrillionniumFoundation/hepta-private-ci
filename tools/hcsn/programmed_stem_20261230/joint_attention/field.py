"""Read only the actual output operators. No decoded stream enters compilation."""
import json,math,sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
UP=HERE.parent/'joint_scale'
sys.path[:0]=[str(UP),str(HERE.parent/'story_attention')]
from geometry import Layout,h,C,ASK,ETA,HEADS,bank,sig
from model import rms,softmax,DT,EPS

if not __debug__:
    raise RuntimeError('assertions required')


def report(key,kind):
    return json.loads((UP/(kind+'_'+key+'.json')).read_bytes())


def events(g,idx):
    return np.stack(np.split(g.pairs(np.asarray(idx)),2),axis=1)


def check(g,x):
    assert type(x) is np.ndarray and x.ndim==3 and x.shape[-1]==32 and x.dtype==DT
    assert 2<=x.shape[1]<=5 and len(x)>0
    src=np.zeros(x.shape[:2],bool)
    for row in g.source:
        src|=(x==row).all(-1)
    query=np.zeros(32,DT)
    query[ASK]=query[g.tags]=1
    ask=(abs(x)==query).all(-1)
    assert np.all(src|ask) and np.all(src[:,0]) and np.all(ask[:,-1])


def decode(x,axes):
    return (x[:,axes]>0).astype('i8')@(1<<np.arange(len(axes)))


def latest(g,x):
    # The host-side recency rule. Silent on nonconforming inputs only if checked first.
    match=x@g.source.astype(DT).T
    time=match.max(2)>.5
    pos=x.shape[1]-1-time[:,::-1].argmax(1)
    row=match[np.arange(len(x)),pos]
    return row.argmax(1),pos


class Field:
    def __init__(self,folder,key):
        g=self.g=Layout(key)
        self.folder=Path(folder)
        self.ref=report(key,'WRITE')
        m=(self.folder/key/'manifest.json').read_bytes()
        assert h(m)==self.ref['manifest']
        self.meta=json.loads(m)
        assert tuple(self.meta['metadata']['order'])==HEADS
        self.catalog={r['name']:r for r in self.meta['tensors']}
        self.used=set()
        self.reader=np.vstack([self.tensor('heads.'+k+'.weight') for k in HEADS])
        assert not np.hstack([self.tensor('heads.'+k+'.bias') for k in HEADS]).any()
        assert np.max(abs(self.reader.astype('f8')@self.reader.T*ETA**2-np.eye(C)))<1e-6
        self.kernel=np.empty((g.L,g.N,128,C),DT)
        self.content=np.empty_like(self.kernel)
        self.distance=0.
        for i in range(g.L):
            out=self.tensor('blocks.'+str(i)+'.out.weight')
            assert not self.tensor('blocks.'+str(i)+'.out.bias').any()
            self.kernel[i]=self.contract(out)
            raw=g.U@self.kernel[i].reshape(g.N,-1)*(128/129)
            self.distance=max(self.distance,float(abs(abs(raw)-1).max()))
            self.content[i]=np.sign(raw.reshape(g.N,128,C))
        assert self.distance<1.e-4
        assert h((self.content>0).astype('u1').tobytes())==self.meta['metadata']['target']

    def tensor(self,name):
        self.used.add(name)
        entry=self.catalog[name]
        assert entry['dtype']=='<f4'
        values=np.empty(entry['numel'],dtype=DT)
        cursor=0
        for chunk in entry['chunks']:
            assert cursor==chunk['offset']
            b=(self.folder/self.g.key/chunk['file']).read_bytes()
            n=chunk['count']
            assert len(b)==chunk['file_bytes']==128+4*n and h(b)==chunk['sha256']
            assert b[:6]==b'\x93NUMPY'
            values[cursor:cursor+n]=np.frombuffer(b,DT,n,128)
            cursor+=n
        assert cursor==values.size and h(memoryview(values).cast('B'))==entry['payload_sha256']
        return values.reshape(entry['shape'])

    def contract(self,out):
        g=self.g
        return ((self.reader.astype('f8')@out)/math.sqrt(g.L)).T.reshape(g.N,128,C).astype(DT)

    def reference(self):
        g=self.g
        manifest=report(g.key,'PROJECT')
        raw=(self.folder/('project'+g.key+'.f32')).read_bytes()
        assert h(raw)==manifest['score']
        y=np.frombuffer(raw,DT).reshape(g.numtypes*g.W,C)
        u=(self.folder/('read'+g.key+'.u8')).read_bytes()
        assert h(u)==manifest['target']==self.meta['metadata']['target']
        assert (y[:g.I]>0).astype('u1').tobytes()==u==(self.content>0).astype('u1').tobytes()
        assert abs(y[:g.I]).min()>.90 and abs(y[g.I:]).max()<.01
        return y

    def probes(self):
        g=self.g
        spec=report(g.key,'PROBE')
        t=np.arange(g.numtypes*g.N)
        ix=t*128+(23*(t//g.N)+67*(t%g.N)+3)%128
        raw=(self.folder/('probe'+g.key+'.f32')).read_bytes()
        assert h(raw)==spec['scores'] and h(ix.astype('<i4').tobytes())==spec['ids']
        return ix,np.frombuffer(raw,DT).reshape(len(ix),C)


class Reduced:
    """Shared recurrence with nominal timing law, selecting the terminal layer on host."""
    def __init__(self,field,borrow=False):
        g=self.g=field.g
        self.payload=field.kernel if borrow else field.kernel.copy()
        self.drive=(.8*g.source.T).astype(DT)
        self.gate=(math.log(128)*bank.CODES.T).astype(DT)
        self.coeff=np.array([g.tb,.25,.05,.95,-6*math.log(128)],DT)

    def __call__(self,x,reset=False):
        g=self.g
        if reset:
            _,pos=latest(g,x)
            x=np.stack((x[np.arange(len(x)),pos],x[:,-1]),1)
        b=a=np.full((len(x),g.N),.5,DT)
        base,m,lo,span,bias=self.coeff
        for drive in (x@self.drive).transpose(1,0,2):
            b,a=bank.step(drive,lo+span*sig(base+m*drive),b,a)
        u=6*(b-.375)
        q=sig(x[:,-1,ASK]@self.gate+bias)
        tags=decode(x[:,-1],g.tags)
        ans=np.zeros((len(x),C),DT)
        for i in np.unique(tags):
            if i>=g.L:
                continue
            idx=np.flatnonzero(tags==i)
            a=(u[idx]@self.payload[i].reshape(g.N,-1)).reshape(-1,128,C)
            ans[idx]=np.einsum('bqc,bq->bc',a,q[idx])
        return ans


class Direct:
    def __init__(self,field,packed=False,borrow=False):
        self.g=field.g
        self.packed=packed
        self.payload=(np.packbits(field.content>0,bitorder='little') if packed
                      else field.content.reshape(-1,C))
        if not packed and not borrow:
            self.payload=self.payload.copy()

    def __call__(self,x):
        g=self.g
        tag=decode(x[:,-1],g.tags)
        slot=decode(x[:,-1],ASK)
        src,_=latest(g,x)
        ix=tag*g.W+128*src+slot
        valid=ix<g.I
        ix=np.minimum(ix,g.I-1)
        if self.packed:
            bits=ix[:,None]*C+np.arange(C)
            scores=((self.payload[bits//8]>>(bits%8))&1).astype(DT)*2-1
        else:
            scores=self.payload[ix]
        scores[~valid]=0
        return scores
