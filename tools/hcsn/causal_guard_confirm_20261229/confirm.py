"""Independent predeclared replay on a protected repository, then a sealed transfer repository."""
import argparse
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from source import HERE,REPOS,require,history,novel,verify,sha
from upstream import f,a,TAGS,STEM,VERIFY,upstream,Native,EDIT
from evaluate import count,verify_scores
from margins import certificate
from posthoc import solve


def pack(x):
    return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def load_source(stage):
    contents = (HERE/(stage+".json")).read_bytes()
    obj = json.loads(contents)
    used,prior = history(stage)
    rows = obj["rows"]
    require(obj["stage"]==stage and obj["repo"]==REPOS[stage],"phase")
    ids = {r["sha"] for r in rows}
    require(len(ids)==len(rows)==obj["stats"]["kept"] and not used.intersection(ids),"support identities")
    unseen = np.array([novel(r,prior) for r in rows],bool)
    require(int(unseen.sum())==obj["stats"]["novel"],"overlap")
    x = np.zeros((len(rows),32,32),"f")
    t = np.arange(32)[None]
    lengths = np.array([len(r["events"]) for r in rows],int)
    require(np.all((lengths>=1)&(lengths<=32)),"length")
    for i,r in enumerate(rows):
        x[i,:lengths[i],:4] = r["events"]
    x[:,:,4:8] = x[:,:,:4]>0
    goals = np.zeros(x.shape[:2]+(4,))
    memory = np.zeros((len(x),4))
    for tick in range(32):
        goals[:,tick] = .375*memory
        memory = .75*memory+.25*x[:,tick,:4]
    info = dict(source=sha(contents),stats=obj["stats"],distinct=len({str(r["events"]) for r in rows}),
                inputs=f.digest(x),valid=int(lengths.sum()))
    return x,t<lengths[:,None],t==lengths[:,None]-1,goals,unseen,info


def choose(m,base,keys,end,k,direction):
    m.head = base.copy()
    old = m.predict(keys)
    current = old[:,:,4][end]
    anchors = verify_scores(m,k.astype("f"))
    w0 = base[VERIFY]
    log = []
    ids = np.arange(7)!=4
    for j in range(17):
        w = (w0.astype("d")+2.**-j*direction).astype("f")
        m.head[VERIFY] = w
        new = m.predict(keys)
        changed = int(np.sum(new[:,:,4][end].argmax(1)!=current.argmax(1)))
        d = a.norm(w.astype("d")-w0)
        drift = a.peak(verify_scores(m,k.astype("f"))-anchors)
        other = int(np.count_nonzero(new[:,:,ids]!=old[:,:,ids]))
        bias = int((w[:,-1]!=w0[:,-1]).sum())
        accept = bool(changed==other==bias==0 and d<=2 and drift<=1e-5)
        log.append(dict(j=j,changes=changed,other=other,bias=bias,drift=drift,norm=d,accepted=accept))
        if accept:
            return w,log
    return w0.copy(),log


def support(tag,folder,api,op,data):
    x,valid,end,goals,unseen,_ = data
    m,base,k,p,hidden,train,target,bounded,_ = upstream(tag,folder,api)
    keys,state = m.run(x,native=op)
    old_end = verify_scores(m,keys)[end]
    old_task = verify_scores(m,hidden)[train]
    direction = bounded-base[VERIFY].astype("d")
    change,math = solve(hidden[train],target[train],p,keys[end],old_end,direction)
    chosen,steps = choose(m,base,keys,end,k,change)
    scaled,naive = choose(m,base,keys,end,k,direction)
    fields = dict(parent=base[VERIFY],bounded=bounded.astype("f"),scaled=scaled,guard=chosen)
    losses = {}
    for key,w in fields.items():
        m.head[VERIFY] = w
        losses[key] = a.energy(a.center(verify_scores(m,hidden)[train]-old_task-target[train]))
    initial = losses["parent"]
    before = initial-losses["bounded"]
    gain = initial-losses["guard"]
    passed = bool(len(x)>=10 and steps[-1]["accepted"] and steps[-1]["norm"]>1e-5
                  and gain>=.5*before>0)
    out = score(m,base,keys,data,fields)
    require(out["all"]["guard"]["end"]["flips"]==0,"physical replay")
    info = dict(size=tag,release=f.digest(base),keys=f.digest(keys),state=f.digest(state),
                math=math,selection=steps,scale_only=naive,old_loss=losses,
                old_gain_retained=gain/before if before>0 else None,pass_support=passed,
                certificate=certificate(keys[end],old_end,base[VERIFY],chosen),report=out)
    stream = io.BytesIO()
    np.savez(stream,**fields)
    payload = stream.getvalue()
    info["fields"] = sha(payload)
    print("A",tag,passed,info["old_gain_retained"],flush=True)
    return info,payload


