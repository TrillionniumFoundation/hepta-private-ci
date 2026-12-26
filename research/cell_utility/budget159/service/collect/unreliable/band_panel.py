"""Consumer on actions fixed before the independent panel is generated."""
from hashlib import sha256
from pathlib import Path
import sys
from .service import check,parse,reports,sensitivity,GROUPS,PILOT,OWNERS,HERE
from .band_live import pins
from ...trial.score import group_score,PANEL,worlds,key
from ...trial.train import frozen,read,dump,seed_at


def run(src,model,dest,mode):
    check(mode in ("band","narrow"))
    h=read(HERE,(mode+"_history.json"))
    check(h["mode"]==mode)
    check(h["pins"]==pins() and h["seed"]==seed_at(HERE/"band_seed.txt"))
    seed=seed_at(HERE/"band_future.txt")
    check(seed!=h["seed"])
    impl,_,assets,_=frozen(src,model,False)
    panel=worlds(impl.w,seed,"band/future",PANEL)
    hashes=[key(x) for x in panel]
    check(len(set(hashes))==PANEL)
    r=dict(seed=seed,history=sha256((HERE/(mode+"_history.json")).read_bytes()).hexdigest(),
           panel=sha256("".join(hashes).encode()).hexdigest(),cases=PANEL,
           production=False,payment=False,simulated=True)
    for g,want in zip(GROUPS,(4,-4,0),strict=True):
        a=h[g]
        rows,more=parse(g,a["frames"])
        check(a["advance"]==more and a["arms"]==reports(rows))
        check(a["sensitivity"]==sensitivity(rows))
        result=group_score(panel,assets,seed,g,a)
        v=a["scores"]["adaptive"]
        paid=a["meter"]["attempts"]-a["meter"].get("failed",0)
        learn=(v["per_task"]>0 and v["at_zero"]>0) if want else (
               not more and paid==PILOT*OWNERS)
        kept=all(x==want for k,x in a["arms"].items() if k=="primary" or k.startswith("without_"))
        stress=a["sensitivity"]=={str(want):2*OWNERS*(OWNERS+1)}
        result.update(learn=learn,kept=kept,stress=stress,
                      joint=learn and kept and stress and result["passed"])
        r[g]=result
        print(g,result["joint"],flush=True)
    r["joint"]=all(r[g]["joint"] for g in GROUPS)
    dump(dest/(mode+"_future.json"),r)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:4]),sys.argv[4])
