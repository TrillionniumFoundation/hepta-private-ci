"""Stream every physical tensor once per size. Keep only observable fields in temporary memory."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import resource
import tempfile
from time import perf_counter as now
import numpy as np

from ..multihop_20261229.facts import PINS,START,USED,check,codes,encode,questions,records,tables
from ..multihop_20261229.physical import CLOCK,GAIN,POSITIVE,destination
from ..multihop_20261229.native import Writer
from ..standalone_20261228.hcsn import HEADS,normalize,renewal
from ..stem_host_20261228.model import Stem

SIZES=('0.1B','0.5B','1B')
SAMPLE=48
F='<f4'


def reference(root,size,key):
    return json.loads((root/f'S_{size}_{key}.json').read_bytes())


def columns(g):
    return np.r_[np.arange(START+32*g,START+32*(g+1)),np.arange(1+16*g,1+16*(g+1))]


def address(queries,width):
    h=np.zeros((len(queries),width),F)
    h[:,:1024]=encode(queries)[:,0]
    return h


def stable():
    levels=np.array([[[-24,24]]],F)
    value,state=renewal(levels,np.full_like(levels,CLOCK))
    check(value[0,0,0]==0 and value[0,0,1]==np.float32(POSITIVE),'wrong F32 response')
    return value[0,0],state[:,0]


def sha(raw):
    return sha256(raw).hexdigest()


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


class Trial:
    def __init__(self,ref,key,source,model,size,writer):
        rows=records(source,key)
        keys,old,updates=tables(rows)
        active={**old,**updates}
        self.n=len(keys)
        self.key=key
        self.ref=reference(ref,size,key)
        self.d,self.l=model.width,model.layers
        self.values=[active[k] for k in keys]
        self.tags=np.concatenate([codes([k[j] for k in keys],bits)
                                 for j,bits in enumerate([32,16])],axis=1)
        written=writer.emit(self.values)
        scale=np.float32(2*math.sqrt(self.l)/POSITIVE)
        self.out=np.sign(written)*scale
        check(self.out.tobytes()==(codes(self.values,32)*scale).tobytes(),'native object bits')
        check(self.ref['source_sha256']==writer.report['source_sha256'],'HIA source')
        self.hash=sha256()
        self.reserve=self.total=self.nz=0
        self.layer=[]
        self.active=[]
        self.readouts=[]
        q=questions(rows)
        probes=[q[i] for i in np.linspace(0,len(q)-1,SAMPLE-4,dtype=int)]
        s,r=keys[0]
        probes.extend([(s,(r,)),(s,(r^1 or 3,)),(s^1 or 3,(r,)),(2**32-1,(65535,)*4)])
        self.h=address(probes,self.d)
        self.small=self.h.copy()
        self.states=[sha256(),sha256()]
        self.heads=[sha256(),sha256()]
        self.dense_time=0
        self.sparse_time=0
        self.plateau=stable()[1]

    def bind(self,w,b):
        for arr in (w,b):
            self.hash.update(arr.data)
            self.total+=arr.size
            self.nz+=int(np.count_nonzero(arr))

    def projection(self,w,b):
        self.bind(w,b)
        x=np.zeros((len(self.h),32),dtype=F)
        check(not np.any(b) and not np.any(x@w.T+b),'input projection is not inert')

    def begin(self,j,g,index):
        n=len(index)
        self.fields=np.zeros((n,82),F)
        self.index=index
        self.g=g
        self.counts=[j,g,n,0,0]
        self.cols=columns(g)
        start=now()
        self.z=normalize(self.h)
        self.dense_time+=now()-start

    def op(self,op,w,b):
        # Fully materialize the task matrix before selecting any smaller view.
        g=self.g
        n=len(self.index)
        b.fill(0)
        if op=='out':
            w.fill(0)
            w[destination(g),:n]=self.out[self.index].T
            self.fields[:,50:]=w[destination(g),:n].T
        else:
            w[:,:USED]=0
            reserved=int(np.count_nonzero(w[:,USED:]))
            self.reserve+=reserved
            self.counts[3]+=reserved
        if op=='drive':
            alpha=np.float32(GAIN*math.sqrt((608+32*g)/self.d+1e-6))
            w[:n,self.cols]=alpha*self.tags[self.index]
            b[:n]=-47*GAIN
            b[n:]=-GAIN
            self.fields[:,:48]=w[:n,self.cols]
            self.fields[:,48]=b[:n]
        if op=='time':
            b.fill(CLOCK)
            self.fields[:,49]=b[:n]
        self.bind(w,b)
        self.counts[4]+=int(np.count_nonzero(w)+np.count_nonzero(b))
        t=now()
        if op=='drive':
            self.drive=self.z@w.T+b
        elif op=='time':
            clock=self.z@w.T+b
            self.value,self.terminal=renewal(self.drive[:,None,:],clock[:,None,:])
        elif op=='gate':
            gate=self.z@w.T+b
            self.gated=self.value[:,0]/(1+np.exp(-gate))
        elif op=='out':
            self.h+=self.l**-.5*(self.gated@w.T+b)
        self.dense_time+=now()-t

    def end(self):
        j,g,n,reserved,nnz=self.counts
        f=self.fields
        check(nnz==reserved+80*n+2*self.d and np.count_nonzero(f)==82*n,'active count')
        t=now()
        state=np.broadcast_to(self.plateau[:,0,None,None],self.terminal.shape).copy()
        delta=0.
        if n:
            x=normalize(self.small)[:,self.cols]
            drive=x@f[:,:48].T+f[:,48]
            value,sub=renewal(drive[:,None,:],f[None,None,:,49])
            self.small[:,destination(g)]+=self.l**-.5*((value[:,0]*.5)@f[:,50:])
            state[:,:,:n]=sub
        self.sparse_time+=now()-t
        if n:
            delta=float(abs(drive-self.drive[:,:n]).max())
        check(state.tobytes()==self.terminal.tobytes() and
              self.h.tobytes()==self.small.tobytes() and not np.any(self.h[:,USED:]),
              'dense vs gathered recomputation')
        for h,s in zip(self.states,[self.terminal,state]):
            h.update(s.data)
        self.layer.append([j,g,n,reserved,nnz,82*n,2*(self.d-n),delta,sha(f.tobytes())])
        self.active.append(f)

    def head(self,w,b):
        self.bind(w,b)
        self.readouts.append((w.copy(),b.copy()))
        for digest,h in zip(self.heads,[self.h,self.small]):
            digest.update((h@w.T+b).data)

    def finish(self,model,output,size,writer):
        m=self.ref['metrics']
        check(self.hash.hexdigest()==m['edited'] and self.total==m['scalars'] and
              self.nz==m['installed_nonzero'] and self.reserve==m['reserved_nonzero'] and
              len(model.used)==m['tensors'] and m['parent']==model.expected and
              [r[2] for r in self.layer]==m['pages'],'checkpoint identity')
        check(all(pair[0].digest()==pair[1].digest() for pair in [self.states,self.heads]),
              'terminal or head mismatch')
        check(sum(r[5] for r in self.layer)==self.n*4*82,'four copies')
        weights=np.concatenate(self.active)
        heads=np.stack([w for w,b in self.readouts])
        bias=np.stack([b for w,b in self.readouts])
        info=dict(size=size,world=self.key,width=self.d,layers=self.l,keys=self.n,
                  parent=model.expected,edited=self.hash.hexdigest(),physical_scalars=self.total,
                  installed_nonzero=self.nz,reserved_nonzero=self.reserve,tensors=len(model.used),
                  sparse_f32=weights.size,sparse_bytes=weights.nbytes,head_bytes=heads.nbytes+bias.nbytes,
                  weights_sha256=sha(weights.data),hia=writer.report,
                  sample=dict(n=SAMPLE,dense_layer_seconds=self.dense_time,
                              sparse_layer_seconds=self.sparse_time,
                              max_drive_abs=max(row[7] for row in self.layer),
                              hidden=sha(self.h.data),state=self.states[0].hexdigest(),
                              heads=self.heads[0].hexdigest(),matched_every_layer=True),
                  layer_schema=['layer','stage','rows','reserved_nonzero','installed_nonzero',
                                'active_f32','unused_nonzero_bias','sample_drive_linf','active_sha256'],
                  per_layer=self.layer)
        # Temporary cache only. Do not publish the encoded graph or the raw query data.
        with (output/f'{size}_{self.key}.npz').open('wb') as fp:
            np.savez_compressed(fp,weights=weights,heads=heads,bias=bias,
                                metadata=np.frombuffer(json.dumps(info).encode(),np.uint8))
        return info['sample']


def extract(kit,source,evidence,output,size):
    output.mkdir(exist_ok=True,parents=True)
    start=now()
    model=Stem(kit,size)
    d,l=model.width,model.layers
    model.stream_hash=sha256()
    order=iter(model.tensors)
    def pair(prefix):
        names=[prefix+suffix for suffix in ('.weight','.bias')]
        check(all(next(order)==name for name in names),'tensor order')
        return tuple(model.tensor(name) for name in names)
    with tempfile.TemporaryDirectory() as work:
        native=Writer(work)
        trials=[Trial(evidence,k,source,model,size,native) for k in PINS]
        w,b=pair('input_projection')
        for trial in trials:
            trial.projection(w,b)
        for stage in range(4):
            first=(stage*l+3)//4
            stop=((stage+1)*l+3)//4
            for j in range(first,stop):
                for trial in trials:
                    a=(j-first)*d
                    ids=(np.arange(a,min(a+d,trial.n)) if l==24 else
                         np.arange(j-first,trial.n,stop-first))
                    check(len(ids)<=d,'capacity')
                    trial.begin(j,stage,ids)
                for op in ('drive','time','gate','out'):
                    w,b=pair(f'blocks.{j}.{op}')
                    for trial in trials:
                        trial.op(op,w,b)
                    del w,b
                for trial in trials:
                    trial.end()
        for head in HEADS:
            w,b=pair('heads.'+head)
            for trial in trials:
                trial.head(w,b)
        check(next(order,None) is None and model.stream_hash.hexdigest()==model.expected and
              model.used==set(model.tensors),'full parent')
        summary={trial.key:trial.finish(model,output,size,native) for trial in trials}
    return dict(size=size,summary=summary,stream_seconds=now()-start,peak_kib=peak())


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for arg in ('kit','source','evidence','output'):
        cli.add_argument(arg,type=Path)
    cli.add_argument('size',choices=SIZES)
    a=cli.parse_args()
    print(json.dumps(extract(**vars(a)),sort_keys=True,indent=2))
