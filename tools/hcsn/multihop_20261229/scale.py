"""Stream all layers from the pinned CPU distribution, one physical matrix at a time."""
from hashlib import sha256
import json,math,os,resource,sys,tempfile
from pathlib import Path
from time import perf_counter
import numpy as np
from .facts import check,questions,records,tables,number,direct,encode,decode,codes,START,USED
from .physical import destination,GAIN,CLOCK,POSITIVE
from .native import Writer
from .exercise import score
from ..standalone_20261228.hcsn import HEADS,normalize,renewal
from ..stem_host_20261228.model import Stem


def infer(kit,size,keys,objects,writer,queries):
    model=Stem(kit,size)
    d,l=model.width,model.layers
    columns=writer.emit(objects)
    # Native columns are calibrated to 24 layers. Re-express the signs at the local residual scale.
    scale=np.float32(2*math.sqrt(l)/POSITIVE)
    columns=np.sign(columns)*scale
    check(np.array_equal(columns,codes(objects,32)*scale),'nonzero objects')
    tag=codes([k[0] for k in keys],32)
    rel=codes([k[1] for k in keys],16)
    bindings=[sha256() for _ in range(5)]
    model.stream_hash=bindings[0]
    order=iter(model.tensors)
    metrics=dict(scalars=0,installed_nonzero=0,changed=0,reserved_nonzero=0)
    def matrix(name):
        for suffix in ('.weight','.bias'):
            n=name+suffix
            check(next(order)==n,'matrix traversal order')
            yield model.tensor(n)
    def pair(name,instruction=None):
        weight,bias=matrix(name)
        if instruction is not None:
            op,group,index=instruction
            before=weight.copy()
            oldbias=bias.copy()
            if op=='out':
                weight.fill(0)
                weight[destination(group),:len(index)]=columns[index].T
            else:
                weight[:,:USED]=0
                metrics['reserved_nonzero']+=int(np.count_nonzero(weight[:,USED:]))
            bias.fill(0)
            if op=='drive':
                norm=math.sqrt((512+64+32*(group+1))/d+1e-6)
                b=START+32*group
                r=1+16*group
                weight[:len(index),b:b+32]=np.float32(GAIN*norm)*tag[index]
                weight[:len(index),r:r+16]=np.float32(GAIN*norm)*rel[index]
                bias[:len(index)]=-47*GAIN
                bias[len(index):]=-GAIN
            if op=='time':bias.fill(CLOCK)
            metrics['changed']+=int(np.count_nonzero(weight!=before)+np.count_nonzero(bias!=oldbias))
        for arr in (weight,bias):
            bindings[1].update(arr.data)
            metrics['scalars']+=arr.size
            metrics['installed_nonzero']+=int(np.count_nonzero(arr))
        return weight,bias

    x=np.zeros((len(queries),1,32),dtype='<f4')
    w,b=pair('input_projection')
    h=x@w.T+b
    h[:,:,:1024]+=encode(queries)
    used=[]
    for group in range(4):
        start=(group*l+3)//4
        stop=((group+1)*l+3)//4
        for j in range(start,stop):
            if l==24:
                index=np.arange((j-start)*d,min(len(keys),(j-start+1)*d))
            else:
                index=np.arange(j-start,len(keys),stop-start)
            check(len(index)<=d,'capacity')
            used.append(len(index))
            z=normalize(h[:,0])
            prefix=f'blocks.{j}.'
            def apply(operation,inputs):
                weight,bias=pair(prefix+operation,(operation,group,index))
                return inputs@weight.T+bias
            drive=apply('drive',z)
            clock=apply('time',z)
            # Only a single time point. Consume and digest all boundary/ready states.
            value=np.empty_like(z)
            for i in range(0,len(z),256):
                sl=slice(i,i+256)
                out,state=renewal(drive[sl,None,:],clock[sl,None,:])
                bindings[2].update(np.ascontiguousarray(state).data)
                value[sl]=out[:,0,:]
            gate=apply('gate',z)
            h[:,0]+=l**-.5*apply('out',value/(1+np.exp(-gate)))
            check(np.count_nonzero(h[:,:,USED:])==0,'unused coordinates')
            check(np.isfinite(h).all(),'nonfinite')
    for name in HEADS:
        w,b=pair('heads.'+name)
        a=h[:,0]@w.T+b
        check(np.isfinite(a).all(),'heads')
        bindings[3].update(a.data)
    bindings[4].update(h.data)
    check(next(order,None) is None and model.used==set(model.tensors),'incomplete')
    check(model.stream_hash.hexdigest()==model.expected,'wrong preimage')
    check(sum(used)==len(keys)*4,'four copies')
    metrics['nonzero_outside_reserved']=metrics['installed_nonzero']-metrics['reserved_nonzero']
    return decode(h,queries),dict(**metrics,tensors=len(model.used),pages=used,
            **dict(zip(('parent','edited','state','heads','hidden'),(b.hexdigest() for b in bindings))))


def exercise(kit,source,size,key):
    rows=records(source,key)
    ks,db,edits=tables(rows)
    active={**db,**edits}
    q=questions(rows)
    start=perf_counter()
    with tempfile.TemporaryDirectory() as d:
        writer=Writer(d)
        paths,metadata=infer(kit,size,ks,[active[k] for k in ks],writer,q)
    t=perf_counter()-start
    table=direct(active,q)
    gold=[tuple(number(t[2],'Q') for t in r['orig']['new_triples']) for r in rows]
    result=dict(size=size,source=key,metrics=metadata,source_sha256=writer.report['source_sha256'],
            score=score(paths,gold),table_disagrees=sum(x!=y for x,y in zip(paths,table)),
            digest=sha256(json.dumps(paths,separators=(',',':')).encode()).hexdigest(),
            seconds=t,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            numpy=np.__version__,threads=os.environ.get('OPENBLAS_NUM_THREADS'))
    return result


if __name__=='__main__':
    print(json.dumps(exercise(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:]),indent=2))
