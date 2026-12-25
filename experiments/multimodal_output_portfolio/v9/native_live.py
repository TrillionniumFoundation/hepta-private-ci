"""Train, save only numeric tensors, restart, infer without targets, compare after exit."""
from media import np, json, sys, Path, load_cache, sha, banks, costs, PLANS
from sparse import fit, infer
from crema_stem import Stem
from check_hia_choice import build
from timing import policies
from tempfile import TemporaryDirectory
import subprocess


def arrays(model):
    j,critic,heads = model
    result = {"first":np.array(j)}
    for k, row in [("critic",critic)]+[(f"head{t}{h}",v) for (t,h),v in heads.items()]:
        result.update({k+"_"+str(n):x for n,x in enumerate(row)})
    return result


def restore(path):
    with np.load(path,allow_pickle=False) as z:
        def row(k):
            return tuple(z[k+"_"+str(n)] for n in range(4))
        j = int(z["first"])
        return j,row("critic"),{(t,h):row(f"head{t}{h}") for t in range(3)
                               for h in range(4) if t!=1 or h==j-1}


def child(root, backend, native, stem):
    report = {}
    with TemporaryDirectory() as work:
        engine = build(backend,Path(work),report)
        for mode in ("event","plain"):
            model = restore(root/(mode+".npz"))
            for batch in ("reference","two_phrases"):
                name = batch+"_"+mode
                with np.load(root/(batch+"_public.npz"),allow_pickle=False) as public:
                    with Stem(stem) as reader:
                        paths,score,held,rec = infer(model,mode=="event",public["words"].tolist(),
                                public["audio"],public["video"],native,reader.visible,engine)
                        rec.update(projections=reader.calls,manifest=reader.manifest,
                                   stem_hash=reader.stream.hexdigest())
                report[name] = rec
                np.savez(root/(name+".npz"),paths=paths,scores=score,
                         **{f"head{j}":np.vstack([r[j] for r in held]) for j in range(4)})
    print(json.dumps(report,allow_nan=False))


def driver(base,extra,backend,native,stem,root):
    root.mkdir(mode=0o700,exist_ok=False)
    splits = {"reference":load_cache(base)[0],"two_phrases":load_cache(base,extra)[0]}
    checkpoints = {}
    for mode in ("event","plain"):
        trained = arrays(fit(*splits["reference"][:2],mode=="event"))
        path = root/(mode+".npz")
        np.savez(path,**trained)
        restored = arrays(restore(path))
        assert trained.keys() == restored.keys()
        assert all(np.array_equal(v,restored[k]) and np.isfinite(v).all() for k,v in trained.items())
        checkpoints[mode] = dict(sha256=sha(path.read_bytes()),scalars=sum(v.size for v in trained.values()))
    for batch,ds in splits.items():
        _,words,_,a,v = ds[-1]
        np.savez(root/(batch+"_public.npz"),words=np.asarray(words),audio=a[:,:20],video=v[:,:5])
    run = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"--child",root,
                          backend,native,stem],check=True,stdout=subprocess.PIPE,timeout=240)
    report = json.loads(run.stdout)
    report.update(weights=checkpoints,stem_binary=sha(stem.read_bytes()),mp1=sha(native.read_bytes()))
    for batch,ds in splits.items():
        for mode in ("event","plain"):
            name = batch+"_"+mode
            a,x,p,y,w = banks(ds,mode=="event")
            values,ages,_ = costs(p,y,w)
            c,table,test,_,_ = policies(a,x,p,values)
            plans = c["late"][test]
            with np.load(root/(name+".npz"),allow_pickle=False) as z:
                assert np.array_equal(z["paths"],np.array(PLANS)[plans])
                gap = np.max(np.abs(z["scores"]-table["late"][test]))
                assert gap<1e-10
                errors=[]
                for j in range(4):
                    target = np.stack([r[j] for r in p],axis=1)[test,ages[plans,j]]
                    errors.append(float(np.abs(z[f"head{j}"]-target).max()))
                assert max(errors)<1e-10
                report[name].update(rows=len(test),policy_mismatches=0,output_error=errors,
                                    max_critic_error=float(gap))
    print(json.dumps(report,allow_nan=False))


if __name__=="__main__":
    if sys.argv[1]=="--child":
        child(*map(Path,sys.argv[2:]))
    else:
        driver(*map(Path,sys.argv[1:]))
