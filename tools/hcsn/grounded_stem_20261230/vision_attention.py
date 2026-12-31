"""Apples-to-apples readout control on the same 32 events, independently of the renderer."""
import sys,json,os,time,platform
from hashlib import sha256
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
PIN='1aa65b5e670cb49392a1223c0f9a115a42a16f81c7924b814a72cd9d02fdfb3a'
NAMES=['vision_browser_smoke','vision_browser_trial','vision_focus_smoke',
       'vision_focus_replay','vision_focus_trial']
T=[1,2,3,4,0,6,7,8,9,10,11,5,13,14,12,15]
def need(q,msg):
    if not q:raise ValueError(msg)

def model():
    b=(HERE/'vision_attention_weights.json').read_bytes()
    need(sha256(b).hexdigest()==PIN,'weight pin')
    m=json.loads(b)
    arrays=[np.asarray(m[k],dtype='<f4') for k in ('embed','q','k','v','o','w','bias','out')]
    embed,Q,K,V,O,W,B,U=arrays
    need(sum(x.size for x in arrays)==613,'allocation')
    causal=np.triu(np.ones((33,33),dtype=bool),k=1)
    def forward(bits):
        need(bits.ndim==2 and bits.shape[1]==32 and bits.dtype==np.uint8 and bits.max()<=1,'bits')
        ids=np.pad(bits,((0,0),(0,1)),constant_values=2)
        x=embed[ids]
        q,k,v=x@Q,x@K,x@V
        logits=q[:,:,None]*k[:,None,:]
        logits[:,causal]=-np.inf
        probs=np.exp(logits-logits.max(axis=-1,keepdims=True))
        probs/=probs.sum(axis=-1,keepdims=True)
        mean=(probs@v[:,:,None])[:,:,0]
        y=x+mean[:,:,None]*O
        hidden=np.maximum(y@W.T+B,np.float32(0))
        z=y+hidden@U
        need(z.dtype==np.float32,'precision')
        return y[:,-1,3],z[:,-1,3]
    return forward,sum(np.count_nonzero(x) for x in arrays)

def residues(bits):
    st=np.tile([0,5,12],(len(bits),1))
    tr=np.asarray(T,dtype=np.uint8)
    for x in bits.T:
        st=np.where(x[:,None]!=0,tr[st],st)
    a,b,c=st.T
    x=a+5*((3*(b-5+7-a))%7)
    need((x<=32).all() and np.array_equal(x%3,c-12),'third residue')
    return x

def packed(history):
    words=[]
    native=[]
    outcomes=[]
    for z in history:
        m=z['witness']['model']
        for arm in ('visible','shuffle','blank'):
            for task in ('visual-addition','count-sides'):
                for row in z['results'][arm][task]['rows']:
                    words.append(row[4])
                    native.append(row[6])
                    outcomes.append([row[5],row[8],row[12]])
        need(m['compose']['good']==32*m['returned'] and m['invalid']==0,'witness')
    need(len(words)==720,'frame count')
    return np.asarray(words,dtype='<u4'), np.asarray(native), outcomes

def tobits(masks):
    return ((masks[:,None]>>np.arange(32,dtype=np.uint32))&1).astype('u1')

def run():
    forward,nz=model()
    history=[json.loads((HERE/(n+'.json')).read_bytes()) for n in NAMES]
    masks,native,outcomes=packed(history)
    bits=tobits(masks)
    ref=bits.sum(axis=1)
    discrete=residues(bits)
    y,z=forward(bits)
    need(np.array_equal(ref,discrete) and np.array_equal(discrete,native)
         and np.array_equal(np.rint(z),native),'match')
    patterns=np.asarray([((((1<<i)-1)<<j)|(((1<<i)-1)>>(32-j)))&0xffffffff
             for i in range(33) for j in range(32)],dtype='<u4')
    # Test each count under both rotations and non-contiguous arrangements.
    probe=tobits(patterns)
    probe=np.concatenate([probe,probe[:,(np.arange(32)*13)%32]])
    a,b=forward(probe)
    oracle=probe.sum(axis=1)
    need(np.array_equal(np.rint(b),oracle) and np.array_equal(residues(probe),oracle),'all counts')
    profile={}
    for name,fn in [('dense_attention',lambda b:np.rint(forward(b)[1])),
                    ('triple_lookup',residues),('direct',lambda b:b.sum(axis=1))]:
        samples=[]
        need(np.array_equal(fn(bits),ref),'warmup')
        for _ in range(7):
            ts=time.process_time_ns()
            values=fn(bits)
            samples.append(time.process_time_ns()-ts)
            need(np.array_equal(values,ref),'timed result')
        profile[name]=dict(ns=samples,median_per_item=sorted(samples)[3]/len(bits))
    delta=lambda v,o:float(np.max(abs(v-o)))
    return dict(weights=PIN,numpy=np.__version__,python=platform.python_version(),nonzero=int(nz),batch=len(bits),
        distinct_masks=len(set(masks.tolist())),controls=len(oracle),raw_peak=delta(y,ref),
        head_peak=delta(z,ref),control_raw=delta(a,oracle),control_head=delta(b,oracle),
        proposal_agreement=len(bits),actions_replayed=0,
        controls_sha=sha256(probe.tobytes()).hexdigest(),native_sha=sha256(native.astype('u1').tobytes()).hexdigest(),
        missing=sum(not o[0] for o in outcomes),history_bytes=dict(summary_kv=264,triple_uint8=3,exact_uint8=1),
        cpu=profile)

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