def score(model,base,keys,data,fields):
    x,valid,end,goals,unseen,_ = data
    model.head = base.copy()
    reference = model.predict(keys)
    parent = reference[:,:,4].astype("d")
    cases = {}
    for key,w in fields.items():
        require(w.shape==base[VERIFY].shape and np.isfinite(w).all() and w.dtype==np.float32,"field")
        model.head[VERIFY] = w
        actual = model.predict(keys)
        other = np.arange(7)!=4
        require(np.array_equal(reference[:,:,other],actual[:,:,other]) and
                np.array_equal(model.head[:,-1],base[:,-1]),"side effect")
        cases[key] = actual[:,:,4].astype("d")
    metrics = {}
    for name,subset in (("all",np.ones(len(x),bool)),("novel",unseen),("repeat",~unseen)):
        take = subset[:,None]
        last = end&take
        prior = valid&~end&take
        now = valid&take
        trials = {}
        for field,candidate in cases.items():
            gap = a.center(candidate[now]-parent[now]-goals[now])
            trials[field] = dict(end=count(parent[last],candidate[last]),
                earlier=count(parent[prior],candidate[prior]),loss=a.energy(gap),steps=int(now.sum()))
        initial = trials["parent"]["loss"]
        improvement = initial-trials["bounded"]["loss"]
        gain = initial-trials["guard"]["loss"]
        end_guard = trials["guard"]["end"]
        trials["retained_gain"] = gain/improvement if improvement>0 else None
        trials["criteria"] = dict(coverage=end_guard["n"]>=10,top_90=10*end_guard["flips"]<=end_guard["n"],
                                  no_strong_change=end_guard["strong_flips"]==0,
                                  half_gain=gain>=.5*improvement>0)
        trials["pass"] = bool(all(trials["criteria"].values()))
        metrics[name] = trials
    model.head = base.copy()
    return metrics


def transfer(tag,prior,op,data):
    # Phase B never invokes the solver, reads no old target cache, and never rewrites a field.
    raw = (HERE/(tag+"_FIXED.npz")).read_bytes()
    require(sha(raw)==prior["fields"] and prior["size"]==tag,"fixed weights")
    with np.load(io.BytesIO(raw),allow_pickle=False) as values:
        fields = {k:values[k] for k in ("parent","bounded","scaled","guard")}
    m = f.Stem.load(STEM/"results"/tag/"weights.npz")
    base = m.head.copy()
    require(f.digest(base)==prior["release"] and np.array_equal(fields["parent"],base[VERIFY]),"parent")
    keys,state = m.run(data[0],native=op)
    out = score(m,base,keys,data,fields)
    passed = bool(prior["pass_support"] and out["all"]["pass"] and out["novel"]["pass"])
    result = dict(size=tag,fields=sha(raw),keys=f.digest(keys),state=f.digest(state),
                  pass_support=prior["pass_support"],pass_joint=passed,report=out)
    print("B",tag,passed,[(k,out[k]["guard"]["end"]["flips"],out[k]["retained_gain"])
                            for k in ("all","novel")],flush=True)
    return result


def process(stage,api_dir,save):
    verify("PRE.sha256")
    data = load_source(stage)
    info = dict(phase=stage,source=data[-1],sizes=[],passed=False)
    files = {}
    if len(data[0]):
        with TemporaryDirectory(dir=HERE) as tmp:
            op = Native(tmp)
            if stage=="A":
                api = a.api(api_dir)
                folder = Path(tmp)/"keys"
                f.extract(folder)
                for tag in TAGS:
                    row,fields = support(tag,folder,api,op,data)
                    files[tag+"_FIXED.npz"] = fields
                    info["sizes"].append(row)
                info["passed"] = all(r["pass_support"] for r in info["sizes"])
            else:
                old = json.loads((HERE/"SUPPORT.json").read_bytes())
                for tag,r in zip(TAGS,old["sizes"],strict=True):
                    info["sizes"].append(transfer(tag,r,op,data))
                info["passed"] = all(r["pass_joint"] for r in info["sizes"])
    key = "SUPPORT" if stage=="A" else "TRANSFER"
    files[key+".json"] = pack(info)
    if stage=="A":
        parts = dict(files)
        for path in ("PRE.sha256","A.json"):
            parts[path] = (HERE/path).read_bytes()
        files["SUPPORT.sha256"] = "".join(sha(parts[n])+"  "+n+"\n" for n in sorted(parts)).encode()
    for path,buf in files.items():
        if save:
            with (HERE/path).open("xb") as fp:
                fp.write(buf)
        else:
            require((HERE/path).read_bytes()==buf,"changed "+path)
    print("recorded" if save else "identical",list(files),flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("stage",choices=("A","B"))
    cli.add_argument("mode",choices=("record","verify"))
    cli.add_argument("--api-dir",type=Path,default=HERE.parents[1]/"parameter_field")
    args = cli.parse_args()
    process(args.stage,args.api_dir,args.mode=="record")
