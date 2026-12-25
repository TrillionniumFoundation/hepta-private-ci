"""Standalone offline proof checks for the later three cohorts. No cloud work."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

from replay import digest, HERE, same


def main(compiler,old,root,work):
    work.mkdir(mode=0o700)
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    library=work/"package"
    seq,panel=root/"timeSeriesDataSets",root/"fpp2"
    state,picker,edge,mix=[library/(s+".so") for s in ("coupled_q24","lineage_pick","lineage_edge","mix_credit")]
    def check(name,script,*args):
        print("Checking",name,flush=True)
        path=work/(name+".json")
        with path.open("xb") as out,(work/(name+".log")).open("xb") as err:
            subprocess.run([sys.executable,"-B",HERE/(script+".py"),*args],
                           check=True,cwd=work,env=env,stdout=out,stderr=err)
        same(path.read_bytes(),(HERE/path.name).read_bytes(),name)
        return {path.name:digest(path)}
    records=check("mixed_runs","mixed_set","qualify",compiler,old,root,library)
    def lineage():
        result={}
        e,f=work/"E.policy",work/"F.policy"
        for g,path in (("E",e),("F",f)):
            for step,suffix in (("freeze","lock"),("test","scores")):
                result.update(check("lineage_"+g+"_"+suffix,"lineage",step,g,seq,state,picker,path))
        for label in ("lineage_audit","lineage_capacity","lineage_paths"):
            result.update(check(label,label,seq,e,f))
        result.update(check("lineage_reach","lineage_reach",edge,e,f))
        return result
    def mixture():
        path=work/"G.policy"
        return {**check("mix_lock","mix_study","fit",panel,state,picker,mix,path),
                **check("mix_scores","mix_study","test",panel,state,picker,mix,path),
                **check("mix_budget","mix_budget",panel,path),**check("mix_raw","mix_raw",panel,path)}
    with ThreadPoolExecutor(max_workers=3) as pool:
        checks=[pool.submit(lineage),pool.submit(mixture),pool.submit(check,"wide_replay","wide_replay",root,state,picker)]
        for future in checks:
            records.update(future.result())
    with (work/"tests.log").open("xb") as f:
        subprocess.run([sys.executable,"-B","-m","unittest","-v","test_mix","test_coupled","test_veto"],
                       cwd=HERE,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    result=dict(package=digest(library/"manifest.json"),outputs=records,offline=True,
                scripts={name:digest(HERE/name) for name in (
                    "joint_replay.py","mixed_set.py","family_set.py","artifact_set.py","lineage_reach.py",
                    "lineage_audit.py","lineage_capacity.py","lineage_paths.py","mix_budget.py","mix_raw.py",
                    "wide_state.py","wide_replay.py","test_mix.py","test_coupled.py","test_veto.py")})
    with (work/"completed.json").open("x") as out:
        out.write(json.dumps(result,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
