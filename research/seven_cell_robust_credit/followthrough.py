"""Rebuild the expanded Linux research bundle. Replay both new panels offline."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

from replay import HERE, digest, same


def main(compiler, replay, csv, work):
    work.mkdir(mode=0o700)
    lib = work/"package"
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def compare(label, script, *args):
        print(label, flush=True)
        result = work/(label+".json")
        with result.open("xb") as out, (work/(label+".log")).open("xb") as err:
            subprocess.run([sys.executable,"-B",HERE/script,*args], stdout=out,stderr=err,
                           env=env,cwd=work,check=True)
        same(result.read_bytes(),(HERE/result.name).read_bytes(),label)
        return {label:digest(result)}

    def test(study):
        name = study+".py"
        policy = work/(study+".mask")
        deliveries = work/(study+".reads")
        binaries = [lib/"pool_credit.so"]
        if study=="veto":
            binaries += [lib/"paired_gate.so"]
        record = compare(study+"_lock",name,"fit",csv,lib,*binaries,policy)
        record.update(compare(study+"_results",name,"test",csv,lib,policy,HERE/(study+"_lock.json")))
        record.update(compare(study+"_io","transfer_io.py",study,"run",csv,policy,lib,deliveries))
        if study=="veto":
            for n in ("veto_budget","veto_sensitivity"):
                record.update(compare(n,n+".py",deliveries))
        return record

    def finite():
        return {**compare("finite_paths","finite.py","paths",lib/"finite_guard.so"),
                **compare("finite_replay","finite.py","old",lib/"finite_guard.so",
                          csv,replay,lib/"shared_credit.so")}

    with ThreadPoolExecutor(max_workers=3) as group:
        independent=[group.submit(compare,n,n+".py") for n in ("finite_counts","finite_stress")]
        data = compare("expanded_runs","expanded_set.py","qualify",compiler,replay,csv,lib)
        independent.extend([group.submit(test,"veto"),group.submit(test,"transfer"),group.submit(finite)])
        for future in independent:
            data.update(future.result())
    with (work/"unittest.log").open("xb") as out:
        subprocess.run([sys.executable,"-B","-m","unittest","-v","test_veto","expanded_checks"],
                       cwd=HERE,env=dict(env,EXPANDED_SET=str(lib)),stdout=out,stderr=subprocess.STDOUT,check=True)
    result = dict(exact=data, lock=digest(lib/"manifest.json"), suite=digest(Path(__file__)),
                  scripts={k:digest(HERE/k) for k in (
                    "artifact_set.py","expanded_set.py","expanded_checks.py","test_veto.py",
                    "finite_counts.py","finite_stress.py","finite.py","transfer.py","transfer_io.py",
                    "veto.py","veto_budget.py","veto_sensitivity.py")},
                  tests=["test_veto","expanded_checks"],offline=True)
    with (work/"finished.json").open("x") as out:
        out.write(json.dumps(result,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
