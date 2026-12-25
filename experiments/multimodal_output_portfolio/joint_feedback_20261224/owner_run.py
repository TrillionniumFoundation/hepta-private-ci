"""Run the test-only portfolio target without changing its protocol deadlines."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time


def run(exe,cli,cwd,root):
    from request_run import sha,check
    os.umask(0o077)
    exe,cli,cwd,root=[Path(p).resolve()for p in (exe,cli,cwd,root)]
    original=[sha(exe),sha(cli)]
    env=dict(os.environ,HEPTA_COGNITIVE_TEST_CODEX_EXE=str(cli),RUST_TEST_THREADS="1",RUST_MIN_STACK="33554432")
    for k in ("HEPTA_TEST_HIA_ORDER_BATCH","HEPTA_TEST_HIA_ORDER_SOCKET","HEPTA_TEST_HIA_SCORE_SOCKET",
              "HEPTA_TEST_PAID_HOST","HEPTA_TEST_PAID_BATCH","HEPTA_TEST_PAID_PROTOCOL","HEPTA_TERMINAL_FIT_RESTART"):
        env.pop(k,None)
    test="learning_fit::portfolio"
    names=subprocess.check_output([str(exe),"--list"],env=env,cwd=cwd,text=True).splitlines()
    check([v for v in names if v.endswith(": test")]==[test+": test"],"test target")
    outcomes=[]
    for schedule in (0,1):
        dest=root.with_name(root.name+"-"+str(schedule))
        dest.mkdir(mode=0o700)
        (dest/"schedule").write_text(str(schedule))
        log=dest/"private.log"
        with TemporaryDirectory(prefix="b",dir="/tmp")as tmp:
            env.update(HEPTA_PANEL_TEST_ROOT=str(dest),HEPTA_TEST_SOCKET_TMPDIR=tmp,
                       HEPTA_NATIVE_CAPTURE_TEST_TMPDIR=tmp)
            t=time.monotonic()
            with log.open("xb")as f:
                p=subprocess.run([str(exe),"--exact",test,"--nocapture"],env=env,cwd=cwd,stdout=f,
                                 stderr=subprocess.STDOUT,timeout=300)
            elapsed=time.monotonic()-t
        count=log.read_bytes().count(b"test result: ok. 1 passed;")
        success=p.returncode==0 and count==2
        row=dict(test=test,binary=original[0],cli=original[1],schedule=schedule,seconds=elapsed,code=p.returncode,
                 processes=count,log=sha(log),success=success,thread_stack=int(env["RUST_MIN_STACK"]))
        with (dest/"receipt.json").open("x")as f:
            json.dump(row,f,sort_keys=True)
        outcomes.append(success)
        print(schedule,p.returncode,count,round(elapsed,3),flush=True)
    check(original==[sha(exe),sha(cli)] and all(outcomes),"execution")


if __name__=="__main__":
    import sys
    run(*sys.argv[1:])
