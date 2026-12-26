"""Fit from train and dev packets only. Score retained models in a fresh process."""
from network import (np,m,Path,sys,json,MODES,SEEDS,ETA,WIDTH,start,inputs,packet,prepare,
                     train_step,evaluate,deploy,hash_model,errors,roll,visible)
import os,subprocess

CHECK=(0,1,2,4,6,8,12,16,24,32,48,64,96,128)
COEFF=(0.,1.5)


def load(cache,extra):
    assert m.sha((extra/"events.npz").read_bytes())=="bf6f96e4d0b4c7f58ace7b238f53ea74f40a234b5cb61b5824a96a1a47414207"
    assert m.sha((extra/"sources.json").read_bytes())=="ee94bd078adc7ee0af6c4460c9cbaa8410f82d96cea40b6884dec8ce62db48fe"
    d,_=m.load_cache(cache)
    e,_=m.load_cache(cache,extra)
    return d+[e[-1]]


def balanced(a):
    labels,idx,counts=np.unique(a,return_inverse=True,return_counts=True)
    return 1./(len(labels)*counts[idx])


def score(actors,pi,loss,eta=ETA):
    alpha=balanced(actors)
    value=(loss if eta==0. else np.exp(loss*eta))
    cols=np.column_stack([value[np.arange(len(pi)),pi.argmax(1)],(pi*value).sum(1),value])
    vals=alpha@cols
    return vals if eta==0. else np.log(vals)/eta


def fit(train,dev,mode,seed,eta,width=32,end=96,rate=.025,record=CHECK,features=0):
    a,x,y=train
    b,u,v=dev
    if max(a)>=48 or min(b)<48 or max(b)>=64:
        raise ValueError("fitting and development actor boundaries")
    prep=prepare(x,y,features)
    x=inputs(prep,x)
    u=inputs(prep,u)
    alpha=balanced(a)
    p=start(seed,width,[z.shape[1] for z in x[:3]])
    first={k:v.copy() for k,v in p.items()}
    mom={k:np.zeros_like(v) for k,v in p.items()}
    sq={k:np.zeros_like(v) for k,v in p.items()}
    choices=[]
    risk=np.inf
    for t in range(end+1):
        value,g=train_step(p,prep,mode,x,y,alpha,eta)
        if t in record or t==end:
            q,d,_,_=evaluate(p,prep,mode,u,v)
            sc=score(b,q,d)
            choices.append([t,float(value),*map(float,sc[:2]),int(sc[2:].argmin()),float(sc[2:].min())])
            if sc[0]<risk:
                best={k:v.copy() for k,v in p.items()}
                which=len(choices)-1
                risk=sc[0]
        if t==end:
            break
        for k in p:
            # Match optimizer and rates across all state controls and utility coefficients.
            lr=rate*(.35 if k=="base" else 2. if k in ("actor","prior") else 1.)
            mom[k]=.9*mom[k]+.1*g[k]
            sq[k]=.999*sq[k]+.001*g[k]**2
            p[k]-=lr*(mom[k]/(1-.9**(t+1)))/(np.sqrt(sq[k]/(1-.999**(t+1)))+1.e-8)
    movement={k:float(np.linalg.norm(best[k]-first[k])) for k in best}
    return best,prep,dict(dev=choices,pick=which,change=movement,digest=hash_model(best))


def tag(mode,seed,eta):
    return f"{mode}-{seed}-{eta}"


def write_checkpoint(dest,p,prep,mode,fixed):
    np.savez(dest,mode=np.asarray(mode),fixed=np.asarray(fixed),
             **{"p_"+k:v for k,v in p.items()},**{"d_"+k:v for k,v in prep.items()})


def read_checkpoint(dest):
    with np.load(dest,allow_pickle=False) as z:
        p={k[2:]:z[k] for k in z if k.startswith("p_")}
        prep={k[2:]:z[k] for k in z if k.startswith("d_")}
        return p,prep,str(z["mode"]),int(z["fixed"])


def infer(folder):
    # Only sanitized prompts and prefix arrays enter this subprocess.
    for split in ("reference","additional"):
        with np.load(folder/(split+".npz"),allow_pickle=False) as z:
            x=visible(z["words"].tolist(),z["audio"],z["video"])
        for ckpt in sorted(folder.glob("model-*.npz")):
            p,prep,mode,_=read_checkpoint(ckpt)
            out,a,n=deploy(p,prep,mode,inputs(prep,x))
            np.savez(folder/(split+"-"+ckpt.name),actions=a,counts=n,**{"lane"+str(j):v for j,v in enumerate(out)})


