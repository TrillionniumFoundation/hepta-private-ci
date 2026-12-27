"""Separate fit, prefix-only decision process, and assessment stages for the dynamic model."""
from control import (np,g,sys,Path,MODES,SEEDS,CLOCKS,COEFF,fit,evaluate,inputs,ETA,
                     MAC,PRICE,BASE,AGE,A,B,BRANCHES,balanced)
from deployment import execute
from train import load,read_checkpoint,write_checkpoint
import json,subprocess,os


def name(clock,mode,seed,eta):
    return f"{clock}-{mode}-{seed}-{eta}"


def save(path,doc):
    path.write_text(json.dumps(doc,allow_nan=False,separators=(",",":")))


def train(cache,extra,folder,clock):
    assert clock in CLOCKS
    dst=folder/clock
    dst.mkdir(parents=True,exist_ok=False)
    samples=load(cache,extra)
    a,b=map(g.packet,samples[:2])
    rows={}
    for mode in MODES:
        for seed in SEEDS:
            for eta in COEFF:
                key=name(clock,mode,seed,eta)
                p,prep,row=fit(a,b,mode,clock,seed,eta)
                fixed=row["dev"][row["pick"]][4]
                path=dst/("model-"+key+".npz")
                write_checkpoint(path,p,prep,mode,fixed)
                pp,pr,m,ix=read_checkpoint(path)
                assert g.hash_model(pr)==g.hash_model(prep) and g.hash_model(pp)==row["digest"]
                assert fixed==ix and mode==m
                rows[key]=row
                save(dst/"training.json",rows)
                print(key,row["dev"][row["pick"]],flush=True)


def validate(folder):
    reports={}
    for clock in CLOCKS:
        dst=folder/clock
        rows=json.loads((dst/"training.json").read_text())
        expected={name(clock,mode,seed,eta) for mode in MODES for seed in SEEDS for eta in COEFF}
        assert set(rows)==expected
        for key,row in rows.items():
            p,prep,mode,fixed=read_checkpoint(dst/("model-"+key+".npz"))
            assert key.split("-")[1]==mode and g.hash_model(p)==row["digest"]
            chosen=row["dev"][row["pick"]]
            assert chosen[2]==min(q[2] for q in row["dev"]) and chosen[4]==fixed
            reports[key]=dict(digest=row["digest"],initial=row["dev"][0],
                      last=row["dev"][-1],selected=chosen,movement=row["change"])
    return reports


def infer(folder):
    for name in ("reference","additional"):
        with np.load(folder/(name+".npz"),allow_pickle=False) as f:
            arguments=f["words"],f["audio"],f["video"]
        for clock in CLOCKS:
            dst=folder/clock
            for ckpt in sorted(dst.glob("model-*.npz")):
                p,prep,mode,fixed=read_checkpoint(ckpt)
                outputs,paths,mac=execute(p,prep,mode,clock,*arguments)
                np.savez(dst/(name+"-"+ckpt.name),paths=paths,mac=mac,
                         **{"head"+str(j):v for j,v in enumerate(outputs)})


def permuted(moments,paths,first_locked):
    # Every permutation preserves exact total MAC and the number of each ordered pair.
    if first_locked:
        classes=A[paths]
    else:
        classes=np.zeros(len(paths),int)
    total=0.
    for k in np.unique(classes):
        indices=np.flatnonzero(classes==k)
        count=np.bincount(paths[indices],minlength=len(BRANCHES))
        total+=moments[indices].mean(0)@count
    return total/len(paths)


