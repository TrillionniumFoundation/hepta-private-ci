"""Predeclared candidate construction, margin and finite-replay audit."""
import argparse
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from collect import HERE,REPOS,require
from upstream import TAGS,STEM,VERIFY,f,a,upstream,materialize,Native,EDIT
from margins import restrict,certificate,external_witness


def count(old,new):
    before,after = old.argmax(1),new.argmax(1)
    margin = np.sort(old,axis=1)
    gap = margin[:,-1]-margin[:,-2]
    changed = before!=after
    i = np.flatnonzero(changed)
    result = dict(n=len(old),flips=len(i),ties=int((gap==0).sum()),
                  strong=int((gap>=.04).sum()),strong_flips=int(((gap>=.04)&changed).sum()),
                  minimum_gap=float(gap.min()) if len(gap) else None,
                  max_drift=a.peak(new-old) if len(old) else None)
    if len(i):
        j = int(i[0])
        result.update(example=dict(index=j,old=old[j].tolist(),new=new[j].tolist()))
    return result


def verify_scores(m,h):
    return m.predict(h)[...,4,:].astype("d")


def serialize(w):
    stream = io.BytesIO()
    np.save(stream,w,allow_pickle=False)
    return stream.getvalue()


def evaluate(tag,folder,api,data):
    model,base,k,p,h,train,target,bounded,relaxed = upstream(tag,folder,api)
    w0 = base[VERIFY]
    wh = w0.astype("d")
    require(np.array_equal(w0,model.head[VERIFY]),"parent rows")
    full,synthetic,meta = data
    rows = json.loads((HERE/"EVENTS.json").read_bytes())["rows"]
    r = np.array([row["repo"]==REPOS[0] for row in rows])
    last = np.array([len(row["events"])-1 for row in rows])
    time = np.arange(full.shape[1])[None]
    scope = r[:,None]&(time==last[:,None])
    early = r[:,None]&(time<last[:,None])
    cross = (~r)[:,None]&(time==last[:,None])
    require(scope.any() and cross.any(),"missing source")
    retained = np.ascontiguousarray(full[scope])
    foreign = np.ascontiguousarray(full[cross])
    old = model.predict(full)
    old_v = old[:,:,4].astype("d")
    old_s = verify_scores(model,synthetic).reshape(-1,4)
    anchors = k.astype("f")
    old_k = verify_scores(model,anchors)
    old_task = verify_scores(model,h)[train]
    original = old_v[scope]
    other = np.arange(7)!=4
    change = bounded-wh
    projected,active = restrict(retained,original,change,p)
    def physical(w):
        w = w.astype("f")
        model.head[VERIFY] = w
        after = model.predict(full)
        candidate = after[:,:,4].astype("d")
        delta = w.astype("d")-wh
        different = int(np.count_nonzero(old[:,:,other]!=after[:,:,other]))
        max_anchor = a.peak(verify_scores(model,anchors)-old_k)
        shifts = int((candidate[scope].argmax(1)!=original.argmax(1)).sum())
        bias = int((w[:,-1]!=w0[:,-1]).sum())
        movement = a.norm(delta)
        return w,candidate,dict(bias=bias,norm=movement,original_k=max_anchor,changes=shifts,
            other=different,accepted=(different==bias==shifts==0 and max_anchor<=1e-5 and movement<=2))
    def choose(direction):
        trials = []
        for exponent in range(17):
            w,_,log = physical(wh+(2.**-exponent)*direction)
            trials.append(log)
            if log["accepted"]:
                return w,dict(exponent=exponent,trials=trials)
        return w0.copy(),dict(exponent=None,trials=trials)
    # No out-of-scope labels, measured drift or historical losses enter the choice.
    guard,log = choose(projected)
    scale,naive = choose(change)
    result = dict(tag=tag,source=meta,active=active,selection=log,scale_only=naive,cases={})
    patch = None
    for name,w in (("parent",w0),("relaxed",relaxed),("bounded",bounded),("scaled",scale),("guard",guard)):
        field,candidate,obs = physical(w)
        trial = verify_scores(model,h)[train]
        outside = verify_scores(model,synthetic).reshape(-1,4)
        score = a.center(trial-old_task-target[train])
        result["cases"][name] = dict(check=obs,retained=count(original,candidate[scope]),
            earlier=count(old_v[early],candidate[early]),cross=count(old_v[cross],candidate[cross]),
            synthetic=count(old_s,outside),loss=a.energy(score),weight=f.digest(field))
        require(obs["other"]==obs["bias"]==0,"non-VERIFY side effect")
    cases = result["cases"]
    improvement = cases["parent"]["loss"]-cases["bounded"]["loss"]
    guarded = cases["parent"]["loss"]-cases["guard"]["loss"]
    result["preserved"] = guarded/improvement if improvement>0 else None
    result["certificate"] = certificate(retained,original,w0,guard)
    ok = cases["guard"]["check"]
    result["pass_primary"] = bool(log["exponent"] is not None and ok["accepted"] and
        len(retained)>=10 and ok["norm"]>1e-5 and guarded>=.5*improvement>0)
    result["cross_coverage"] = bool(len(foreign)>=10)
    # Keep failed candidates only as numerical evidence, never advertise a fallback as an edit.
    if result["pass_primary"]:
        patch = serialize(guard)
        result["patch"] = dict(bytes=len(patch),sha256=f.sha(patch),parent=f.digest(base))
    variant,extra = external_witness(retained,k,foreign,old_v[cross],w0)
    if variant is not None:
        _,changed,off = physical(variant)
        j = extra["index"]
        extra.update(physical=off,old=old_v[cross][j].tolist(),new=changed[cross][j].tolist(),
                     cross=count(old_v[cross],changed[cross]))
    result["witness"] = extra
    model.head = base
    return result,patch

