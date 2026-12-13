"""Five-character reading with entropy-based sample placement and optional simulator-informed detail."""
from acoustic import prepare,replace,check,aggregate,SPLITS,encoders,np,lock,json,ETA,encode,observation,TE
from sensors import COUNT,fit,read
from sampling import cheap
from policy import signature,choices,PAIRS,SCHEDULE
from hashlib import sha256
from pathlib import Path

SPLITS.update(test=(1010,32),shift=(1110,32))
Z,W=np.polynomial.legendre.leggauss(8)
P=.10+.67*(.025+1.075*(Z+1)/2)
NAMES=("acoustic","stratified","likelihood")


def layout():
    def h(column):
        f=np.unique(COUNT[:,column],return_counts=True)[1]/4
        return -float(f@np.log(f))
    return sorted(range(15),key=lambda j:(-h(j%5),j%5,j//5))[:5]


PICKS=layout()


def sketch(text):
    w=text.replace(" ","")
    return np.mean([COUNT[:,i%5]==w[i] for i in PICKS],axis=0)


def posterior(text):
    word=np.array(list(text.replace(" ",""))).reshape(3,5)
    match=word[None]==COUNT[:,None]
    # The mask replaces each character by the corresponding character of a uniform random word.
    hit=match.mean(0)
    prob=(1-P[:,None,None,None])*match+P[:,None,None,None]*hit
    integral=W@prob.prod(axis=(2,3))
    return integral/integral.sum()


def assemble(split,sites):
    pool,sites,raw=prepare(split,sites)
    a=replace(pool[-1],raw,1,None)
    y,(coarse,detail),s=a
    new=[np.stack([sketch(x[0]) for x in raw])]+coarse[1:]
    alt=[np.stack([posterior(x[0]) for x in raw])]+detail[1:]
    return [a,(y,[new,detail],s),(y,[new,alt],s)],sites,raw


def fit_text():
    fit_data,sites,_=assemble("fit",None)
    plan=assemble("policy",sites)[0]
    dev=assemble("dev",sites)[0]
    rows=[]
    for j,d in enumerate(fit_data):
        enc=encoders(d)
        if j==2:
            enc[1][0]=(np.zeros(4),np.ones(4),np.eye(4),np.zeros(4))
        ctl=lock(enc,plan[j],dev[j])
        rows.append((enc,ctl))
    return sites,rows


def live(raw,sites,enc,ctl,j):
    from acoustic import extract
    def low(i):
        return cheap(raw,i,3,sites) if i or not j else sketch(raw[0])
    def detail(i):
        if i==1:
            v=extract(raw)[0]
        elif i==0 and j==2:
            v=posterior(raw[0])
        else:
            v=encode(raw,i,True)
        return read(enc[1][i],v[None])
    x=np.stack([read(enc[0][i],low(i)[None])[0] for i in range(4)])[None]
    _,a,b=ctl["ndu"]["ctl"]
    first=int(read(a,signature(x)).argmin())
    u=detail(first)
    path=choices(first)[read(b[first],signature(x,first,u)).argmin()]
    second=next(k for k in PAIRS[path] if k!=first)
    x[0,first]=u[0]
    x[0,second]=detail(second)[0]
    return x[0].argmax(-1),path,(first,second)


def study():
    out=dict(locations=PICKS)
    sites,rows=fit_text()
    for split in ("test","shift"):
        group,_,raw=assemble(split,sites)
        losses={}
        report={}
        for j,(name,d,(enc,ctl)) in enumerate(zip(NAMES,group,rows,strict=True)):
            ls,t,actions=check(d,enc,ctl)
            y=d[0]
            h=sha256()
            for i,r in enumerate(raw):
                pred,act,seq=live(r,sites,enc,ctl,j)
                assert len(set(seq))==2 and act==actions["ndu_feedback"][i]
                assert np.array_equal(t[i,SCHEDULE[act],np.arange(4)].argmax(1),pred)
                h.update(bytes(seq)+bytes(pred.tolist()))
            report[name]=dict(n=len(raw),sha=h.hexdigest(),text_correct=(t[:,:,0].argmax(2)==y[:,0,None]).mean(0).tolist(),
              scores={p:dict(exact=float((v==0).mean()),ce=aggregate(v),mean=float(v.mean())) for p,v in ls.items()})
            losses[name]=ls["ndu_feedback"]
        idx=np.random.default_rng(17441).integers(len(TE),size=(9999,len(TE)))
        def moment(v):
            return np.exp(ETA*v.reshape(-1,len(TE))).mean(0)[idx].mean(1)
        for name in NAMES[1:]:
            report[name]["vs_acoustic"]=np.quantile(np.log(moment(losses[name])/moment(losses[NAMES[0]]))/ETA,
                                                    [.025,.975]).tolist()
        out[split]=report
    return out


if __name__=="__main__":
    print(json.dumps(study(),indent=2,allow_nan=False))
