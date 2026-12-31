from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

from contract import np,load,model,need,sha,equilibrium
import base64

REP=("hcsn","ewma")
K=(4,8,12,16)
T=(2,3,4,5)
def build(cells):
    bank=model.ObservationBank(cells)
    kernels=np.empty((2,4,2,2),dtype="f8")
    for i,(pn,hn) in enumerate(((10,0),(13,1),(13,9),(13,18))):
        p=pn/16
        h=hn/64
        trans=np.array([[1-h,h],[h,1-h]])
        for d in range(2):
            kernels[d,i]=np.array([p if y==d else 1-p for y in (0,1)])[:,None]*trans
    arrays={"observe":kernels,"limit":np.array([.25]),"thresholds":np.array(T)}
    for rep in REP:
        r=equilibrium(cells) if rep=="hcsn" else np.array([1,-1,1,-1])
        a=arrays[rep+"_prior"]=bank.prior(rep)
        need(np.isclose(2*a[1,0],1/r[0]))
        for k in K:
            f=a.copy()
            for idx in (0,2):
                feature=4+model.TRIPLES.index((idx,idx,idx))
                f[:,feature]=np.array([-.5,.5])*k/(r[idx]**3)
            arrays[rep+"_c"+str(k)]=f
        # Original 24 columns preserved byte-for-byte. Last two columns
        # cancel old output on support and write naturally signed slow-ready.
        extra=np.zeros((2,26))
        extra[:,:24]=a
        extra[:,24]=-a[:,0]
        extra[:,25]=np.array([-.5,.5])/r[3]
        arrays[rep+"_switch"]=extra
    return arrays

def serialize(cells):
    data={"schema":"HCSN.PST1","core":[c.identity for c in cells.values()],"fields":{}}
    for n,v in build(cells).items():
        a=v.astype("<f4")
        raw=a.tobytes()
        err=float(abs(a.astype("f8")-v).sum())
        need(err<=1e-3)
        data["fields"][n]=dict(shape=list(a.shape),f32le=base64.b64encode(raw).decode(),
                    sha256=sha(raw),l1=err)
    return (json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def read(cells,raw):
    obj=json.loads(raw)
    need(obj["schema"]=="HCSN.PST1")
    need(obj["core"]==[c.identity for c in cells.values()])
    models={}
    for k,e in obj["fields"].items():
        b=base64.b64decode(e["f32le"],validate=True)
        need(sha(b)==e["sha256"])
        x=np.frombuffer(b,"<f4").reshape(e["shape"])
        need(np.isfinite(x).all())
        if k.startswith(REP):need(np.array_equal(x[0],-x[1]))
        models[k]=x
    need(np.array_equal(models["thresholds"],T))
    need(np.array_equal(models["observe"].sum(axis=(0,2)),np.ones((4,2))))
    return models

def observe(field,state,observations):
    # Accepted feature is the observed sign only. No scenario, timing
    # metadata, final-label truth, ID, switch schedule, or end length.
    signs=np.asarray(observations)
    need(signs.ndim==1 and (abs(signs)==1).all() and state.shape==(len(signs),4,2))
    kernel=field["observe"][(signs>0).astype("u1")]
    out=kernel[:,:,:,0]*state[:,:,None,0]+kernel[:,:,:,1]*state[:,:,None,1]
    return out/out.sum(axis=(1,2),keepdims=True)
def start(n):
    return np.full((n,4,2),.125)
def evidence(field,stream):
    belief=start(len(stream))
    for symbol in stream.T:belief=observe(field,belief,symbol)
    return belief
def support(field,rep,u,belief,t):
    weight=belief.sum(axis=2)
    prior=model.score(field[rep+"_prior"],u)
    return ((weight[:,0]>t*weight[:,1:].max(axis=1))&(abs(prior)<=field["limit"][0]))
def margin(field,rep,u,belief,key):
    if key.startswith("s"):
        t=field["thresholds"][T.index(int(key[1:]))]
        mask=support(field,rep,u,belief,t)
        design=np.column_stack((u,u[:,[0,3]]*mask[:,None]))
        return model.score(field[rep+"_switch"],design)
    return model.score(field[rep+"_"+key],u)
def choices(family):
    if family=="fixed":return tuple("c"+str(k) for k in K)
    if family=="adaptive":return tuple("s"+str(t) for t in T)
    raise ValueError("readout contract")
def pick(family,changes):
    rows=[]
    for key in choices(family):
        a,b,c=changes[key]
        if a>=.05 and b>=-.02 and c>=-.02:
            rows.append((a,min(b,c),int(key[1:])*(1 if family=="adaptive" else -1),key))
    return max(rows)[-1] if rows else "prior"
def passes(k,changes):
    return k!="prior" and len(changes)==6 and all(x>=(.05 if j in (0,3) else -.02)
                                               for j,x in enumerate(changes))
if __name__=="__main__":sys.stdout.buffer.write(serialize(load()))
