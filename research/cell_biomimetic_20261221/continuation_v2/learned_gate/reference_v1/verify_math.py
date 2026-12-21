"""Independent saved-data algebra; no producer imports, RNG or refitting."""
import hashlib,math
from pathlib import Path
import numpy as np
Q=1<<24
POLICIES=("learned_float","learned_q24","learned_margin_hold_q24",
          "fixed_centroid","always_hold","history2_no_gate","oracle_gate")
FAMILIES=("hold_suffix_iid","hold_suffix_shared","mixed_iid",
          "mixed_shared","noise_shift_iid","noise_shift_shared")
V=2048*2049/3
def require(ok,msg):
    if not bool(ok): raise AssertionError(msg)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def close(a,b,msg):
    if b is None: require(a in (None,""),msg)
    elif isinstance(b,(int,np.integer,bool,np.bool_)): require(int(a)==int(b),msg)
    elif isinstance(b,str): require(a==b,msg)
    else: require(math.isfinite(float(a)) and math.isclose(float(a),float(b),rel_tol=2e-12,abs_tol=2e-11),msg)
def load_npz(path):
    with np.load(path,allow_pickle=False) as z: return {k:z[k] for k in z.files}
def check_head(train):
    x=train["obs_q24"].astype(np.float64)/Q; y=train["label"]
    require(x.shape==(1536,4) and np.bincount(y,minlength=3).tolist()==[512]*3,"training shape/balance")
    require(np.allclose(x.mean(0),train["mean"],rtol=0,atol=1e-14),"training mean")
    require(np.allclose(x.std(0),train["std"],rtol=0,atol=1e-14),"training std")
    d=np.concatenate(((x-train["mean"])/train["std"],np.ones((1536,1))),axis=1)
    a=d.T@d+np.diag([.001]*4+[0.]); b=d.T@np.eye(3)[y]
    relative=float(np.max(np.abs(a@train["beta"]-b)))/(1+np.max(np.abs(a))*np.max(np.abs(train["beta"]))+np.max(np.abs(b)))
    require(relative<2e-12,"normal equations without refit")
    w=train["beta"][:4].T/train["std"]; bias=train["beta"][4]-w@train["mean"]
    require(np.allclose(w,train["weight"],rtol=2e-13,atol=2e-14),"folded weight")
    require(np.allclose(bias,train["bias"],rtol=2e-13,atol=2e-14),"folded bias")
    require(np.array_equal(np.rint(train["weight"]*Q).astype(np.int64),train["weight_q24"]),"quantized weights")
    require(np.array_equal(np.rint(train["bias"]*Q).astype(np.int64),train["bias_q24"]),"quantized bias")
    require(np.allclose(d.T@d,train["gram"],rtol=1e-13,atol=1e-12),"saved gram")
    require(np.allclose(b,train["cross"],rtol=1e-13,atol=1e-12),"saved cross")
    return relative
def ideal_coefficients(w,b):
    ratios=[float(v).as_integer_ratio() for v in [*w.ravel(),*b]]
    powers=[d.bit_length()-1 for _,d in ratios]; exponent=max(powers)
    vals=[num<<(exponent-p) for (num,d),p in zip(ratios,powers)]
    return np.array(vals[:12],dtype=object).reshape(3,4),np.array(vals[12:],dtype=object),exponent

