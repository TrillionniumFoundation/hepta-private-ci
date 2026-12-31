"""Independent, read-only walk of the tagged V2 parent. No inverse compiler or target bank."""
from kernel import D,E,RANGE,sha
from tier_intent.compile import sources
from stem import advance
from stem_capacity.bank import step
import math,json
import numpy as np

L,W,C=24,1024,28
ROLES=('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')
F32=np.dtype('<f4')


def codes(index,width):
    return ((np.asarray(index)[...,None] >> np.arange(width)) & 1)*2-1


def frozen(parent):
    if parent.name=='parent':path=E/'confluence/BUILT.json'
    elif parent.name=='child':
        path=E/'confluence/CHILD.json'
        assert sha(path.read_bytes())=='ab4ebf88ae5f27e44bf91092310750edca239e5456f67a8b0ebc9e31406ca7c5'
    else:raise ValueError("unknown archive")
    receipt=json.loads(path.read_bytes())
    assert sha((parent/'manifest.json').read_bytes())==receipt['manifest']
    return receipt


def scenarios():
    # A fresh ordinary pair at every layer, then the same pair without reset.
    tags=np.arange(24)
    src=tags%8
    q=(tags*17+3)%128
    def source(row):
        x=np.zeros((len(row),32),dtype=F32)
        x[np.arange(len(row)),row]=1
        return x
    def question(t,v):
        z=np.zeros((len(t),32),dtype=F32)
        z[:,12:17]=codes(t,5)
        z[:,20:27]=codes(v,7)
        return z
    x0,x1=source(src),source((src+1)%8)
    y0,y1=question(tags,q),question((tags+7)%24,q^1)
    z=np.zeros_like(x0)
    chosen=source(np.ones(24,dtype=int))
    ask=question(np.zeros(24,dtype=int),np.full(24,7))
    return np.vstack([x0,y0,x0,y0, x1,y1,x0,y0, z,y0,x0+x1,y0, chosen,ask,chosen,ask]), (tags,src,q)


class Histories:
    def __init__(self,input_weight):
        self.x,self.address=scenarios()
        self.v=self.x@input_weight.T
        self.drift=[]
    def advance(self,i,layer):
        def linear(y,k):
            return y@layer[k+'.weight'].T+layer[k+'.bias']
        assert np.array_equal(self.v[:,:32],self.x)
        norm=np.sqrt(np.mean(self.v*self.v,axis=1,keepdims=True)+1e-6)
        source=np.sqrt(np.mean(self.x*self.x,axis=1,keepdims=True)/32+1e-6)
        active=[i,24+i]
        self.drift.append(float(abs(norm[active]/source[active]-1).max()))
        y=self.v/norm
        def sigmoid(a):
            e=np.exp(-np.abs(a))
            return np.where(a>=0,1.,e)/(1.+e)
        drive=linear(y,'drive')
        dt=.05+.95*sigmoid(linear(y,'time'))
        mix=sigmoid(linear(y,'gate'))
        for start,length in [(0,4),(4,4),(8,2),(10,2),(12,2),(14,2)]:
            a=b=np.full((24,1024),.5,'<f4')
            for t in range(start,start+length):
                sl=slice(24*t,24*(t+1))
                b,a=step(drive[sl],dt[sl],b,a)
                mix[sl]*=6*(b-.375)
        out=linear(mix,'out')
        if i==0:
            # Last 24 copies only: edit a private row, leave the reader and original weights untouched.
            changed=layer['out.weight'][32].copy()
            changed[7]+=np.float32(.014)
            out[-48:,32]=mix[-48:]@changed
        self.v+=np.float32(1/np.sqrt(24))*out
        assert self.v.dtype==F32 and np.isfinite(self.v).all()
    def outcomes(self,heads):
        outputs=np.hstack([self.v@matrix.T for matrix in heads]).reshape(16,24,28)
        return dict(fresh=outputs[1],repeated=outputs[3],other_prefix=outputs[7],
                    missing_source=outputs[9],two_sources=outputs[11],
                    original=outputs[13,0],edited=outputs[15,0])


