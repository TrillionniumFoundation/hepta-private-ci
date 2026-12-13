"""Retime visible samples for the initial state. High-resolution actions are identical."""
from policy import np, hashlib, json, observation, encode, encoders, lock, estimate, apply, read, signature
from policy import PAIRS, SCHEDULE, ETA, aggregate, choices
from sensors import TR, TE, XX, YY
from time import perf_counter

VARIANTS = ("original","video","video_audio","all")
SPLITS = dict(fit=(100,16),policy=(200,20),dev=(300,5),test=(610,32),shift=(710,32))
ACOUSTIC = np.arange(128)[None]+np.array([1984,3264,4544,5824])[:,None]


def pixels(train,y):
    # Greedy reduction in regularized training squared error. All costs are paid at fit time.
    target=np.eye(4)[y]
    target-=target.mean(0)
    x=train.astype(float)
    x-=x.mean(0)
    h=x.T@x
    g=x.T@target
    h.flat[::len(h)+1]+=len(x)*.025
    sites=[]
    for _ in range(16):
        gain=(g*g).sum(1)/np.maximum(h.diagonal(),1.e-12)
        gain[sites]=-1
        i=int(gain.argmax())
        sites.append(i)
        coeff=h[:,i]/h[i,i]
        g-=np.outer(coeff,g[i])
        h-=np.outer(coeff,h[i])
    return sites


def cheap(packet,j,level,sites):
    if j==3 and level>=1:
        z=np.maximum(0,packet[3][[0,5,-1]].astype(float)/255.-.38)**2
        norm=z.sum((1,2))+.0001
        pos=np.stack([(z*g).sum((1,2))/norm for g in (XX,YY)],1)
        return (pos[-1]-pos[0])/3
    if j==1 and level>=2:
        wav=packet[1][ACOUSTIC].astype(float)/32768
        z=abs(np.fft.rfft(wav*np.hanning(128),axis=1))[:,:56]
        u=np.log(.01+z.reshape(4,14,4).mean(2))
        return (u-u.mean()).ravel()
    if j==2 and level>=3:
        return (packet[2].ravel()[sites]>127).astype(float)
    return encode(packet,j,False)


def prepare(split,sites=None):
    offset,n=SPLITS[split]
    y=np.tile(TE if split in ("test","shift") else TR,(n,1))
    seeds=100000*offset+np.arange(len(y))
    raw=[observation(r,i,split=="shift") for r,i in zip(y,seeds,strict=True)]
    if sites is None:
        assert split=="fit"
        sites=pixels(np.stack([s[2].ravel()>127 for s in raw]),y[:,2])
    detail=[np.stack([encode(r,j,True) for r in raw]) for j in range(4)]
    init=[np.stack([encode(r,j,False) for r in raw]) for j in range(4)]
    new=[None]+[np.stack([cheap(r,j,3,sites) for r in raw]) for j in range(1,4)]
    rows=[]
    for j in (None,3,1,2):
        if j is not None:
            init=init.copy()
            init[j]=new[j]
        rows.append((y,[init,detail],seeds))
    return rows,sites,raw


def live(raw,sites,encoder,policy):
    s=np.stack([read(encoder[0][j],cheap(raw,j,3,sites)[None])[0] for j in range(4)])[None]
    first=int(read(policy[1],signature(s)).argmin())
    u=read(encoder[1][first],encode(raw,first,True)[None])
    j=int(read(policy[2][first],signature(s,first,u)).argmin())
    action=choices(first)[j]
    second=next(k for k in PAIRS[action] if k!=first)
    v=read(encoder[1][second],encode(raw,second,True)[None])
    s[0,first]=u[0]
    s[0,second]=v[0]
    return s[0].argmax(-1),action,(first,second)


def study():
    fit,sites,_=prepare("fit")
    train=prepare("policy",sites)[0]
    dev=prepare("dev",sites)[0]
    fits=[]
    for a,b,c in zip(fit,train,dev,strict=True):
        enc=encoders(a)
        fits.append((enc,lock(enc,b,c)))
    out=dict(sites=sites,settings=[{k:{q:r[q] for q in ("reg","fixed")} for k,r in u.items()} for _,u in fits])
    for split in ("test","shift"):
        data,_,packets=prepare(split,sites)
        all_loss={}
        stats={}
        for name,(enc,ctl),record in zip(VARIANTS,fits,data,strict=True):
            y=record[0]
            pred,loss,errs=estimate(record,enc)
            actions={"oracle":loss.argmin(1)}
            for key,config in ctl.items():
                actions[key+"_fixed"]=np.full(len(y),config["fixed"])
                ini,feedback,first=apply(pred,config["ctl"])
                actions[key+"_initial"]=ini
                actions[key+"_feedback"]=feedback
            if name=="all":
                h=hashlib.sha256()
                for i,packet in enumerate(packets):
                    response,a,seq=live(packet,sites,enc,ctl["ndu"]["ctl"])
                    assert a==feedback[i] and seq[0]==first[i] and len(set(seq))==2
                    assert np.array_equal(response,pred[i,SCHEDULE[a],np.arange(4)].argmax(1))
                    h.update(bytes(seq)+bytes(response.tolist()))
                out[split+"_live_sha"]=h.hexdigest()
            stats[name]=dict(draft=(pred[:,0].argmax(-1)==y).mean(0).tolist(),plans={})
            for k,act in actions.items():
                row=loss[np.arange(len(y)),act]
                all_loss[name+"."+k]=row
                stats[name]["plans"][k]=dict(ce=aggregate(row),exact=float((row==0).mean()),mean=float(row.mean()),
                        allocation=np.bincount(act,minlength=6).tolist())
        def moments(loss):
            return np.exp(ETA*loss.reshape(-1,len(TE))).mean(0)
        resamples=np.random.default_rng(1835).integers(len(TE),size=(9999,len(TE)))
        goal=moments(all_loss["all.ndu_feedback"])
        paired={}
        for k,v in all_loss.items():
            if not k.startswith("all.") and not k.endswith("ndu_feedback"):
                continue
            other=moments(v)
            boot=np.log(goal[resamples].mean(1)/other[resamples].mean(1))/ETA
            paired[k]=[float(np.log(goal.mean()/other.mean())/ETA),*np.quantile(boot,[.025,.975]).tolist()]
        out[split]=dict(n=len(y),stats=stats,all_ndu_minus=paired)
    return out


if __name__=="__main__":
    print(json.dumps(study(),indent=2,allow_nan=False))