def verify_scores(data,head):
    raw=data["obs_q24"]; flat=raw.reshape(-1,4); x=flat.astype(np.float64)/Q
    w=head["weight"]; b=head["bias"]
    # Every object dot-product multiply/add is Python arbitrary-integer arithmetic.
    total=flat.astype(object)@head["weight_q24"].T.astype(object)+head["bias_q24"].astype(object)*Q
    q=(np.sign(total)*(np.abs(total)//Q)).astype(np.int64)
    f=np.repeat(b[None,:],len(flat),axis=0)
    for j in range(4): f=np.add(f,np.multiply(x[:,j,None],w[None,:,j]))
    af=f.argmax(1).astype(np.uint8); aq=q.argmax(1).astype(np.uint8)
    sorted_q=np.sort(q,axis=1); gap=sorted_q[:,2]-sorted_q[:,1]
    am=np.where(gap<=Q//8,0,aq).astype(np.uint8)
    cent=np.array([[-3,-3,0,-3],[3,-3,3,0],[-3,3,-3,0]],dtype=np.int64)
    ac=(flat.astype(np.int64)@cent.T).argmax(1).astype(np.uint8)
    expected=[af,aq,am,ac,np.zeros(len(flat),dtype=np.uint8),
              np.full(len(flat),255,dtype=np.uint8),data["event"].ravel()]
    for k,act in enumerate(expected):
        require(np.array_equal(data["actions"][:,:,k].ravel(),act),"actions "+POLICIES[k])
    require(np.array_equal(data["head_q24_gap"].ravel(),gap),"saved low-margin gaps")
    wi,bi,power=ideal_coefficients(w,b)
    ideal=flat.astype(object)@wi.T+bi*Q
    idealwinner=ideal.argmax(1).astype(np.uint8)
    absq=np.abs(flat.astype(np.int64)).sum(1)
    lhs=np.abs(q.astype(object)*(1<<power)-ideal)*(2*Q)
    rhs=(absq.astype(object)+3*Q)*(1<<power)
    require(np.all(lhs<=rhs[:,None]),"exact rational Q24 bound")
    eq=(absq+3*Q).astype(np.float64)/(2*Q*Q)
    u=2.**-53; gamma=math.nextafter((8*u)/(1-8*u),math.inf)
    ef=np.empty((len(flat),3))
    for row in range(3):
        mag=np.full(len(flat),abs(b[row]))
        for col in range(4):
            term=np.nextafter(np.abs(x[:,col])*abs(w[row,col]),np.inf)
            mag=np.nextafter(mag+term,np.inf)
        ef[:,row]=np.nextafter(gamma*mag,np.inf)
    bounds=np.nextafter(ef+eq[:,None],np.inf)
    cert=np.ones(len(flat),dtype=bool); ix=np.arange(len(flat))
    nz=np.abs(np.r_[w.ravel(),b])
    safe=bool(np.all(nz[nz>0]>=2.**-900) and np.finfo(np.float64).nmant==52 and np.isfinite(f).all())
    for j in range(3):
        diff=np.nextafter(f[ix,af]-f[:,j],-np.inf)
        budget=np.nextafter(bounds[ix,af]+bounds[:,j],np.inf)
        cert &= (af==j)|(diff>budget)
    cert &= safe
    require(np.array_equal(data["head_certified"].ravel(),cert),"all-competitor certificate")
    require(np.all(aq[cert]==af[cert]),"certified actual-float parity")
    require(np.all(aq[cert]==idealwinner[cert]),"certified exact-ideal parity")
    shape=data["event"].shape
    return {"float_action":af.reshape(shape),"q_action":aq.reshape(shape),
            "q_gap":gap.reshape(shape),"q_scores":q.reshape(shape+(3,)),
            "safe":safe,"certified":cert.reshape(shape)}
def from_event_indices(actions,payload,history=False):
    n=len(payload); t=np.arange(n); ids=np.full((n,2),-1,dtype=np.int16)
    if history:
        ids[:,1]=t; ids[1:,0]=t[:-1]
    else:
        lw=np.maximum.accumulate(np.where(actions==1,t,-1))
        lr=np.maximum.accumulate(np.where(actions==2,t,-1))
        ids[:,1]=np.where(lw>lr,lw,-1)
        reset=np.flatnonzero(actions==2)
        for lo,hi in zip(np.r_[0,reset+1],np.r_[reset,n]):
            found=np.flatnonzero(actions[lo:hi]==1)
            if len(found): ids[lo+found[0]:hi,0]=lo+found[0]
    valid=ids>=0; values=np.where(valid,payload[np.maximum(ids,0)],0).astype(np.int16)
    return values,valid,ids
def verify_memory(data):
    for episode in range(data["event"].shape[0]):
        for k,name in enumerate(POLICIES):
            v,valid,ids=from_event_indices(data["actions"][episode,:,k],
                    data["payload_code"][episode],history=name=="history2_no_gate")
            require(np.array_equal(v,data["pred_value"][episode,:,k]),"memory value "+name)
            require(np.array_equal(valid,data["pred_valid"][episode,:,k]),"memory present "+name)
            require(np.array_equal(ids,data["pred_provenance"][episode,:,k]),"memory cue identity "+name)