def read(work,cache,history=True,variant='parent'):
    parent=work/'confluence'/variant
    receipt=frozen(parent)
    _,store=sources(work/'base',cache)
    q=receipt['metadata']
    assert q['authority']=='DENY_ALL' and q['eta']==2**-12 and q['beta']==14
    seen=set()
    tags=[];planes=np.empty((L,C,8,128),dtype=F32)
    tail_l1=[];tail_nonzero=0
    snapshots=[];outside=[]
    with store.CheckpointReader(parent,cache_chunks=1) as checkpoint:
        assert checkpoint.manifest['metadata']==q and checkpoint.manifest['counts']==receipt['counts']
        def get(k,shape):
            spec=checkpoint.tensors[k]
            assert k not in seen and tuple(spec['shape'])==shape
            arr=checkpoint.read_slice(k,0,spec['numel']).reshape(shape)
            assert arr.dtype==F32 and np.isfinite(arr).all()
            assert sha(arr.tobytes())==spec['payload_sha256']
            seen.add(k)
            arr.flags.writeable=False
            return arr
        x=get('input_projection.weight',(W,32))
        assert np.array_equal(x,np.eye(W,32)) and not get('input_projection.bias',(W,)).any()
        if history:hist=Histories(x)
        for i in range(L):
            data={key+'.'+param:get(f'blocks.{i}.'+key+'.'+param,shape) for key in
                  ('drive','time','gate','out') for param,shape in [('weight',(W,W)),('bias',(W,))]}
            for key in ('drive','out'):assert not data[key+'.bias'].any()
            drive=data['drive.weight']
            val=drive[0,0].item()
            assert val==np.float32(.8*math.sqrt(1/W+1e-6))
            assert np.all(drive[np.arange(W),np.arange(W)//128]==val) and np.count_nonzero(drive)==W
            tb=data['time.bias'][0].item()
            assert not data['time.weight'].any() and np.all(data['time.bias']==tb)
            assert tb==np.float32(math.log((.35-.05)/(1.-.35)))
            gate=data['gate.weight']
            rms=math.sqrt(12/W+1e-6)
            tag=int((gate[0,12:17]>0).astype('i8')@(1<<np.arange(5)))
            assert tag==i
            tags.append(tag)
            assert np.count_nonzero(gate)==W*12
            assert np.all(gate[:,12:17]==np.float32(14*rms)*codes(tag,5))
            assert np.all(gate[:,20:27]==np.float32(math.log(128)*rms)*codes(np.arange(W)%128,7))
            assert np.all(data['gate.bias']==np.float32(-6*math.log(128)-5*14))
            out=data['out.weight']
            assert not out[:32].any()
            planes[i]=out[32:60].reshape(C,8,128)
            tail_l1.append(float(np.max(np.sum(abs(out[60:]),axis=1,dtype='f8'))))
            tail_nonzero+=np.count_nonzero(out[60:])
            if history:hist.advance(i,data)
            snapshots.append(sha(planes[i].tobytes()))
            outside.append(sha(out[:32].tobytes()+out[60:].tobytes()))
            del data,out,drive,gate
        heads=[]
        assert tuple(q['order'])==ROLES
        for i,name in enumerate(ROLES):
            matrix=get(f'heads.{name}.weight',(4,W))
            assert np.array_equal(matrix,np.eye(4,W,32+4*i)*4096)
            assert not get(f'heads.{name}.bias',(4,)).any()
            heads.append(matrix)
        assert seen==set(checkpoint.tensors) and len(seen)==208
    assert np.max(abs(planes))<.5
    dt=.05+.95/(1+math.exp(-tb))
    dx=val/math.sqrt(1/W+1e-6)
    a=b=np.full(2,.5)
    for x in (np.array([dx,0.]),np.zeros(2)):b,a=advance(x,b,a,dt)
    response=6*(b-.375)/math.sqrt(L)
    assert tuple(np.rint(response*2**22))==RANGE
    profile=dict(tensors=len(seen),physical_bytes=receipt['counts']['physical_bytes'],
       manifest=receipt['manifest'],actual_plane_sha256=sha(planes.tobytes()),tags=tags,
       plane_digests=snapshots,unused_out_sha=sha(''.join(outside).encode('ascii')),normalized_drive=dx,duration=dt,response=response.tolist(),q22=RANGE,
       nonzero_tail_entries=int(tail_nonzero),max_tail_row_l1=max(tail_l1),
       finite_weight_values=len(np.unique(planes)),minimum_abs_output_weight=float(abs(planes).min()))
    if history:profile['fresh_active_max_norm_relative_drift_24']=max(hist.drift)
    return planes,tags,profile,(hist.address,hist.outcomes(heads)) if history else None
