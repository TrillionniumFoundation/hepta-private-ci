"""Run every original learning_runtime test in its own process with private logs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess
import time
from request_run import sha,check

CORE=("learning_runtime_qualified","learning_runtime_no_update")
FIT=("owner_fit_qualified_then_use","owner_fit_distribution_change_retains_parent","adopt_after_retention",
     "adopt_two_successive_generations","retain_on_equal_budget_mixed_probes","orders::release_only_confirmed_orders")
STREAM=("paid_full","paid_fixed","paid_dynamic","refuses_unpaid_repeated_and_invalid_segments",
        "shared_schedule_frame_and_boundaries")
WANT=sorted(CORE+tuple("learning_fit::"+x for x in FIT)+tuple("learning_fit::stream::"+x for x in STREAM))


def baseline(exe,cli,cwd,dest):
    os.umask(0o077)
    dest=Path(dest)
    dest.mkdir(mode=0o700)
    exe,cli,cwd=map(lambda x:Path(x).resolve(),(exe,cli,cwd))
    env=dict(os.environ,HEPTA_COGNITIVE_TEST_CODEX_EXE=str(cli),RUST_TEST_THREADS="1")
    for key in ("HEPTA_TEST_HIA_ORDER_BATCH","HEPTA_TEST_HIA_ORDER_SOCKET","HEPTA_TEST_HIA_SCORE_SOCKET",
                "HEPTA_TEST_PAID_HOST","HEPTA_TEST_PAID_BATCH","HEPTA_TEST_PAID_PROTOCOL","HEPTA_TERMINAL_FIT_RESTART"):
        env.pop(key,None)
    orig=[sha(exe),sha(cli)]
    got=subprocess.check_output([str(exe),"--list"],cwd=cwd,env=env,text=True)
    names=sorted(x[:-6] for x in got.splitlines()if x.endswith(": test"))
    check(names==WANT,"test inventory")
    cases=[]
    for j,name in enumerate(names):
        log=dest/("%02d.log"%j)
        with TemporaryDirectory(prefix="b",dir="/tmp") as tmp:
            env.update(HEPTA_TEST_SOCKET_TMPDIR=tmp,HEPTA_NATIVE_CAPTURE_TEST_TMPDIR=tmp)
            t=time.monotonic()
            with log.open("xb") as f:
                cmd=[str(exe),"--exact",name,"--nocapture"]
                result=subprocess.run(cmd,env=env,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,timeout=120)
            n=log.read_bytes().count(b"test result: ok. 1 passed;")
            success=result.returncode==0 and n==(2 if name.split("::")[-1] in FIT[:5] else 1)
            cases.append(dict(name=name,success=success,code=result.returncode,
                       passed_processes=n,elapsed=time.monotonic()-t,log=sha(log)))
            print(j,name,result.returncode,n,flush=True)
    check([sha(exe),sha(cli)]==orig,"binary changes")
    with (dest/"record.json").open("x")as f:
        json.dump(dict(binary=orig[0],cli=orig[1],tests=cases),f,sort_keys=True)
    check(all(x["success"] for x in cases),"baseline failures")


if __name__=="__main__":
    import sys
    baseline(*sys.argv[1:])
