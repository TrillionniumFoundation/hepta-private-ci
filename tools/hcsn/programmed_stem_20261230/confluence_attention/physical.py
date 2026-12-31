"""Physical F32 reference, matched explicit rules and contract-specific short forms."""
from attention import HERE,DT,L,N,C,Q,R,bipolar,sha,need,ids,address
from pathlib import Path
import sys,json,math
import numpy as np
HOME=HERE.parent
sys.path.insert(0,str(HOME))
from stem_capacity import bank
PINS={
    'parent':('ef6a3048598a3e66577cecf0b1aa985351a71c05ca6d71fcbe33a51dff0c164c',
              'ccd16c5ac9b147b0788a811577af96fb9452291b39696889349ffb11cc525c8d',
              'd9b63714e4ea083b0638e5ed3245ed94ce811b06365f3bfbd462361aec75cfb5'),
    'child':('f5d46c1d181efa7c743912fde02f412ece0d9ccb359dbd2ee3a917fecc82cc12',
             'b9f26c37ed05f1049bbb2c4f832741acd7389cb632520fc972678b7f497c856c',
             'ddf21b373863cae1dde0688dd273f052e8d5e1f7373b415020ce466589af0484')
}


def reference(folder,name):
    f,q=('child.f32','child.u8') if name=='child' else ('logits.f32','decoded.u8')
    raw=(folder/f).read_bytes();code=(folder/q).read_bytes()
    need((sha(raw),sha(code))==PINS[name][1:])
    y=np.frombuffer(raw,DT).reshape(-1,C)
    truth=np.frombuffer(code,'u1').reshape(R,C)
    need(np.array_equal(y[:R]>0,truth) and abs(y[:R]).min()>=.9 and abs(y[R:]).max()<.01)
    return y


def sigma(x):
    p=np.exp(-np.abs(x))
    return np.where(x>=0,1.,p)/(1.+p)


