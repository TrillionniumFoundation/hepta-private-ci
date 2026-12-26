"""Supervise isolated readers; finish all arm predictions before a separate scoring invocation."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import subprocess
import sys

from dialogue_source import HERE,check,digest,put


def invoke(name,args,output):
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONHASHSEED="0")
    cmd=[sys.executable,"-B","-s",HERE/("dialogue_"+name+".py"),*args]
    result=subprocess.run(cmd,stdout=subprocess.PIPE,cwd=output.parent,env=env,check=True)
    value=json.loads(result.stdout)
    put(output,result.stdout)
    return value


def run(image,models,policy,free,memory,out,*extra):
    out.mkdir(mode=0o700)
    root=out/"orders"
    manifest=out/"route.json"
    request=invoke("route",[image,models,policy,free,root,*extra],manifest)
    def evaluate(arm):
        dest=out/arm
        invoice=out/(arm+".delivery")
        answer=out/(arm+".json")
        billed=invoke("send",[image,free,memory,root,arm,dest,manifest],invoice)
        report=invoke("answer",[models,free,root,dest,manifest,invoice,dest/"actions"],answer)
        check(billed["arm"]==report["arm"]==arm,"same policy")
        return arm,dict(invoice=digest(invoice),answer=digest(answer))
    with ThreadPoolExecutor(3) as pool:
        receipts=dict(pool.map(evaluate,request["orders"]))
    return dict(request=digest(manifest),results=receipts,source=digest(Path(__file__)))


if __name__=="__main__":
    args=[Path(v).resolve() for v in sys.argv[1:8]]
    print(json.dumps(run(*args,*sys.argv[8:]),sort_keys=True,indent=2))
