"""Clock calibration on the four independent zero-word events, CPU only."""
from rebuild import *
import time
Q,S=1<<24,1<<38
K=21
def hadamard(n):
    assert n==32
    result=np.ones((1,1),dtype=int)
    while len(result)<n:
        result=np.block([[result,result],[result,-result]])
    return result

def expit(x):
    assert x.dtype==np.float32
    return 1/(1+np.exp(-x.astype('f8')).astype('f4'))

def exprel(x):
    y=x.astype('f8')
    return np.divide(np.expm1(y),y,out=np.ones_like(y),where=y!=0).astype('f4')

forward=extract('forward.py',['coefficients'],expit=expit,exprel=exprel)
batched=extract('batched.py',['linear'])
cm=extract('compact_memory.py',['PARENT','GAIN','SCALE','GROUPS','check','sha','peak','count','normalized','reset_layer'],
           CFG=cfg,forward=forward,batched=batched,expit=expit)
mm=extract('multimemory.py',['K','PHASE_GAIN','SCALE','compile_patch'],CFG=cfg,hadamard=hadamard,cm=cm)
assert cm.PARENT==PIN
previous=extract('stable_clock.py',['PREVIOUS']).PREVIOUS
def generate(n=16):
    start=time.monotonic()
    with np.load(P/'0.1B.npz',allow_pickle=False) as z:
        raw={k:z[k] for k in z.files}
    assert sha(P/'0.1B.npz')==pins['0.1B.npz']
    t=pack.table_index(1024)
    def unpack(k):
        a=raw[k][t]
        a.flat[raw[k+'_idx']]=raw[k+'_patch']
        return a
    base=unpack('basis')
    out=unpack('output').T.copy()
    u=raw['input_projection.weight']
    # Exactly the four anchors mm.compile_patch consumes. No other batch member
    # affects these rows in real arithmetic: cm.reset_layer resets per event.
    events=np.ones((4,32),dtype='f4')
    events[:,:14]=0
    events[:,29:]=-1
    for j in range(3):events[j,29+j]=0
    rows=np.tile(events,(n//4,1)).reshape(-1,2,32)
    x=batched.linear(rows,u,raw['input_projection.bias'])
    for layer in range(23):
        w={}
        for site in ['drive','time','gate','out']:
            weight=out if site=='out' else base[np.ix_(*pack.indices(1024,layer,site))]
            if site in ('time','gate'):weight*=.5
            w[site+'.weight']=weight
            w[site+'.bias']=raw[f'blocks.{layer}.{site}.bias']
        x=cm.reset_layer(x,w)
        assert np.isfinite(x).all() and x.dtype==np.float32
    anchors=x.reshape(-1,1024)[:4].copy().reshape(4,1,1024)
    print('anchor',digest(anchors),'seconds',round(time.monotonic()-start,2),flush=True)
    return anchors,u

def compile_clock(name,x,u):
    out=R/name
    out.mkdir()
    initial=out/'multimemory.npz'
    final=out/'stable_clock.npz'
    original=mm.compile_patch(x,u,initial)
    prev=sha(initial)
    print('unsplit',prev,prev==previous,flush=True)
    sc=extract('stable_clock.py',['f32','lift','compile_split'],cm=cm,F=np.float32,
               SHARE=np.arange(K)//7,K=K,PREVIOUS=prev,forge=NS(sha=sha))
    bank,proof=sc.compile_split(original,final)
    arrays={}
    with np.load(final,allow_pickle=False) as z:
        for k in z.files:
            arrays[k]=dict(shape=z[k].shape,dtype=str(z[k].dtype),sha256=digest(z[k]))
        assert np.array_equal(z['time_rows'][:K].astype('f8')+z['time_rows'][z['add_row']].astype('f8'),
                              original['time'].astype('f8'))
    info=dict(unsplit_actual=prev,unsplit_reference=previous,match_unsplit=prev==previous,
              anchor_sha256=digest(x),split_reference=pins[final.name],match_split=sha(final)==pins[final.name],
              arrays=arrays,proof=proof)
    (out/'proof.json').write_text(json.dumps(info,sort_keys=True,indent=1)+'\n')
    print('split',json.dumps(proof),info['match_split'],flush=True)
    return info

if __name__=='__main__':
    compile_clock('clock0',*generate())
