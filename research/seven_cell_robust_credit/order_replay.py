"""Regenerate numeric artifacts locally. Does not create new live acknowledgments or claim timings."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

import schedule_set
from replay import HERE,digest,read,same
from seven_inputs import make
from seven_roles import freeze,names,put
from seven_delivery import deliver,predict,score


def main(compiler,replay,root,public,work):
    work.mkdir(mode=0o700)
    library=work/"native"
    manifest=schedule_set.build(compiler,library)
    same(manifest,read("schedule_lock.json"),"compiled package")
    api=schedule_set.Package(library)
    def makefile(field):
        return work/(field+".json")
    v,s,o,d,p,l=map(makefile,("visible","store","orders","provided","predictions","labels"))
    old=read("seven_live_predictions.json")
    scores=read("seven_live_score.json")
    for field in ("visible","store"):
        put(makefile(field),{key:make(public,key,field) for key in names})
        same(digest(makefile(field)),old[field],field)
    locked,_,actions=freeze(v,api.ops)
    same(locked,read("seven_live_lock.json"),"AB")
    put(o,{key:[actions[key](i) for i in range(42)] for key in names})
    same(digest(o),old["orders"],"offline orders match prior acknowledgments")
    deliver(v,o,old["orders"],s,d)
    same(digest(d),old["provided"],"receipt")
    predict(v,o,old["orders"],d,p)
    same(digest(p),old["predictions"],"classification")
    put(l,{key:make(public,key,"labels") for key in names})
    same(score(v,o,old["orders"],s,l,p,old["predictions"]),scores,"live results")
    rows={"seven_live_score.json":digest(HERE/"seven_live_score.json")}
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    def compare(key,script,*args,stdout=True):
        name=key+".json"
        dest=work/name
        with (work/(key+".log")).open("xb") as stderr:
            cmd=[sys.executable,"-B",HERE/(script+".py"),*args]
            if stdout:
                with dest.open("xb") as out:
                    subprocess.run(cmd,cwd=work,env=env,stderr=stderr,stdout=out,check=True)
            else:
                subprocess.run([*cmd,dest],cwd=work,env=env,stderr=stderr,stdout=stderr,check=True)
        same(digest(dest),digest(HERE/name),name)
        rows[name]=digest(dest)
    rank,cost,state,select=[library/(name+".so") for name in ("rank_guard","batch_cost","coupled_q24","lineage_pick")]
    def series():
        compare("wide_external_lock","wide_external","fit",root/"AER",state,select,stdout=False)
        compare("wide_external_runs","wide_external","test",root/"AER",state,makefile("wide_external_lock"),stdout=False)
        compare("wide_crosscheck","wide_crosscheck",root/"AER")
    def base():
        compare("rank_lock","rank_boxes",v,rank,makefile("boxes"))
        compare("stream_lock","stream_votes",v,o,d,rank,makefile("stream"))
        with (work/"witness.log").open("xb") as log:
            subprocess.run([sys.executable,"-B",HERE/"stream_witness.py",v,d,makefile("stream"),makefile("witnesses")],
                           cwd=work,env=env,stdout=log,stderr=log,check=True)
        compare("stream_results","stream_verify",work)
        compare("rank_grid_cpu","rank_grid_make","compare",work,stdout=False)
    def exact():
        compare("ordered_lock","ordered_exact",v,o,d,rank,makefile("exact"))
        compare("ordered_verification","ordered_check",work,makefile("exact"))
    def price():
        compare("batch_price_lock","batch_price","fit",v,rank,cost,stdout=False)
        compare("batch_price_runs","batch_price","test",v,o,d,p,rank,cost,makefile("batch_price_lock"))
    def fresh():
        compare("schedule_result","schedule_set","qualify",compiler,replay,root,work,work/"second")
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(f) for f in (fresh,series,exact,base,price)]
        for job in jobs:
            job.result()
    with (work/"tests.log").open("xb") as out:
        subprocess.run([sys.executable,"-B","-m","unittest","-v","test_prices","test_ordered","test_seven_live",
                        "test_veto","test_coupled","test_mix"],cwd=HERE,env=env,stdout=out,stderr=out,check=True)
    put(work/"completed.json",dict(offline=True,price_timing=False,live_rust=False,outputs=rows,
                                   manifest=digest(library/"manifest.json"),script=digest(Path(__file__))))


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
