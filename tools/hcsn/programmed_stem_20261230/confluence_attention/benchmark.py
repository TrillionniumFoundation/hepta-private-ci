"""Rotated CPU timings. Prevalidated identical two-event F32 input and 28 F32 outputs."""
import os
for env in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[env]='1'
from attention import HERE,DT,sha,events,contract,Transformer,arrays,address
from physical import Hcsn,Lookup,reference
from pathlib import Path
import json,gc,sys,time,tracemalloc
import numpy as np

def summary(ns):
    return dict(median=float(np.median(ns)),minimum=min(ns),maximum=max(ns),samples=ns)


def inputs(offset,count):
    # Across all eight rounds each tag occurs the same number of times.
    i=np.arange(offset,offset+count)
    tag=(11*i+13)%32
    src=(i//32+3*tag)%8
    col=(55*i+29*(i//32)+3)%128
    result=events(tag*1024+src*128+col)
    contract(result)
    return result


def timings(arms,target,mode):
    size=8 if mode=='solo' else 128
    wall={name:[] for name in arms}
    cpu={name:[] for name in arms}
    errors={name:0. for name in arms}
    distinct=set()
    names=list(arms)
    stamps=[]
    for k in range(8):
        x=inputs(k*size,size)
        stamps.append(sha(x.tobytes()))
        ix=address(x)
        distinct.update(ix)
        test=target[ix]
        calls=[x[i:i+1] for i in range(size)] if mode=='solo' else [x]
        for key in names[k:]+names[:k]:
            fn=arms[key]
            c0=time.process_time_ns()
            t0=time.perf_counter_ns()
            answers=[fn(z) for z in calls]
            t1=time.perf_counter_ns()
            c1=time.process_time_ns()
            out=np.vstack(answers)
            assert out.dtype==DT and out.shape==(size,28)
            legal=ix<24576
            assert np.all(out[legal]*np.sign(test[legal])>=.9)
            assert np.all(abs(out[~legal]).max(axis=1)<.9)
            errors[key]=max(errors[key],float(abs(out-test).max()))
            wall[key].append((t1-t0)*1e-3/size)
            cpu[key].append((c1-c0)*1e-3/size)
    assert len(distinct)==size*8
    return dict(requests=len(distinct),per_call=1 if mode=='solo' else size,input_hashes=stamps,
        measurements={k:dict(wall_us=summary(wall[k]),cpu_us=summary(cpu[k]),max_delta=errors[k])
                      for k in names})


def extra(fn,sample):
    gc.collect()
    tracemalloc.start()
    result=fn(sample)
    value=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert result.dtype==DT and np.isfinite(result).all()
    return value


def main(root):
    meta=json.loads((HERE/'RESULTS.json').read_bytes())
    folder=root/'confluence'
    h=Hcsn(folder,'child')
    codes=h.content()
    a=Transformer(arrays(codes))
    compressed=a.share()
    assert a.stats()==meta['parameters']['full']
    assert compressed.stats()==meta['parameters']['tied']
    table=Lookup(codes)
    arms=dict(dense_child=h.full,attention=a.forward,shared_hcsn=h.active,tied=compressed.forward,
              contracted_hcsn=h.contracted,collapsed_attention=a.collapsed,signed=table.direct,
              packed=table.bits)
    y=reference(folder,'child')
    one=inputs(0,1)
    batch=inputs(0,128)
    for f in arms.values():f(one);f(batch)
    result=dict(rounds=8,threads=1,numpy=np.__version__,python=sys.version.split()[0],
        single=timings(arms,y,'solo'),batch=timings(arms,y,'batch'),
        peak_traced={k:dict(single_bytes=extra(f,one),batch_bytes=extra(f,batch)) for k,f in arms.items()})
    for tag in ('single','batch'):assert result[tag]['measurements']['dense_child']['max_delta']<.0001
    return result


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),indent=1,sort_keys=True))
