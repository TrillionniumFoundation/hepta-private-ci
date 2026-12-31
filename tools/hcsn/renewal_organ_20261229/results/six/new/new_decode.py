"""Recognition only. No generator, grouping information or key is read."""
from six_blind import ARMS,load,read,legal,sha,classify
from six_wave import analysis
from six_devscore import save
import io,json,numpy as np
def run(parent,core,heads,control,wave,pin,d,arms):
    if len(set(arms))!=len(arms)or not set(arms)<=set(ARMS):raise ValueError('arm')
    child,w=load(parent,core,heads,control,arms)
    src=json.loads(read(wave/'new_wave.json',pin))
    with np.load(io.BytesIO(read(wave/'pcm.npz',src['source'])),allow_pickle=False)as f:
        if set(f.files)!={'samples','offset'}:raise ValueError('format')
        flat,t=f['samples'],f['offset']
    if (flat.dtype.str!='<i2' or flat.ndim!=1 or t.dtype.str!='<i4' or t.shape!=(1601,)
        or sha(flat.tobytes())!=src['pcm'] or sha(t.tobytes())!=src['offset']
        or t[0]!=0 or t[-1]!=len(flat)or np.any(np.diff(t)<6400)):raise ValueError('wave')
    out={k:[]for k in arms};cost=[]
    for base in range(0,1600,400):
        batch=[analysis(flat[t[i]:t[i+1]].astype(float)) for i in range(base,base+400)]
        ptr=np.asarray([0]+list(np.cumsum(list(map(len,batch)))),dtype='<i4')
        y,tm=classify(np.vstack(batch),ptr,child,w,arms)
        for k,a in y.items():out[k].append(a)
        cost.append(tm)
    out={k:np.vstack(v)for k,v in out.items()}
    if not all(legal(a,1600)for a in out.values()):raise ValueError('rows')
    target=d/'new_predictions.npz'
    with target.open('xb')as fp:np.savez(fp,**out)
    save(d,'new_seal.json',dict(wave=pin,file=sha(target.read_bytes()),
        arrays={k:sha(v.tobytes())for k,v in out.items()},timing=cost))
