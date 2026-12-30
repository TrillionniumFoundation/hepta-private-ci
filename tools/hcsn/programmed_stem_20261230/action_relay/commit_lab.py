"""Run only this fixed companion experiment on a fresh, private Xvfb."""
from pathlib import Path
import json,sys,subprocess,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import private,check,HERE

def launch(mode):
    check(mode in ("probe","study"),"fixed experiment only")
    with tempfile.TemporaryDirectory(prefix="live-",dir=HERE) as tmp:
        env=dict(PATH="/usr/bin:/bin",LANG="C.UTF-8",HOME=tmp,TMPDIR=tmp,
                 XDG_CONFIG_HOME=tmp,XDG_CACHE_HOME=tmp,XDG_RUNTIME_DIR=tmp,XDG_DATA_HOME=tmp,
                 LIVE_XCALC="lab-only-v1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
        cmd=["/usr/bin/xvfb-run","-a","-s","-screen 0 960x760x24 -nolisten tcp",
             "/usr/bin/python3","-I","-B",str(HERE/"commit_lab.py"),mode]
        r=subprocess.run(cmd,env=env,cwd=tmp,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=360)
        if r.returncode!=0:
            raise RuntimeError((r.returncode,r.stderr.decode("utf-8","replace")[-1050:],r.stdout.decode("utf-8","replace")[-240:]))
        return json.loads(r.stdout)


if __name__=="__main__":
    private()
    sys.path[:0]=[str(HERE),str(HERE.parent/"action_live"),str(HERE.parent/"action_verify")]
    from commit import main
    print(json.dumps(main(sys.argv[1])))
