"""Run the literal packed source, deliberately stop, restore, score and verify each full-size graph."""
import argparse,json,os,shutil,subprocess,sys
from pathlib import Path


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("tmp",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True);a.tmp.mkdir(exist_ok=True,parents=True);src=Path(__file__).resolve().parent
    env={**os.environ,"OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MALLOC_ARENA_MAX":"2"}
    for arm in ("full","transformer","hybrid","off","lif","lif_residual"):
        report=a.out/(arm+".json")
        if report.exists():continue
        work=a.tmp/arm
        if work.exists():shutil.rmtree(work)
        work.mkdir();out=work/"out";cache=work/"scratch";log=a.out/(arm+".log")
        base=[sys.executable,str(src/"kaggle_scale.py"),"--smoke","--smoke-arm",arm,"--local-data",str(a.data.resolve()),
              "--out",str(out),"--cache",str(cache),"--seconds","1000"]
        with log.open("a") as fp:
            subprocess.run(base+["--pause-after","1"],env=env,stdout=fp,stderr=fp,check=True)
            initial=json.loads((out/"result.json").read_text())
            assert initial["status"]=="PARTIAL_REQUIRES_RESUME"
            shutil.rmtree(cache)
            subprocess.run(base+["--resume-from",str(out)],env=env,stdout=fp,stderr=fp,check=True)
            subprocess.run([sys.executable,str(src/"smoke_compare.py"),str(a.data),str(out/"result.json"),str(report)],
                           stdout=fp,stderr=fp,env=env,check=True)
        print(arm,"passed",flush=True)
        shutil.rmtree(work)
