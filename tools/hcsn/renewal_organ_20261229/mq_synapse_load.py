"""Load the hand-assigned weights directly. No calibration, examples or optimizer."""
from pathlib import Path
import json,base64,zlib
from hashlib import sha256
import numpy as np
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

def check(ok,why):
    if not ok:raise ValueError(why)
def decode(path,width):
    meta=json.loads(Path(path).read_bytes())
    check(meta['schema']=='hepta.query.rank.pulse.41.v1' and meta['dtype']=='<f4'
          and meta['layout']=='C' and meta['output']==195 and meta['rows']==[368,409],'format')
    check(width in (1024,2048,2560),'preset')
    group=meta['packs'][str(width)]
    arr={}
    shapes={name+'.'+part:(41,width) if part=='weight' else (41,)
            for name in ('drive','gate','time') for part in ('weight','bias')}
    shapes['output']=(41,)
    check(shapes.keys()==group['assigned'].keys()==group['digest'].keys(),'sites')
    for name,shape in shapes.items():
        b=base64.b64decode(group['assigned'][name],validate=True)
        n=int(np.prod(shape))*4
        stream=zlib.decompressobj()
        v=stream.decompress(b,n+1)
        check(len(v)==n and stream.eof and not stream.unused_data and not stream.unconsumed_tail,'length')
        check(sha256(v).hexdigest()==group['digest'][name],'identity')
        arr[name]=np.frombuffer(v,dtype='<f4').reshape(shape).copy()
        check(np.isfinite(arr[name]).all(),'nonfinite')
    return arr
def apply(stem,path):
    from mq_synapse_model import site,torch
    check(stem.active,'activate split body')
    check(getattr(stem,'_query_role',None) is None,'role already occupied')
    values=decode(path,stem.model.config.width)
    old={}
    new={}
    for name,u in site(stem.model):
        check(not u.requires_grad and u.device.type=='cpu' and u.dtype==torch.float32,'tensor')
        old[name]=u.clone()
        if name in values:new[name]=torch.from_numpy(values[name])
        else:
            v=torch.zeros_like(u)
            if name=='out_weight_0':v[368:409]=torch.from_numpy(values['output'])
            new[name]=v
        check(new[name].shape==u.shape,'dimension')
    try:
        for name,u in site(stem.model):u.copy_(new[name])
    except BaseException:
        for name,u in site(stem.model):u.copy_(old[name])
        raise
    token=object()
    stem._query_role=token
    def deactivate():
        check(stem._query_role is token,'retired')
        current=list(site(stem.model))
        check(stem.active and all(torch.equal(u,new[name]) for name,u in current),'changed during lease')
        for name,u in current:u.copy_(old[name])
        stem._query_role=None
    return deactivate

def verify(path):
    import mq_synapse as reference
    counts={}
    for w,L in [(1024,24),(2048,30),(2560,38)]:
        arr=decode(path,w)
        ideal=reference.rows(w,L)
        check(all(ideal[k].tobytes()==v.tobytes() for k,v in arr.items() if k!='output'),'driver')
        mask=arr['output']!=ideal['output']
        counts[w]=dict(entries=sum(a.size for a in arr.values()),nonzero=sum(int(np.count_nonzero(a)) for a in arr.values()),
                       different_output=int(mask.sum()),peak=float(abs(arr['output']-ideal['output']).max()))
    return counts
if __name__=='__main__':
    import sys
    print(json.dumps(verify(sys.argv[1]),sort_keys=True))
