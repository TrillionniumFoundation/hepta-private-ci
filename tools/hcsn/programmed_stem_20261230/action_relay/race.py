"""Run only this fixed companion experiment on a fresh, private Xvfb."""
from pathlib import Path
import json,sys,subprocess,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import private,check,HERE

def launch(mode):
    check(mode in ("race",),"fixed experiment only")
    with tempfile.TemporaryDirectory(prefix="live-",dir=HERE) as tmp:
        env=dict(PATH="/usr/bin:/bin",LANG="C.UTF-8",HOME=tmp,TMPDIR=tmp,
                 XDG_CONFIG_HOME=tmp,XDG_CACHE_HOME=tmp,XDG_RUNTIME_DIR=tmp,XDG_DATA_HOME=tmp,
                 LIVE_XCALC="lab-only-v1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
        cmd=["/usr/bin/xvfb-run","-a","-s","-screen 0 960x760x24 -nolisten tcp",
             "/usr/bin/python3","-I","-B",str(HERE/"race.py"),mode]
        r=subprocess.run(cmd,env=env,cwd=tmp,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=360)
        if r.returncode!=0:
            raise RuntimeError((r.returncode,r.stderr.decode("utf-8","replace")[-1050:],r.stdout.decode("utf-8","replace")[-240:]))
        return json.loads(r.stdout)



def collide():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from bridge import session,LCD,editor,REPORT,proof_of_disk
    from commit import experiment
    from goals_relay import prompts
    from publication import SINK,publish,prepare,retract,read_current
    values=[]
    with session() as p:
        lcd=LCD(p)
        for i in (0,1):
            SINK.mkdir(mode=0o700)
            with editor() as e:
                record=experiment(p,lcd,e,prompts()[i],"hia","clean",None)
            check(record["reason"]=="delivered" and proof_of_disk()=="","source evidence")
            values.append(record["published"])
            if i==0:
                REPORT.rename("first.txt")
                SINK.rmdir()
    check(len(set(values))==2,"distinct bytes")
    n=32
    winners=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i in range(n):
            check(read_current() is None,"no stale object")
            copies=[prepare(x,prior=bool(j)) for j,x in enumerate(values)]
            start=Barrier(2,timeout=10)
            def submit(candidate):
                start.wait()
                return publish(candidate)
            futures=[pool.submit(submit,c) for c in copies]
            observed=[f.result(timeout=15) for f in futures]
            check(sum(t is not None for t in observed)==1,"one winner")
            win=next(i for i,t in enumerate(observed) if t is not None)
            check(read_current()==values[win],"winner's exact bytes")
            winners.append(win)
            retract(observed[win])
    check(read_current() is None and not list(SINK.iterdir()),"slot cleared")
    # Avoid asserting that a fair scheduler chooses either side equally often.
    return dict(contenders=values,rounds=n,one_winner_checked=len(winners),
                matches_winner=len(winners),refused_losers=len(winners),cleared=len(winners))


if __name__=="__main__":
    if sys.argv[1:]==["race"]:
        private()
        sys.path[:0]=[str(HERE),str(HERE.parent/"action_live"),str(HERE.parent/"action_verify")]
        print(json.dumps(collide()))
    else:
        check(len(sys.argv)==1,"no options")
        from score import locked,digest
        locked()
        for name,d in json.loads((HERE/"COMMIT_LOCK.json").read_bytes()).items():
            check(digest((HERE/name).read_bytes())==d,"changed companion")
        result=launch("race")
        from score import GOLD
        check(tuple(result["contenders"])==GOLD[:2],"source outputs")
        print(json.dumps(result,sort_keys=True,indent=2))
