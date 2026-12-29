"""Follow-up measurement against the original stream. No reused predictions."""
import json
import sys
import tempfile
import numpy as np
from audit import data,HERE
from benchmark import SIZES, timed, STEM, Native, Stem, cases, check, run, ident, Trace, compare, digest, F
from structured import basis
from folded import Folded, FastFolded
from operator_check import cost, matrix_error
from edge import find


def eval_edge(src,ref,model,op,pin):
    from structured import Structured
    x,active,theta = find(Structured(src,"cos"),op)
    check(digest(x)==pin["inputs"] and active.all(),"same bracketed cases")
    dense = run(ref,x,op)
    alt = run(model,x,op)
    p = dense[2][:,-1,2,0].astype("d")
    q = alt[2][:,-1,2,0].astype("d")
    details = []
    for cut in np.unique(theta):
        hit = np.flatnonzero((theta==cut)&((p<cut)!=(q<cut)))
        item = dict(cut=float(cut),trials=int((theta==cut).sum()),flips=len(hit))
        if len(hit):
            j = int(hit[0])
            item.update(example=dict(index=j,dense=float(p[j]),candidate=float(q[j]),value=float(x[j,0,0])))
        details.append(item)
    return dict(inputs=digest(x),last=details,all_positions=compare(x,dense,alt))


def eval_model(tag,op,repetitions,base,edge,method):
    from blocks import Tiles,TiledStem
    raw,factory = (Folded,FastFolded) if method=="folded" else (Tiles,TiledStem)
    src = STEM/"results"/tag/"weights.npz"
    dense,c0 = timed(lambda:Stem.load(src))
    model,c1 = timed(lambda:factory(src))
    receipt,c2 = timed(lambda:dense.materialize())
    check(receipt==json.loads((src.parent/"manifest.json").read_bytes()),"expanded weights")
    check(receipt["sha256"]==base["expanded_sha256"] and tag==base["size"]==edge["size"],"same size")
    check(np.array_equal(model.book,dense.book) and np.array_equal(model.head,dense.head)
          and np.array_equal(model.input,dense.input),"weights")
    core = model.op
    out = dict(size=tag,expanded_sha256=receipt["sha256"],stored_bytes=model.array_bytes)
    if method=="folded":
        out.update(chains=len(core.chains),folds=core.folds,positions=core.positions,
                   small_entries=core.entries)
    else:
        out.update(entries=core.entries,depth=len(core.tiles),base_width=len(core.base))
    times = dict(init={"dense":c0,method:c1},materialize=c2)
    for key,x in cases().items():
        runs = {"dense":[],method:[]}
        programs = {"dense":dense,method:model}
        fingerprints = {}
        for turn in range(repetitions):
            order = ("dense",method) if turn%2==0 else (method,"dense")
            for k in order:
                result,measure = timed(lambda:run(programs[k],x,op))
                runs[k].append(measure)
                check(ident(result)==fingerprints.setdefault(k,ident(result)),"repeat")
                del result
        check(base[key]["inputs"]==digest(x) and base[key]["outputs"]["dense"]==fingerprints["dense"],
              "same input, dense output and state")
        tracker = Trace(op,x,dense)
        old = run(dense,x,tracker)
        tracker.compare = True
        tracker.reset()
        new = run(model,x,tracker)
        check(ident(old)==fingerprints["dense"] and ident(new)==fingerprints[method],"trace consistency")
        check(tracker.pairs==dense.layers*dense.d*x.shape[0]*x.shape[1],"pairs")
        out[key] = dict(inputs=digest(x),outputs=fingerprints,trace=tracker.report(),**compare(x,old,new))
        times[key] = runs
        print(tag,key,[np.median([v["cpu"] for v in vs]).item() for vs in runs.values()],file=sys.stderr,flush=True)
        del old,new,tracker
    out["edge"] = eval_edge(src,dense,model,op,edge)
    times["cached"] = cost(dense,{method:model})
    out["table"] = matrix_error(dense.C,core)
    d = dense.d
    edited = dense.book.copy()
    edited[1] += F(1/256)
    try:
        raw(edited,d)
    except ValueError:
        pass
    else:
        raise AssertionError("asymmetric edit accepted")
    edited[-2] = edited[1]
    edited[2*d+1] = edited[2*d-1] = -edited[1]
    edited[-1] += F(1/1024)
    mat = basis(edited,d)
    out["edited"] = dict(changed=int((mat!=dense.C).sum()),rejected_asymmetric=True,
                         table=matrix_error(mat,raw(edited,d)))
    for t in (out["table"],out["edited"]["table"]):
        check(max(rec["peak"] for rec in t.values())<1e-12,"basis")
        check(not any(rec["round_differences"] for rec in t.values()),"round")
    return out,times


def compute(repetitions,method):
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op,build = timed(lambda:Native(tmp))
        base = data("BENCHMARK")
        check(op.report["artifact_sha256"]==base["artifact"],"HIA artifact")
        records = []
        times = dict(build=build)
        for tag,ref,g in zip(SIZES,base["records"],data("EDGE"),strict=True):
            result,times[tag] = eval_model(tag,op,repetitions,ref,g,method)
            records.append(result)
    return records,times


if __name__=="__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("action",choices=("record","verify"))
    cli.add_argument("--method",choices=("folded","tiles"),default="folded")
    args = cli.parse_args()
    save = args.action=="record"
    pin,clock = ("FOLDED.json","FOLD_TIMING.json") if args.method=="folded" else ("TILES.json","TILE_TIMING.json")
    records,times = compute(3 if save else 1,args.method)
    def serialize(x):
        return json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n"
    if save:
        for name,body in ((pin,records),(clock,times)):
            with (HERE/name).open("x") as f:
                f.write(serialize(body))
    else:
        check(serialize(records).encode()==(HERE/pin).read_bytes(),"changed "+pin)
        print("identical",pin)
