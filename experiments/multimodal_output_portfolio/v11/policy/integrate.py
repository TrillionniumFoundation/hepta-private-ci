"""Integrate missing labels exactly. The selector still sees only the visible inputs."""
from allocate import *

def conditional(p,y,mask):
    # In a fixed tie order, count the k leading scenes with exactly the observed
    # coordinates. Each has 4^(-missing) probability over the unobserved labels.
    z=joint(p)
    order=np.argsort(-z,axis=1,kind="stable")[:,:8]
    vis=(mask[:,None]>>np.arange(4))&1
    ok=((SCENES[order]==y[:,None,:])|~vis[:,None,:].astype(bool)).all(2)
    return 1.-np.cumsum(ok,axis=1)/(4.**(4-vis.sum(1)))[:,None]

def branch(folder,i,model):
    with np.load(folder/("extra%d.npz"%i)) as f:
        s,y=f["s"],f["y"]
    m=np.arange(len(s))%16
    p=probabilities(s,model)
    v=((m[:,None]>>np.arange(4))&1).astype(bool)
    p=np.where(v[:,:,None],p,.25)
    truth=priced(conditional(p,y,m))
    blind=1.-np.cumsum(topk(p),axis=1)
    direct=solve(priced(blind))
    with np.load(folder/"1.npz") as f:
        cal=data(f["s"],f["y"],model,True)
        calp=np.repeat(probabilities(f["s"],model),16,axis=0)
        calp[~np.tile(v[:16],(len(f["s"]),1))]=.25
        calint=conditional(calp,np.repeat(f["y"],16,axis=0),np.arange(len(calp))%16)
    fixed=solve(priced(cal[2]).mean(0,keepdims=True))
    quiet=solve(priced(calint).mean(0,keepdims=True))
    actions={"four":np.full_like(direct,4),"direct":direct,
             "mask":np.tile(fixed,(len(direct),1)),"integrated":np.tile(quiet,(len(direct),1)),
             "visible_perfect":solve(truth)}
    out={"condition":fixed[0].tolist(),"integrated":quiet[0].tolist()}
    ids=np.random.default_rng(262715+i).integers(0,len(direct),size=(9999,len(direct)))
    ref=select(truth,direct).mean(1)
    for name,a in actions.items():
        value=select(truth,a).mean(1)
        comp=np.log(ref[ids].mean(1)/value[ids].mean(1))/ETA
        out[name+"_score"]={"ce":float(np.log(value.mean())/ETA),
                            "direct_minus":[float(np.log(ref.mean()/value.mean())/ETA),
                            *np.quantile(comp,[.025,.975]).tolist()]}
    return out

if __name__=="__main__":
    w=np.array(json.loads((HERE/"weights.json").read_text())["calibration"])
    print(json.dumps({name:branch(Path(sys.argv[1]),i,w)
                      for i,name in enumerate(("fresh","shift"))},indent=2))
