"""Full-information supervised continuation fitting with the same two paid actions for all policies."""
from sensors import np,sys,Path,json,hashlib,read,fit,observation,encode,dataset,encoders,scores
from itertools import combinations

ETA=3.
PAIRS=list(combinations(range(4),2))
SCHEDULE=np.array([[int(k in p) for k in range(4)] for p in PAIRS])


def outcomes(s,y):
    heads=np.arange(4)
    paths=np.stack([s[:,row,heads].argmax(-1) for row in SCHEDULE],axis=1)
    nerr=(paths!=y[:,None,:]).sum(2)
    return .45*(nerr>0)+.55*nerr/4,nerr


def signature(draft,first=None,detail=None):
    rank=np.sort(draft,axis=-1)
    margins=rank[:,:,3]-rank[:,:,2]
    # Do not use shape/color/count/direction values or the held-out combination equation.
    x=[margins,margins**2,np.exp(-5*margins),np.exp(-14*margins),
       rank[:,:,3],rank[:,:,0],np.column_stack([margins[:,i]*margins[:,j] for i,j in PAIRS])]
    if first is not None:
        a=np.sort(detail,axis=-1)
        gain=a[:,3]-a[:,2]
        diff=(draft[:,first].argmax(1)!=detail.argmax(1)).astype(float)
        x.extend([gain[:,None],diff[:,None],gain[:,None]*margins,diff[:,None]*margins])
    return np.column_stack(x)


def choices(k):
    return np.array([i for i,p in enumerate(PAIRS) if k in p])


def risk(l,eta):
    return l if eta==0 else np.expm1(l*eta)/eta


def train(s,loss,eta,reg):
    x=signature(s[:,0])
    val=risk(loss,eta)
    base=val-val.mean(1,keepdims=True)
    direct=fit(x,base,reg)
    folds=np.arange(len(loss))//192%4
    # Every block of 192 contains all fitting scenes once. Critic targets for stage 1 use held-out choices.
    next_cost=np.empty((len(s),4))
    second=[]
    for k in range(4):
        z=signature(s[:,0],k,s[:,1,k])
        opts=choices(k)
        rel=val[:,opts]-val[:,opts].mean(1,keepdims=True)
        for j in range(4):
            tr=folds!=j
            pred=read(fit(z[tr],rel[tr],reg),z[~tr]).argmin(1)
            next_cost[~tr,k]=val[~tr,opts[pred]]
        second.append(fit(z,rel,reg))
    first=fit(x,next_cost-next_cost.mean(1,keepdims=True),reg)
    return direct,first,second


def apply(s,policy):
    direct,first,second=policy
    x=signature(s[:,0])
    init=read(direct,x).argmin(1)
    k=read(first,x).argmin(1)
    adapt=np.empty_like(k)
    for i in range(4):
        q=k==i
        z=signature(s[q,0],i,s[q,1,i])
        adapt[q]=choices(i)[read(second[i],z).argmin(1)]
    return init,adapt,k


def live(enc,policy,packet):
    # Only the selected high-resolution encoders execute.
    draft=np.stack([read(enc[0][j],encode(packet,j,False)[None])[0] for j in range(4)])[None]
    _,a,b=policy
    i=int(read(a,signature(draft)).argmin())
    detail=read(enc[1][i],encode(packet,i,True)[None])
    p=int(choices(i)[read(b[i],signature(draft,i,detail)).argmin()])
    j=next(k for k in PAIRS[p] if k!=i)
    final=draft[0].copy()
    final[i]=detail[0]
    final[j]=read(enc[1][j],encode(packet,j,True)[None])[0]
    return final.argmax(1),p,(i,j)


def estimate(data,models):
    s=scores(data,models)
    loss,errors=outcomes(s,data[0])
    return s,loss,errors


def lock(enc,policy,dev):
    a,t,_=estimate(policy,enc)
    b,l,_=estimate(dev,enc)
    params={}
    for name,eta in (("rn",0.),("ndu",ETA)):
        trial=[]
        for reg in (.001,.01,.05,.2,1.):
            ctl=train(a,t,eta,reg)
            initial,feedback,_=apply(b,ctl)
            results=[float(risk(l[np.arange(len(l)),idx],eta).mean()) for idx in (initial,feedback)]
            trial.append([reg,ctl,results])
        j,k=[int(np.argmin([q[2][i] for q in trial])) for i in range(2)]
        params[name]=dict(reg=[trial[j][0],trial[k][0]],fixed=int(risk(l,eta).mean(0).argmin()),
            ctl=(trial[j][1][0],*trial[k][1][1:]),selection=[(q[0],q[2]) for q in trial])
    return params


def aggregate(a):
    return float(np.log(np.exp(ETA*a).mean())/ETA)


def evaluate(data,models,params,shift):
    s,l,e=estimate(data,models)
    y,_,seeds=data
    actions={"oracle":l.argmin(1)}
    for name,row in params.items():
        actions[name+"_fixed"]=np.full(len(y),row["fixed"])
        ini,adp,first=apply(s,row["ctl"])
        actions[name+"_initial"]=ini
        actions[name+"_feedback"]=adp
    # Compute the real path, including serial feature extraction, and audit independently.
    ctr=params["ndu"]["ctl"]
    receipt=hashlib.sha256()
    for idx in range(len(y)):
        raw=observation(y[idx],seeds[idx],shift)
        final,act,seq=live(models,ctr,raw)
        assert act==actions["ndu_feedback"][idx] and len(set(seq))==2
        assert seq[0]==first[idx]
        expected=s[idx,SCHEDULE[act],np.arange(4)].argmax(1)
        assert np.array_equal(final,expected)
        receipt.update(bytes(seq)+bytes(final.tolist()))
    samples=np.arange(len(y))
    pathloss={name:l[samples,ids] for name,ids in actions.items()}
    estimates={k:dict(ce=aggregate(v),mean=float(v.mean()),exact=float((v==0.).mean()),
                      multiple=float((e[samples,actions[k]]>1).mean()),
                      allocation=np.bincount(actions[k],minlength=6).tolist()) for k,v in pathloss.items()}
    clusters=np.unique(y,axis=0,return_inverse=True)[1].reshape(-1)
    states=np.eye(clusters.max()+1)[clusters].T
    states/=states.sum(1,keepdims=True)
    boot=np.random.default_rng(3912).integers(len(states),size=(9999,len(states)))
    def moment(v):
        return (states@np.exp(ETA*v))[boot].mean(1)
    base=moment(pathloss["ndu_feedback"])
    compare={k:np.quantile(np.log(base/moment(v))/ETA,[.025,.975]).tolist()
             for k,v in pathloss.items() if k not in ("ndu_feedback","oracle")}
    return dict(n=len(y),typed_accuracy=(s.argmax(3)==y[:,None]).mean(0).tolist(),
           live_digest=receipt.hexdigest(),checks=len(y),scores=estimates,ndu_feedback_minus=compare)


def run():
    enc=encoders(dataset("fit"))
    opt=lock(enc,dataset("policy"),dataset("dev"))
    record={name:{k:v for k,v in row.items() if k!="ctl"} for name,row in opt.items()}
    for split in ("test","shift"):
        record[split]=evaluate(dataset(split),enc,opt,split=="shift")
    return record


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
