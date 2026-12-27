"""Sparse whole-network candidates. Counts come from reloaded words."""
import sys
from shrink import path,verify,np,forward,sample,round_edited,packed_patch,tag,HERE,digest,json,R
from proof_read import PARENT,altered
from source import LIMIT


def rounded_delta(x,dtype):
    w=(PARENT+x).astype(dtype).astype(float)
    # The artifact stores replacement words. A wider carrier is needed when
    # subtracting the old weights rounds away bits of a replacement word.
    candidate=np.where(x!=0,w.astype(np.longdouble)-PARENT,np.longdouble(0))
    dest=altered(candidate)[0]
    assert np.array_equal(dest[x!=0],w[x!=0])
    return candidate


def lowest(key,exchange):
    p,t,c,*_=sample(key)
    best={}
    trace=[]
    for ids,x,g,calls in path(c,exchange):
        hits=[]
        for k,x1 in [('chord',x),('sqp',g)]:
            value=float(np.linalg.norm(x1))
            gap=float(forward(c,x1)[0].min())
            if value<R and gap>=LIMIT:
                best[k]=(x1,ids)
            hits.append((value,gap))
        trace.append([len(ids),int(sum(ids>=196)),hits,calls])
    entry=dict(proposed=len(trace),seal=tag(trace))
    for name,(x,ids) in best.items():
        receipt=verify(key,x)
        assert receipt['accepted']
        fp32=verify(key,rounded_delta(x,np.float32))
        fp16=verify(key,rounded_delta(x,np.float16))
        entry[name]=dict(ids=ids.tolist(),checked=receipt,fp32=fp32,fp16=fp16)
    return entry


def main():
    res={}
    for key in ['627','10']:
        res[key]={}
        for label,b in [('backward',False),('exchange',True)]:
            row=lowest(key,b)
            res[key][label]=row
            print(key,label,[(name,row[name]['checked']['total']) for name in ('chord','sqp')],file=sys.stderr,flush=True)
    return dict(results=res,source={f:digest(HERE/f)for f in ('minimal_upper.py','shrink.py','proof_read.py','source.py')})


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
