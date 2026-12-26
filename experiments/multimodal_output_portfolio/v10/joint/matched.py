"""Equal-frequency control and attribution at fixed external risk sensitivity."""
from train import *
from network import HERE


def crossed(matrix):
    # Rows supply the generator and columns supply the independently run controller.
    z=matrix
    gen=.5*((z[...,1,0]-z[...,0,0])+(z[...,1,1]-z[...,0,1]))
    ctl=.5*((z[...,0,1]-z[...,0,0])+(z[...,1,1]-z[...,1,0]))
    total=z[...,1,1]-z[...,0,0]
    np.testing.assert_allclose(gen+ctl,total,rtol=0.,atol=5.e-15)
    return np.stack([total,gen,ctl],-1)


def independent(moment,actions):
    # Every permutation has exactly the same controller calls and decoded row count.
    freq=np.bincount(actions,minlength=4)
    assert freq.sum()==len(moment)
    return moment.mean(0)@(freq/len(actions))


def study(row,folder,metadata):
    actors,x,y=packet(row)
    uids=np.unique(actors)
    groups=[np.flatnonzero(actors==g) for g in uids]
    draw=np.random.default_rng(412513).integers(len(groups),size=(9999,len(groups)))
    results={}
    for family in MODES:
        moments=[]
        for seed in SEEDS:
            policies=[]
            models=[]
            for eta in COEFF:
                key=tag(family,seed,eta)
                p,prep,mode,fix=read_checkpoint(folder/("model-"+key+".npz"))
                assert hash_model(p)==metadata[key]["digest"]
                pi,loss,*_=evaluate(p,prep,mode,inputs(prep,x),y)
                policies.append(pi.argmax(1))
                models.append(np.exp(ETA*loss))
            matrix=np.zeros((len(groups),2,3))
            for u,g in enumerate(groups):
                for j,matrix_j in enumerate(models):
                    for k,acts in enumerate(policies):
                        matrix[u,j,k]=matrix_j[g,acts[g]].mean()
                    matrix[u,j,2]=independent(matrix_j[g],policies[j][g])
            moments.append(matrix)
        agg=np.mean(moments,axis=0)
        ce=np.log(agg.mean(0))/ETA
        draws=np.log(agg[draw].mean(1))/ETA
        pair=crossed(ce[:,:2])
        dist=crossed(draws[:,:,:2])
        independent_scores=[]
        for index in (0,1):
            d=draws[:,index,index]-draws[:,index,2]
            independent_scores.append(dict(d=float(ce[index,index]-ce[index,2]),
                      ci=np.quantile(d,[.025,.975]).tolist(),
                      wins=int((agg[:,index,index]<agg[:,index,2]).sum())))
        results[family]=dict(ce=ce.tolist(),effect=pair.tolist(),
                  effect_ci=np.quantile(dist,[.025,.975],axis=0).T.tolist(),
                  equal_frequency=independent_scores)
    return results


def summarize(cache,extra,folder):
    data=load(cache,extra)
    rows=json.loads((folder/"training.json").read_text())
    results=json.loads((folder/"results.json").read_text())
    for name,row in zip(("reference","additional"),data[2:],strict=True):
        effect=study(row,folder,rows)
        for mode in MODES:
            for j,eta in enumerate(COEFF):
                key=mode+"-"+str(eta)
                assert abs(effect[mode]["ce"][j][j]-results[name]["summary"][key]["ce"][0])<1.e-12
        results[name]["decomposition"]=effect
    output=folder/"analysis.json"
    output.write_text(json.dumps(results,allow_nan=False))
    print(json.dumps({name:rec["decomposition"] for name,rec in results.items()}))


def validate(folders):
    records=[]
    for projection,folder in enumerate(folders):
        rows=json.loads((folder/"training.json").read_text())
        assert len(rows)==len(MODES)*len(SEEDS)*len(COEFF)
        risks=[]
        for key,entry in rows.items():
            p,prep,kind,fix=read_checkpoint(folder/("model-"+key+".npz"))
            assert int(prep.get("projection",0))==projection
            assert hash_model(p)==entry["digest"]
            assert kind==key.split("-")[0]
            selection=entry["dev"][entry["pick"]]
            assert selection[2]==min(a[2] for a in entry["dev"])
            assert selection[4]==fix
            risks.append(selection[2])
        records.append(dict(projection=projection,
                    score=float(np.log(np.exp(ETA*np.array(risks)).mean())/ETA),
                    params=sum(x.size for x in p.values()),models=len(rows)))
    return dict(dev=records,compressed=min(records[1:],key=lambda r:r["score"])["projection"])


if __name__=="__main__":
    if sys.argv[1]=="validate":
        print(json.dumps(validate(list(map(Path,sys.argv[2:]))),indent=2))
    elif sys.argv[1]=="analyze":
        summarize(*map(Path,sys.argv[2:]))
    else:
        raise ValueError("validate or analyze")
