"""Matching-block full-address sweep. Dense block, compressed 28-column projection."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from patch import init,need,sha,BLOCK,rewrite,choose,describe

def original(work,obj,spec,K):
    import numpy as np
    m,b,Q,inv,c=obj
    d=2560
    out={}
    amp,alpha,beta,scale,tb,gb=c
    full=np.zeros((20,32))
    sites=list(range(12))+[17,18,19,27,28,29,30,0]
    full[np.arange(20),sites]=amp
    full[-1,0]*=-1
    portable=K.Portable()
    def gate(L):return portable(L,Q[:,:32].T).astype('<f4')
    for label,W,base in [('drive',gate(full),0),('time',gate(.25*full),tb),
                        ('gate',gate(K.gate(BLOCK,d,alpha,beta)),gb)]:
        out[label+".weight"]=(np.tile(W,(20,1)) if label=="gate" else np.repeat(W,128,axis=0))
        out[label+".bias"]=np.full(d,base,dtype="<f4")
    data=(work/"signal/linked/source34.f32").read_bytes()
    need(sha(data)==spec["blocks.34.out.weight"])
    out["out.weight"]=np.frombuffer(data,"<f4").reshape(d,d)
    out["out.bias"]=np.zeros(d,"<f4")
    return out

def project(A,obj,block,which):
    import numpy as np
    _,bits,Q,_,_=obj
    L,d,_=bits.shape
    ids=BLOCK*d+np.arange(d)
    x=A.pairs(ids,d)
    src=x[:d:128]@Q[:,:32].astype("<f4").T
    ask=x[d:d+128]@Q[:,:32].astype("<f4").T
    read=Q[:,32:].T.astype("<f4")*4096
    base=ask@read.T
    def norm(z):return z/np.sqrt((z*z).mean(1,keepdims=True)+1.e-6)
    def transform(z,k):return z@block[k+".weight"].T+block[k+".bias"]
    def prep(z):
        z=norm(z)
        return transform(z,"drive"),.05+.95*A.logistic(transform(z,"time"))
    B=H=np.full((20,d),.5,dtype="<f4")
    B,H=A.step(*prep(src),B,H)
    drv,dt=prep(ask)
    mask=A.logistic(transform(norm(ask),"gate"))
    kernel=(read.astype("f8")@block["out.weight"].astype("f8"))/np.sqrt(L)
    stats={}
    target=bits[BLOCK]
    for mode in which:
        z=np.empty((20,128,28),dtype="<f4")
        for j in range(0,128,8):
            group=slice(j,j+8)
            time=dt[None,group]
            if mode=="mixed":
                time=(((ids.reshape(20,128)[:,group]*73+19)%257)/128).astype("<f4")[:,:,None]
            elif mode!="nominal":time=np.full((1,8,1),float(mode),dtype="<f4")
            h,_=A.step(drv[None,group],time,B[:,None,:],H[:,None,:])
            z[:,group]=((6*(h-.375))*mask[None,group])@kernel.T+base[None,group]
        raw=z.reshape(d,28)
        signed=(target.astype("f8")*2-1)*raw
        got=(raw>0).astype("u1")
        stats[mode]=dict(errors=int((got!=target).sum()),minimum_margin=float(signed.min()),
                  count=raw.size,passes_09=bool(signed.min()>.9),readback=sha(got))
    return stats

def run(work):
    import numpy as np
    obj,spec,K,A=init(work)
    parent=original(work,obj,spec,K)
    raw=obj[1][BLOCK]
    P=2*raw.astype("f8").reshape(20,128,28)-1
    slot=choose(P)
    w=rewrite(parent,obj,"local",slot)
    report=json.loads((D/"FIRST.json").read_bytes())
    need(describe(parent,w)==report["edits"]["local"],"different rewrite")
    q,i,j=slot
    # A subsequent edit differentiating the two merged sources needs a new certificate.
    P[j,q,0]*=-1
    altered=list(obj)
    altered[1]=obj[1].copy()
    altered[1][BLOCK]=(P.reshape(2560,28)>0).astype("u1")
    blocked=False
    try:rewrite(parent,altered,"local",slot)
    except ValueError as ex:blocked=str(ex)=="unsafe merge"
    need(blocked)
    return dict(full_network=False,target=sha(raw),stale_split_rejected=blocked,
                original=project(A,obj,parent,("nominal","2")),
                gated=project(A,obj,w,("nominal","0","2","mixed","8")))

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