def group_results(row,folder,dataset,clock,mode,eta,seed):
    actors,x,y=g.packet(row)
    key=name(clock,mode,seed,eta)
    dst=folder/clock
    file="model-"+key+".npz"
    p,prep,kind,fixed=read_checkpoint(dst/file)
    u=inputs(prep,x)
    loss,joint,expected,stage=evaluate(p,prep,kind,clock,u,y)
    with np.load(dst/(dataset+"-"+file),allow_pickle=False) as f:
        paths=f["paths"]
        mac=f["mac"]
        out=[f["head"+str(j)] for j in range(4)]
    np.testing.assert_array_equal(paths,expected)
    np.testing.assert_array_equal(mac,MAC[paths])
    e=g.errors(out,y,prep["variance"],True)[0]
    expected_error=stage[np.arange(len(actors))[:,None],AGE[paths],np.arange(4)]
    gap=float(abs(e-expected_error).max())
    assert gap<1.e-10
    quality=np.exp(-e)
    unpaid=1.-.15*quality.sum(1)-.4*quality.prod(1)
    total=unpaid+PRICE*(mac-BASE)
    np.testing.assert_allclose(total,loss[np.arange(len(actors)),paths],rtol=0.,atol=1.e-10)
    moment=np.exp(ETA*loss)
    grouped=[]
    for actor in np.unique(actors):
        block=actors==actor
        costs=moment[block]
        selected=paths[block]
        grouped.append([np.mean(np.exp(ETA*total[block])),
            permuted(costs,selected,True),permuted(costs,selected,False),
            costs[:,fixed].mean(),np.mean(np.exp(ETA*unpaid[block])),
            np.mean((costs*joint[block]).sum(1)),costs[:,0].mean(),mac[block].mean(),
            float(MAC[fixed]),*e[block].mean(0)])
    stats=np.array(grouped)
    report=dict(counts=np.bincount(paths,minlength=len(A)).tolist(),
                paid_mac=int(mac.sum()),fixed=int(fixed),max_error=gap,ce=float(np.log(stats[:,0].mean())/ETA))
    return stats,report


def analysis(row,folder,dataset):
    count=len(np.unique(row[0]))
    draw=np.random.default_rng(412513).integers(count,size=(9999,count))
    summary={}
    aggregate={}
    runs={}
    for clock in CLOCKS:
        for mode in MODES:
            for eta in COEFF:
                label=f"{clock}-{mode}-{eta}"
                across=[]
                counts=np.zeros(len(A),dtype=int)
                for seed in SEEDS:
                    matrix,report=group_results(row,folder,dataset,clock,mode,eta,seed)
                    across.append(matrix)
                    runs[name(clock,mode,seed,eta)]=report
                    counts+=np.array(report["counts"])
                agg=aggregate[label]=np.mean(across,axis=0)
                av=agg.mean(0)
                ce=np.log(av[:7])/ETA
                first=np.bincount(A,weights=counts,minlength=5).astype(int)
                second=np.bincount(B,weights=counts,minlength=5).astype(int)
                summary[label]=dict(ce=ce.tolist(),mac=av[7:9].tolist(),error=av[9:].tolist(),
                       actions=counts.tolist(),first=first.tolist(),second=second.tolist())
    tests={}
    def compare(name,left,right):
        delta=np.log(left[draw].mean(1)/right[draw].mean(1))/ETA
        tests[name]=dict(delta=float(np.log(left.mean()/right.mean())/ETA),
                    ci=np.quantile(delta,[.025,.975]).tolist(),wins=int((left<right).sum()))
    for label,agg in aggregate.items():
        for index,other in ((1,"last_matched"),(2,"all_matched"),(3,"fixed"),(6,"stop")):
            compare(label+"_vs_"+other,agg[:,0],agg[:,index])
        clock,mode,eta=label.split("-")
        if clock=="feedback":
            compare(label+"_vs_committed",agg[:,0],aggregate["committed-"+mode+"-"+eta][:,0])
        if mode=="event":
            for control in ("linear","smooth"):
                compare(label+"_vs_"+control,agg[:,0],aggregate[clock+"-"+control+"-"+eta][:,0])
        if eta=="1.5":
            compare(label+"_vs_neutral",agg[:,0],aggregate[clock+"-"+mode+"-0.0"][:,0])
    return dict(n=len(row[0]),actors=count,runs=runs,summary=summary,tests=tests)


def score(cache,extra,folder):
    records=validate(folder)
    save(folder/"training.json",records)
    data=load(cache,extra)[2:]
    splits=("reference","additional")
    for dataset,row in zip(splits,data,strict=True):
        np.savez(folder/(dataset+".npz"),words=np.array(row[1]),audio=row[3][:,:20],video=row[4][:,:5])
    subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"infer",str(folder)],cwd=folder,check=True)
    for dataset,row in zip(splits,data,strict=True):
        table=analysis(row,folder,dataset)
        save(folder/(dataset+".json"),table)
        print(dataset,table["summary"]["feedback-event-1.5"])
        print({k:v for k,v in table["tests"].items() if k.startswith("feedback-event-1.5")})


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="train":
        train(*map(lambda s:Path(s).resolve(),sys.argv[2:5]),sys.argv[5])
    elif sys.argv[1]=="score":
        score(*map(lambda s:Path(s).resolve(),sys.argv[2:5]))
    elif sys.argv[1]=="infer":
        infer(Path(sys.argv[2]).resolve())
    else:
        raise ValueError("choose train, score or infer")
