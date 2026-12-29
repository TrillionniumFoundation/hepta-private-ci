"""Fit in fresh directories. Make future labels unavailable as inputs to all eight invocations."""
from pathlib import Path
import json,os,resource,shutil,subprocess,sys,tempfile,time
from reg124_freeze import data,GEN
from lineage_source import wire,check,digest

REQUIRED=("reg121_frozen.json","reg123_frozen.json","reg123_ab.json","reg124_frozen.json",
          "reg124_rules.json","reg124_stats.json","reg125_native.json","reg123_native.json",
          "maskmass.hepta","rankweight.hepta")
SCRIPTS=("reg121_freeze","reg121_source","reg118_provider","reg123_route","reg123_freeze",
         "reg123_weight","reg123_source","reg123_pair","reg123_model","reg124_fixed",
         "reg124_freeze","reg124_pair","reg125_train","reg125_update","lineage_source","lineage_arithmetic")


def run(limit,paths):
    check(limit in GEN and len(paths) in (0,2))
    fixed=list(REQUIRED)+[name+".py" for name in SCRIPTS]
    for i,(name,_,_) in enumerate(data("reg124_frozen")["parts"]):
        check(name==f"reg124_data{i}.json")
        fixed.append(name)
    out=[]
    total=[]
    for g in range(1,limit+1):
        files=fixed+[f"reg125_a{k}.json" for k in range(1,g+1)]
        if g>1:
            files.append(f"reg125_g{g-1}.json")
        with tempfile.TemporaryDirectory(prefix="choice-") as tmp:
            for fn in files:
                check(Path(fn).name==fn and Path(fn).is_file() and not Path(fn).is_symlink())
                shutil.copyfile(fn,Path(tmp)/fn)
            start=time.monotonic_ns()
            env={k:os.environ[k] for k in ("PATH","PYTHONPATH","LANG","LC_ALL") if k in os.environ}
            env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",PYTHONHASHSEED="0",OMP_NUM_THREADS="1",
                       OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",HOME=tmp,TMPDIR=tmp)
            cmd=[sys.executable,"-B","reg125_train.py",str(g),*paths]
            p=subprocess.run(cmd,cwd=tmp,env=env,capture_output=True,timeout=270)
            if p.returncode:
                print(p.stderr.decode()[-520:].replace(tmp,"temporary"),file=sys.stderr)
                raise ValueError("fit stopped")
            elapsed=time.monotonic_ns()-start
            obj=json.loads(p.stdout)
            check(wire(obj)==p.stdout and obj["g"]==g)
            cost=json.loads((Path(tmp)/"train_cost.json").read_bytes())
            cost["observed_ns"]=elapsed
            total.append(cost)
            with Path(f"reg125_g{g}.json").open("xb") as fp:
                fp.write(p.stdout)
            out.append([g,digest(obj),len(p.stdout),obj["steps"],obj["bank"]["kernel_calls"]])
    with Path("train_costs.json").open("xb") as fp:
        fp.write(wire(total))
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(int(sys.argv[1]),[str(Path(p).resolve()) for p in sys.argv[2:]])))