def train(cache,extra,folder,seeds=SEEDS,modes=MODES,coeffs=COEFF,end=128,width=32,rate=.025,features=0):
    os.umask(0o077)
    folder.mkdir(parents=True,exist_ok=False)
    data=load(cache,extra)
    train,dev=map(packet,data[:2])
    records={}
    for mode in modes:
        for seed in seeds:
            for eta in coeffs:
                p,prep,row=fit(train,dev,mode,seed,eta,width,end,rate,features=features)
                best=row["dev"][row["pick"]]
                name=tag(mode,seed,eta)
                file=folder/("model-"+name+".npz")
                write_checkpoint(file,p,prep,mode,best[4])
                p2,prep2,mode2,fix=read_checkpoint(file)
                assert mode==mode2 and best[4]==fix
                assert hash_model(p2)==row["digest"] and hash_model(prep2)==hash_model(prep)
                records[name]=row
                (folder/"training.json").write_text(json.dumps(records,allow_nan=False))
                print(name,best,flush=True)
    return records


def run(cache,extra,folder):
    data=load(cache,extra)
    records=json.loads((folder/"training.json").read_text())
    for name,row in zip(("reference","additional"),data[2:],strict=True):
        np.savez(folder/(name+".npz"),words=np.array(row[1]),audio=row[3][:,:20],video=row[4][:,:5])
    subprocess.run([sys.executable,"-B",__file__,"infer",str(folder)],check=True,cwd=folder)
    return assess(data,folder,records)


def assess(data,folder,records):
    result={}
    for name,row in zip(("reference","additional"),data[2:],strict=True):
        actors,x,y=packet(row)
        uids=np.unique(actors)
        def per(v):
            return np.array([v[actors==j].mean(0) for j in uids])
        by={}
        runs={}
        for key,metadata in records.items():
            p,prep,mode,fix=read_checkpoint(folder/("model-"+key+".npz"))
            assert hash_model(p)==metadata["digest"]
            features=inputs(prep,x)
            pi,loss,base,last=evaluate(p,prep,mode,features,y)
            with np.load(folder/(name+"-model-"+key+".npz"),allow_pickle=False) as z:
                a=z["actions"]
                cnt=z["counts"]
                out=[z["lane"+str(j)] for j in range(4)]
            assert np.array_equal(a,pi.argmax(1)) and np.array_equal(cnt,np.bincount(a,minlength=4))
            e=errors(out,y,prep["variance"],True)[0]
            expect=np.where(np.eye(4,dtype=bool)[a],last,base)
            err=float(abs(e-expect).max())
            assert err<1.e-10
            chosen=loss[np.arange(len(a)),a]
            soft=(pi*np.exp(ETA*loss)).sum(1)
            fixed=loss[:,fix]
            means=per(np.column_stack([np.exp(ETA*chosen),soft,np.exp(ETA*fixed),chosen,e]))
            ce=np.log(means[:,:3].mean(0))/ETA
            group,seed,coef=key.split("-")
            by.setdefault(group+"-"+coef,[]).append(means)
            runs[key]=dict(ce=ce.tolist(),mean=float(means[:,3].mean()),counts=cnt.tolist(),max_error=err,
                           head_error=means[:,4:].mean(0).tolist(),extra_rows=int(cnt@np.array(WIDTH)))
            if group=="event":
                runs[key]["activity"]=[float((abs(v[1])>0).mean()) for v in roll(p,mode,features)]
        aggregate={k:np.mean(v,axis=0) for k,v in by.items()}
        report={}
        for k,v in aggregate.items():
            avg=v.mean(0)
            report[k]=dict(ce=(np.log(avg[:3])/ETA).tolist(),mean=float(avg[3]),
                     error=avg[4:].tolist(),seeds=len(by[k]))
        tests={}
        boots=np.random.default_rng(412513).integers(len(uids),size=(9999,len(uids)))
        def compare(key,a,b):
            assert a.shape==b.shape
            x=a[:,0]
            y=b[:,0]
            trial=np.log(x[boots].mean(1)/y[boots].mean(1))/ETA
            tests[key]=dict(delta=float(np.log(x.mean()/y.mean())/ETA),wins=int((x<y).sum()),
                      ci=np.quantile(trial,[.025,.975]).tolist())
        for k,v in aggregate.items():
            compare(k+"_vs_fixed",v[:,0:1],v[:,2:3])
            kind,r=k.split("-")
            if kind=="event":
                for control in ("linear","smooth"):
                    alt=control+"-"+r
                    if alt in aggregate:
                        compare(k+"_vs_"+control,v,aggregate[alt])
            if r=="1.5" and kind+"-0.0" in aggregate:
                compare(k+"_vs_neutral",v,aggregate[kind+"-0.0"])
        result[name]=dict(n=len(actors),actors=len(uids),runs=runs,summary=report,tests=tests)
    (folder/"results.json").write_text(json.dumps(result,allow_nan=False))
    print(json.dumps({k:{"summary":v["summary"],"tests":v["tests"]} for k,v in result.items()},allow_nan=False))
    return result


if __name__=="__main__":
    if sys.argv[1]=="infer":
        infer(Path(sys.argv[2]))
    elif sys.argv[1]=="train":
        train(*[Path(a).resolve() for a in sys.argv[2:5]],features=int(sys.argv[5]) if len(sys.argv)>5 else 0)
    elif sys.argv[1]=="score":
        run(*[Path(a).resolve() for a in sys.argv[2:5]])
    else:
        raise ValueError("choose train or score")
