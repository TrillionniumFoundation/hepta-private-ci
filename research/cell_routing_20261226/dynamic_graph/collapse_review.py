"""Independent sparse comparisons and exact fixed-point audit, with no Torch import."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from collapse import demand, reverse, steady, summarize
from split_review import origin, pair

SEEDS=(2963,2965,2967)
HERE=Path(__file__).resolve().parent
HISTORY="ec86b26c541377ce92614c2fc77694ac34ef06def9c1b47e8bd6b05c47424631"
NAMES=("fixed","learned")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def load_json(p):
    return json.loads(p.read_bytes())


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False)


def pack(original,job):
    for seed in SEEDS:
        base=load_json(job/"out"/f"linear_{seed}.json")
        rows=[]
        for i in range(4):
            new=job/f"fresh_{i}"/f"run_{seed}.json"
            reuse=job/"out"/f"reuse_{i}_{seed}.json"
            demand(new.read_bytes()==reuse.read_bytes(),"independent recompute differs")
            rows.append(dict(digest=digest(new),body=load_json(reuse)))
        with (original/f"omit_{seed}.json").open("x") as f:
            print(canonical(dict(collapse=base,omitted=rows)),file=f)


def check_reroute(stage,previous,n,omit):
    demand(stage["width"]==3*n and len(stage["ranks"])==3,"input")
    demand(len(stage["fit"])==64,"anchor")
    keep=[i for i in range(4*n) if i//n!=omit]
    result={}
    for key in NAMES:
        u=stage["graphs"][key]
        pair(u["score"])
        demand(len(u["output"])==len(u["states"])==64 and len(u["adj"])==3*n,"rebuild")
        displaced=lost=0
        for i,p in enumerate(u["adj"]):
            row=stage["ranks"][i//n]
            demand(len(row)==3*n and all(v>=0 for v in row),"ranks")
            if key=="fixed":
                wanted=[(i+n)%(3*n),(i+2*n)%(3*n)]
            else:
                per=[min(range(j*n,j*n+n),key=row.__getitem__) for j in range(3) if j!=i//n]
                wanted=sorted(per,key=row.__getitem__)
            demand(p==wanted,"best")
            old=set(previous["graph"][key]["adj"][keep[i]])
            displaced+=len(old-{keep[a] for a in p})
            lost+=sum(a//n==omit for a in old)
        demand(lost<=displaced<=6*n,"edge loss")
        result[key]=[displaced,lost]
    return result


def review(path,history):
    demand(digest(history/"circuit_meta.json")==HISTORY,"prior")
    manifest=load_json(history/"circuit_meta.json")
    summary=[]
    results={key:[] for key in NAMES}
    for seed in SEEDS:
        previous=history/f"circuit_{seed}.json"
        demand(digest(previous)==manifest["files"][previous.name],"seed record")
        old=load_json(previous)["stages"]
        p=load_json(path/f"omit_{seed}.json")
        v=p["collapse"]
        demand(v["seed"]==seed and len(v["levels"])==len(p["omitted"])==4,"coverage")
        for idx,level in enumerate(v["levels"]):
            for key in NAMES:
                row=level[key]
                path_list=[x["graph"][key]["adj"] for x in old[:idx+1]]
                weights=steady(path_list[-1])
                stats=summarize(weights)
                demand(all(row[k]==x for k,x in stats.items()),"summary")
                demand(0<=row["diff"]<=1.e-12 and 0<=row["stationary_error"]<=1.e-12,"numeric")
                demand(row["score_equal"]==(row["score"]==old[idx]["scores"][key]),"score")
                demand(not row["weight_equal"] or row["score_equal"],"write")
                coefficient=reverse(path_list)
                encoded=canonical([(a,b,str(c)) for (a,b),c in sorted(coefficient.items())])
                demand(sha256(encoded.encode()).hexdigest()==row["coefficients"],"paths")
                demand(sum(v for (k,i),v in coefficient.items() if k<idx)==Q(row["earlier"]),"layers")
                results[key].append(row)
        for i,x in enumerate(p["omitted"]):
            rebuilt=x["body"]
            demand(sha256((canonical(rebuilt)+"\n").encode()).hexdigest()==x["digest"],"repeat")
            demand(len(rebuilt["levels"])==4 and len(rebuilt["usable"])==3 and
                   all(0<r<=16 for r in rebuilt["usable"]),"validation")
            changes=[]
            for n,base,stage in zip((1,2,4,8),old,rebuilt["levels"],strict=True):
                changes.append(check_reroute(stage,base,n,i))
            final={}
            for key in NAMES:
                final[key]=[[old_loss-new_loss,new_hit-old_hit]
                            for (old_loss,old_hit),(new_loss,new_hit) in zip(
                                old[-1]["scores"][key],rebuilt["levels"][-1]["graphs"][key]["score"],
                                strict=True)]
            summary.append(dict(seed=seed,excluded=i,changed_edges=changes,
                                usable=rebuilt["usable"],quality=final))
    stats={}
    for key,rows in results.items():
        pairs=[d for r in summary for d in r["quality"][key]]
        changes=[t[key] for r in summary for t in r["changed_edges"]]
        stats[key]=dict(max_mean_error=max(r["diff"] for r in rows),
            max_stationary_error=max(r["stationary_error"] for r in rows),
            identical_weights=sum(r["weight_equal"] for r in rows),
            identical_scores=sum(r["score_equal"] for r in rows),
            last_effective=[float(Q(r["effective"])) for r in rows[3::4]],
            last_tv=[float(Q(r["tv"])) for r in rows[3::4]],
            changed_edges=sum(r[0] for r in changes),removed_edges=sum(r[1] for r in changes),
            possible=12*6*15,less_loss=sum(d>0 for d,h in pairs),
            less_loss_preserving_hits=sum(d>0 and h>=0 for d,h in pairs),
            min_improvement=min(d for d,h in pairs),max_improvement=max(d for d,h in pairs))
    return dict(stats=stats,receipts=summary,independent_users=0,remote_deletion_verified=False)


if __name__=="__main__":
    path,history=map(Path,sys.argv[1:3])
    if len(sys.argv)>3:
        pack(path,Path(sys.argv[3]))
    print(canonical(review(path,history)))
