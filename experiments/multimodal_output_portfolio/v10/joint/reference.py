"""Paired comparison against the V9 late controller, plus the 96-coordinate repair."""
from repair import *
import timing


def actor_means(ids,values):
    return np.array([values[ids==j].mean(0) for j in np.unique(ids)])


def risk(values):
    return float(np.log(values.mean())/ETA)


def paired(a,b,draw):
    delta=np.log(a[draw].mean(1)/b[draw].mean(1))/ETA
    return [risk(a)-risk(b),*np.quantile(delta,[.025,.975]).tolist(),int((a<b).sum())]


def previous(data,event):
    actors,states,pred,targets,w=m.banks(data,event)
    v=m.costs(pred,targets,w)[0]
    plan,_,ix,first,_=timing.policies(actors,states,pred,v)
    assert first==1
    return actor_means(actors[ix],v[ix,plan["late"][ix]])


def aggregate(data,folders):
    split1,split2=np.split(np.arange(len(data[2][0])+len(data[3][0])),[len(data[2][0])])
    report={}
    for group,row in [("reference",data[2]),("additional",data[3])]:
        actors,x,y=packet(row)
        old=previous(data[:2]+[row],False)
        old_event=previous(data[:2]+[row],True)
        n=len(old)
        draw=np.random.default_rng(412513).integers(n,size=(9999,n))
        source=dict(v9plain=risk(old),v9event=risk(old_event))
        for f,folder in enumerate(folders):
            all_rows={}
            variant_tags=[("original","analysis"),("average","repair_average"),("zero","repair_zero")]
            cols={k:json.loads((folder/(file+".json")).read_text())[group] for k,file in variant_tags}
            for mode in MODES:
                for eta in COEFF:
                    arms={k:[] for k in cols}
                    for seed in SEEDS:
                        key=tag(mode,seed,eta)
                        p,prep,name,fix=read_checkpoint(folder/("model-"+key+".npz"))
                        features=inputs(prep,x)
                        for rule,entries in arms.items():
                            adjusted=p if rule=="original" else edit(p,prep,rule)
                            pi,loss,_,_=evaluate(adjusted,prep,mode,features,y)
                            outcome=np.exp(ETA*loss[np.arange(len(actors)),pi.argmax(1)])
                            entries.append(actor_means(actors,outcome))
                    avgs={k:np.mean(vals,axis=0) for k,vals in arms.items()}
                    short=mode+"-"+str(eta)
                    for k,v in avgs.items():
                        assert abs(risk(v)-cols[k]["summary"][short]["ce"][0])<1.e-12
                    z=avgs["average"]
                    all_rows[short]=dict(average=risk(z),zero=risk(avgs["zero"]),
                        v9plain=paired(z,old,draw),v9event=paired(z,old_event,draw),
                        original=paired(z,avgs["original"],draw),vs_zero=paired(z,avgs["zero"],draw))
            source[str(f)]=all_rows
        report[group]=source
    return report


if __name__=="__main__":
    data=load(*map(Path,sys.argv[1:3]))
    print(json.dumps(aggregate(data,list(map(Path,sys.argv[3:]))),allow_nan=False,indent=2))
