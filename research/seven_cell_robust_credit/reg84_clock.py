"""Measure the complete child, including interpreter startup and result emission, on Linux."""
from hashlib import sha256
import json,resource,subprocess,sys,time
from pathlib import Path

if __name__=="__main__":
    start=time.perf_counter_ns()
    outcome=subprocess.run([sys.executable,"-B",*sys.argv[1:]],stdout=subprocess.PIPE,check=True)
    elapsed=time.perf_counter_ns()-start
    uses=resource.getrusage(resource.RUSAGE_CHILDREN)
    report=dict(task=sys.argv[1],wall_ns=elapsed,user=uses.ru_utime,system=uses.ru_stime,
                maxrss_kib=uses.ru_maxrss,source=sha256(Path(sys.argv[1]).read_bytes()).hexdigest(),
                result=sha256(outcome.stdout).hexdigest())
    with open("meter.json","x") as file:
        file.write(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n")
    sys.stdout.buffer.write(outcome.stdout)
