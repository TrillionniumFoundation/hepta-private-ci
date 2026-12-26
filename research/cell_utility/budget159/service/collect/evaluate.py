"""Read the frozen decisions and consume them on a separately seeded paired panel."""
from hashlib import sha256
from pathlib import Path
import sys
from .collect import reconstruct
from .protocol import pins,check,HERE,GROUPS,M,PREFIX
from ..trial.train import frozen,read,dump,seed_at
from ..trial.score import group_score,PANEL,worlds,key


def run(src,model,folder):
    history=read(HERE,"history.json")
    check(history["pins"]==pins() and history["seed"]==seed_at(HERE/"history.txt"))
    fresh=seed_at(HERE/"future.txt")
    check(fresh!=history["seed"])
    impl,_,assets,_=frozen(src,model,False)
    public=worlds(impl.w,fresh,"collect/future",PANEL)
    hashes=[key(p) for p in public]
    check(len(set(hashes))==PANEL)
    report=dict(cases=PANEL,history=sha256((HERE/"history.json").read_bytes()).hexdigest(),
                seed=fresh,panel=sha256("".join(hashes).encode()).hexdigest(),
                production=False,payment=False)
    for i,group in enumerate(GROUPS):
        data=history[group]
        pool,arms=reconstruct(data["frames"],group)
        check(arms==data["arms"] and pool.advance==data["advance"])
        result=group_score(public,assets,fresh,group,data)
        a=data["scores"]["adaptive"]
        all_live=[arms["primary"]]+[arms["without_"+str(j)] for j in range(M)]
        want=(4,-4,0)[i]
        if want:
            passed=a["at_zero"]>0 and a["per_task"]>0
        else:
            passed=not pool.advance and data["meter"]["attempts"]-data["meter"].get("failed",0)==M*PREFIX
        result["joint_pass"]=result["passed"] and passed and all(y==want for y in all_live)
        report[group]=result
        print(group,result["joint_pass"],flush=True)
    report["pass"]=all(report[n]["joint_pass"] for n in GROUPS)
    dump(folder/"future.json",report)
    print(sha256((folder/"future.json").read_bytes()).hexdigest())


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
