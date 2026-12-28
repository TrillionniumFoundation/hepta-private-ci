"""A post-fit weight edit on a provably untrained row, followed by paired inference."""
from matched import *
from tempfile import TemporaryDirectory


def edit(p,prep,rule):
    out={k:v.copy() for k,v in p.items()}
    if rule not in ("zero","average"):
        raise ValueError("unknown repair")
    for k in range(3):
        w=out["w"+str(k)]
        mu=prep["mu"+str(k)][:4]
        sd=prep["sd"+str(k)][:4]
        if not (mu[3]==0 and abs(mu.sum()-1.)<1.e-12 and min(sd)>0):
            raise ValueError("unseen-prompt precondition does not hold")
        w[3]=0 if rule=="zero" else sd[3]*((mu[:3]/sd[:3])@w[:3])
    return out


def audit(p,prep,mode,seed,rule,packets):
    shapes=[len(p["w"+str(j)]) for j in range(3)]
    init=start(seed,len(p["threshold"]),shapes)
    out=edit(p,prep,rule)
    untrained=0.
    numerical=0.
    change=0.
    for k in range(3):
        key="w"+str(k)
        untrained=max(untrained,float(abs(p[key][3]-init[key][3]).max()))
        assert np.array_equal(p[key][3],init[key][3])
        mu=prep["mu"+str(k)][:4]
        std=prep["sd"+str(k)][:4]
        z=(np.eye(4)-mu)/std/np.sqrt(shapes[k])
        a=z@p[key][:4]
        b=z@out[key][:4]
        assert np.array_equal(a[:3],b[:3])
        numerical=max(numerical,float(abs(b[3]-mu[:3]@a[:3]).max()))
        change+=float(np.sum((p[key][3]-out[key][3])**2))
    for x in packets:
        assert all(np.all(t[:,3]==0.) for t in x[:3])
        z=inputs(prep,x)
        before=roll(p,mode,z)
        after=roll(out,mode,z)
        for a,b in zip(before,after,strict=True):
            assert np.array_equal(a[0],b[0])
        d1,a1,_=deploy(p,prep,mode,z)
        d2,a2,_=deploy(out,prep,mode,z)
        assert np.array_equal(a1,a2)
        for y1,y2 in zip(d1,d2,strict=True):
            assert np.array_equal(y1,y2)
    if rule=="average":
        assert numerical<1.e-12
    return out,dict(norm=float(np.sqrt(change)),init_drift=untrained,unknown_mean_gap=numerical,
                    digest=hash_model(out))


def compute(cache,extra,folder,rule):
    packets=load(cache,extra)
    known=[packet(row)[1] for row in packets[:2]]
    reports={"counts":[packet(q)[1][0][:,:4].sum(0).astype(int).tolist() for q in packets],
             "known_per_model":sum(len(x[0]) for x in known),"models":{}}
    with TemporaryDirectory(dir=folder) as temp:
        path=Path(temp)
        info=json.loads((folder/"training.json").read_text())
        for key,row in info.items():
            filename="model-"+key+".npz"
            p,prep,mode,fix=read_checkpoint(folder/filename)
            assert hash_model(p)==row["digest"]
            new,report=audit(p,prep,mode,int(key.split("-")[1]),rule,known)
            reports["models"][key]=report
            row["digest"]=report["digest"]
            write_checkpoint(path/filename,new,prep,mode,fix)
        (path/"training.json").write_text(json.dumps(info,allow_nan=False))
        run(cache,extra,path)
        summarize(cache,extra,path)
        table=json.loads((path/"analysis.json").read_text())
        table["audit"]=reports
    (folder/("repair_"+rule+".json")).write_text(json.dumps(table,allow_nan=False,separators=(",",":")))


if __name__=="__main__":
    compute(*[Path(p).resolve() for p in sys.argv[1:4]],sys.argv[4])