class Hcsn:
    def __init__(self,folder,name):
        root=Path(folder)/name
        raw=(root/'manifest.json').read_bytes()
        need(sha(raw)==PINS[name][0])
        data=json.loads(raw)
        t=self.t={}
        for spec in data['tensors']:
            key=spec['name']
            entry,=spec['chunks']
            path=root/entry['file']
            need(sha(path.read_bytes())==entry['sha256'])
            v=np.load(path,allow_pickle=False,mmap_mode='r').reshape(spec['shape'])
            need(v.dtype==DT and np.isfinite(v).all() and sha(v.tobytes())==spec['payload_sha256'])
            t[key]=np.asarray(v)
        need(len(t)==208 and sum(v.size for v in t.values())==100824092)
        self.counts=data['counts']
        self.heads=data['metadata']['order']
        self.p=np.stack([t[f'blocks.{i}.out.weight'][32:60].reshape(C,N,Q) for i in range(L)])
        self.w=np.ascontiguousarray(self.p.transpose(0,2,3,1))
        self.source=t['blocks.0.drive.weight'][::128,:8].copy()
        self.time=t['blocks.0.time.bias'][::128].copy()
        self.gate=np.stack([t[f'blocks.{i}.gate.weight'][:128,np.r_[12:17,20:27]] for i in range(L)])
        self.bias=t['blocks.0.gate.bias'][:128].copy()
        self.s=np.float32(1/math.sqrt(L))*np.float32(4096)
        self.radial=np.asarray([float(v) for v in bank.G],DT)
        self.amplitudes=bank.factors(1024,L,8)[0]*self.s
        self.hamming=bank.HAM.astype('u1')

    def full(self,x):
        # Raw input events, 208 actual tensors, no integer-address reconstruction.
        def linear(v,key):
            return v@self.t[key+'.weight'].T+self.t[key+'.bias']
        state=linear(x.transpose(1,0,2).reshape(-1,32),'input_projection')
        scale=np.float32(1/math.sqrt(L))
        n=len(x)
        for i in range(L):
            y=state/np.sqrt(np.mean(state*state,axis=1,keepdims=True)+1e-6)
            key=f'blocks.{i}.'
            drive=linear(y,key+'drive')
            dt=.05+.95*sigma(linear(y,key+'time'))
            gate=sigma(linear(y,key+'gate'))
            b=a=np.full((n,1024),.5,DT)
            for k in range(x.shape[1]):
                interval=slice(k*n,(k+1)*n)
                b,a=bank.step(drive[interval],dt[interval],b,a)
                gate[interval]*=6*(b-.375)
            state+=linear(gate,key+'out')*scale
        return np.hstack([linear(state,'heads.'+k)[-n:] for k in self.heads])

    def content(self):
        # No decoded reference flows into these targets.
        return ((self.w.reshape(R,C)>0).astype(DT)*2-1)

    def folded(self):
        # Fold the two event responses but keep all Hamming distances, including off tags.
        b=bank.factors(1024,L,8,np.float64)[0]*(4096/math.sqrt(L))
        output=np.zeros((L,N,Q,C),'f8')
        effective=b@self.p.astype('f8')
        for h in range(6):
            scores=1/(1+np.exp((2*self.hamming.astype('i8')-1)*math.log(128)+28*h))
            a=(effective@scores.T).transpose(0,2,3,1)
            for tag in range(L):
                for row in range(L):
                    if (row^tag).bit_count()==h:output[tag]+=a[row]
        return output.reshape(R,C).astype(DT)

    def state(self,x):
        dt=.05+.95*sigma(self.time)
        a=b=np.full((len(x),8),.5,DT)
        for word in x.transpose(1,0,2):
            u=word/np.sqrt((word*word).sum(axis=1,keepdims=True)/1024+1e-6)
            b,a=bank.step(u[:,:8]@self.source.T,dt,b,a)
        return self.s*6*(b-.375),u

    def active(self,x):
        # State sharing within each source. Compute all 24 gates from the two raw events.
        b,u=self.state(x)
        cue=np.hstack((u[:,12:17],u[:,20:27]))
        gate=sigma(cue@self.gate.reshape(L*Q,12).T+np.tile(self.bias,L))
        gate=gate.reshape(-1,L,Q)
        out=np.zeros((len(x),C),DT)
        for k in range(L):
            act=b[:,:,None]*gate[:,k,None,:]
            out+=act.reshape(len(x),-1)@self.p[k].reshape(C,-1).T
        return out

    def contracted(self,x):
        # Assigned layer only. Precompute identical boundary amplitudes, no precomputed end scores.
        tag,src,q=ids(x)
        b=self.amplitudes[src]
        gate=self.radial[self.hamming[q]]
        y=np.zeros((len(x),C),DT)
        for i in np.unique(tag):
            if i>=L:continue
            choose=tag==i
            basis=b[choose,:,None]*gate[choose,None,:]
            y[choose]=basis.reshape(-1,1024)@self.p[i].reshape(C,-1).T
        return y

    def budget(self):
        return dict(total=self.counts,shared_dynamic=sum(v.size for v in
            (self.p,self.source,self.time,self.gate,self.bias)),frozen_contracted=sum(v.nbytes for v in
            (self.p,self.radial,self.hamming,self.amplitudes)))


class Lookup:
    def __init__(self,content):
        need(content.shape==(R,C) and np.isin(content,[-1,1]).all())
        self.signed=content.astype('i1')
        self.packed=np.packbits((content>0).reshape(-1,56),axis=1,bitorder='little')
        need(self.packed.nbytes==86016)
    def direct(self,x):
        j=address(x)
        valid=j<R
        return self.signed[np.where(valid,j,0)].astype(DT)*valid[:,None]
    def bits(self,x):
        j=address(x)
        valid=j<R
        b=self.packed[np.where(valid,j//2,0)]
        v=np.unpackbits(b,axis=1,bitorder='little').reshape(-1,2,28)[np.arange(len(x)),j%2]
        return (2*v.astype(DT)-1)*valid[:,None]
