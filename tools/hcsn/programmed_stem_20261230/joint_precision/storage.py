"""Read verified physical chunks, round to a storage format, restore numerical F32 arrays."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_attention'))
from field import Field,Layout,h,DT,C,ASK,ETA,HEADS,bank,sig,report

if not __debug__:
    raise RuntimeError('assertions required')
TYPES=('f32','f16','bf16','i8')
METHODS=('f32','f16','bf16','i8','input32','read32','endpoints','fix16','fixBF','fix8','compact')
SIZES=dict(f32=4,f16=2,bf16=2,i8=1)


def measure(x):
    return float(np.abs(x).max(initial=0))


def encode(x,kind):
    assert x.dtype==DT and np.isfinite(x).all()
    if kind=='f32':
        return x
    if kind=='f16':
        return x.astype('<f2')
    if kind=='bf16':
        # Round to nearest, ties to even. Input finite, far from overflow.
        u=x.view('<u4')
        return ((u+np.uint32(32767)+((u>>16)&1))>>16).astype('<u2')
    if kind=='i8':
        scale=np.float32(measure(x)/127 or 1)
        return np.rint(x/scale).clip(-127,127).astype('i1'),scale
    raise ValueError(kind)


def restore(data,kind):
    if kind=='bf16':
        y=(data.astype('<u4')<<16).view('<f4')
    elif kind=='i8':
        y=data[0].astype(DT)*data[1]
    else:
        y=data.astype(DT,copy=False)
    assert y.dtype==DT and np.isfinite(y).all()
    return y


def quant(x,kind):
    return restore(encode(x,kind),kind)


def correct(lift,read,g):
    # No labels. Remove only the overlap with the 12 or 13 possible query axes.
    q=np.ascontiguousarray(lift[:,np.r_[g.tags,ASK]])
    y=read.copy()
    qt=np.ascontiguousarray(q.T)
    def overlap():
        return (y[:,None,:]*qt[None,:,:]).sum(-1,dtype=DT)
    detail=[measure(overlap())]
    for _ in range(2):
        y-=overlap()@qt
        detail.append(measure(overlap()))
    return y,detail


def formats(mode):
    core=dict(fix16='f16',fixBF='bf16',fix8='i8').get(mode,mode if mode in TYPES else 'f16')
    x='f32' if mode in ('input32','endpoints','compact') else core
    y='f32' if mode in ('read32','endpoints','compact') else core
    return core,x,y


class Store:
    tensor=Field.tensor
    def __init__(self,work,key):
        self.g=g=Layout(key)
        self.folder=work/'joint'
        self.aux=work/'qlang'
        self.ref=report(key,'WRITE')
        self.patch=json.loads((HERE.parent/'quantity_language/GRAFT.json').read_bytes())[key]
        m=(self.folder/key/'manifest.json').read_bytes()
        assert h(m)==self.ref['manifest']
        self.meta=json.loads(m)
        self.catalog={r['name']:r for r in self.meta['tensors']}
        self.used=set()
        assert self.meta['metadata']['target']==self.patch['parent_image']
        assert self.catalog['blocks.29.out.weight']['payload_sha256']==self.patch['previous']
        self.lift=self.tensor('input_projection.weight')
        assert not self.tensor('input_projection.bias').any()
        self.read=np.vstack([self.tensor('heads.'+k+'.weight') for k in HEADS])
        assert not np.hstack([self.tensor('heads.'+k+'.bias') for k in HEADS]).any()
        self.blend=np.ascontiguousarray(self.read.T*np.float32(ETA))
        assert self.lift.shape==(g.W,32) and self.read.shape==(C,g.W)
        self.shared={}

    def endpoints(self,mode):
        core,ip,hp=formats(mode)
        p=quant(self.lift,ip)
        r=np.vstack([quant(x,hp) for x in np.split(self.read,7)])
        trajectory=None
        if mode.startswith('fix'):
            r,trajectory=correct(p,r,self.g)
        return p,r,trajectory

    def version(self,parent):
        g=self.g
        if parent:
            bit=(self.folder/('read'+g.key+'.u8')).read_bytes()
            score=(self.folder/('project'+g.key+'.f32')).read_bytes()
            names=self.patch['parent_image'],report(g.key,'PROJECT')['score']
        else:
            bit=(self.aux/('image'+g.key+'.u8')).read_bytes()
            score=(self.aux/('scores'+g.key+'.f32')).read_bytes()
            names=self.patch['image'],self.patch['score']
        assert (h(bit),h(score))==names
        y=np.frombuffer(score,DT).reshape(g.numtypes,g.W,C)
        t=np.frombuffer(bit,'u1').reshape(g.L,g.W,C)
        assert (y[:g.L]>0).astype('u1').tobytes()==bit
        assert abs(y[:g.L]).min()>.90 and abs(y[g.L:]).max()<.01
        return t,y

    def layer(self,i):
        g=self.g
        prefix='blocks.'+str(i)+'.'
        result={}
        for key in ('drive','time','gate'):
            name=prefix+key
            def collapse(x):
                grid=x.reshape(g.N,128,-1)
                atom=grid[:1] if key=='gate' else grid[:,:1]
                assert (grid==atom).all()
                return atom.reshape(-1,grid.shape[-1]).copy()
            w=collapse(self.tensor(name+'.weight'))
            b=collapse(self.tensor(name+'.bias')).ravel()
            if key!='gate':
                if i==0:
                    self.shared[key]=w,b
                else:
                    assert all(np.array_equal(x,y) for x,y in zip(self.shared[key],(w,b)))
            result[key]=(w,b)
        assert not self.tensor(prefix+'out.bias').any()
        out=self.tensor(prefix+'out.weight')
        child=None
        if i==29:
            raw=(self.aux/('matrix'+g.key+'.f32')).read_bytes()
            assert h(raw)==self.patch['overlay']
            child=np.frombuffer(raw,DT).reshape(g.W,g.W)
            assert np.count_nonzero(child!=out)==self.patch['f32_changed']
        return result,out,child

    def costs(self,mode):
        g=self.g
        n=self.ref['counts']['parameter_scalars']
        core,ip,hp=formats(mode)
        if mode=='compact':
            # Retain P and seven R heads, omit verified zero biases, share
            # drive/time once and one 128-row gate per layer. Store B^T O_i.
            a=4*(32+C)*g.W
            b=2*(2*g.N*(g.W+1)+128*g.L*(g.W+1))
            c=2*g.L*C*g.W
            return a+b+c,2*C*g.W
        a=sum(r['numel']*SIZES[kind]+4*int(kind=='i8')
              for name,r in self.catalog.items()
              for kind in [ip if name.startswith('input') else hp if name.startswith('heads') else core])
        assert n==sum(item['numel'] for item in self.catalog.values())
        return a,SIZES[core]*g.W**2+4*int(core=='i8')


def compact_output(basis,out):
    # The basis is derived from retained F32 readout rows. Matrix products stay in F32.
    coeff=encode(basis.T@out,'f16')
    return basis@restore(coeff,'f16'),coeff