def execute(cache,api_dir,save):
    api = a.api(api_dir)
    with TemporaryDirectory(dir=cache) as tmp:
        op = Native(tmp)
        assets = {}
        report = dict(plan=f.sha((HERE/"PRE.sha256").read_bytes()),
                      events=f.sha((HERE/"EVENTS.json").read_bytes()),sizes=[])
        for tag in TAGS:
            data = materialize(tag,op)
            result,patch = evaluate(tag,cache,api,data)
            report["sizes"].append(result)
            print(tag,result["pass_primary"],result["selection"]["exponent"],
                  result["preserved"],result["certificate"]["positive"],flush=True)
            if patch is not None:
                assets[tag+"_GUARD.npy"] = patch
            del data
    report["all_pass"] = all(r["pass_primary"] for r in report["sizes"])
    assets["EVIDENCE.json"] = (json.dumps(report,sort_keys=True,allow_nan=False,indent=2)+"\n").encode()
    for path,body in assets.items():
        if save:
            with (HERE/path).open("xb") as fp:
                fp.write(body)
        else:
            require((HERE/path).read_bytes()==body,"changed "+path)
    print("recorded" if save else "identical",list(assets))


def load(tag):
    require(tag in TAGS,"size")
    report = json.loads((HERE/"EVIDENCE.json").read_bytes())
    result = next(r for r in report["sizes"] if r["tag"]==tag)
    require(result["pass_primary"],"no accepted field")
    buf = (HERE/(tag+"_GUARD.npy")).read_bytes()
    model = f.Stem.load(STEM/"results"/tag/"weights.npz")
    require(f.sha(buf)==result["patch"]["sha256"] and
            f.digest(model.head)==result["patch"]["parent"],"patch mismatch")
    patch = np.load(io.BytesIO(buf),allow_pickle=False)
    require(patch.dtype==np.float32 and patch.shape==(4,model.d+1) and
            f.digest(patch)==result["cases"]["guard"]["weight"],"wrong field")
    model.head[VERIFY] = patch
    return model


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=("record","verify"))
    parser.add_argument("--api-dir",type=Path,default=HERE.parents[1]/"parameter_field")
    args = parser.parse_args()
    with TemporaryDirectory(dir=HERE) as tmp:
        cache = Path(tmp)/"keys"
        f.extract(cache)
        execute(cache,args.api_dir,args.action=="record")
