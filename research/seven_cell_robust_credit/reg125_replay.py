"""Replay committed versions in fresh processes. Rebuild only from the required inputs per stage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os,resource,shutil,subprocess,sys,time
from reg125_batch import REQUIRED,SCRIPTS
from lineage_source import wire,digest,check


def invoke(directory,args,expected):
    env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL") if k in os.environ}
    env.update(PYTHONHASHSEED="0",HOME=str(directory),TMPDIR=str(directory),PYTHONNOUSERSITE="1")
    start=time.monotonic_ns()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    res=subprocess.run([sys.executable,"-B",*args],cwd=directory,env=env,capture_output=True,timeout=180)
    elapsed=time.monotonic_ns()-start
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    if res.returncode:
        raise RuntimeError(res.stderr.decode()[-440:].replace(str(directory),"private"))
    check(res.stdout==Path(expected).read_bytes())
    with (directory/expected).open("xb") as handle:
        handle.write(res.stdout)
    cpu=round(1e6*((after.ru_utime-before.ru_utime)+(after.ru_stime-before.ru_stime)))
    return [len(res.stdout),digest(json.loads(res.stdout)),elapsed,cpu]


def trace(native):
    fixed=list(REQUIRED)+[x+".py" for x in SCRIPTS]
    fixed.extend(["reg125_bound.py","reg125_cold.py","reg125_score.py","reg125_b.json"])
    fixed.extend(f"reg124_data{i}.json" for i in range(9))
    fixed.extend(f"reg125_{p}{i}.json" for p in ("a","g") for i in range(1,9))
    check(len(fixed)==len(set(fixed)))
    out={"native":bool(native),"input_bytes":sum(Path(f).stat().st_size for f in fixed)}
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        for f in fixed:
            check(Path(f).is_file() and not Path(f).is_symlink())
            shutil.copyfile(f,d/f)
        for step,file in [("select","reg125_selection.json"),("cold","reg125_cold.json")]:
            check(not (d/"reg125_c.json").exists())
            out[step]=invoke(d,["reg125_cold.py",step,*native],file)
        shutil.copyfile("reg125_c.json",d/"reg125_c.json")
        out["score"]=invoke(d,["reg125_score.py"],"reg125_score.json")
    return out


if __name__=="__main__":
    check(len(sys.argv) in (1,2))
    sys.stdout.buffer.write(wire(trace([str(Path(s).resolve()) for s in sys.argv[1:]])))
