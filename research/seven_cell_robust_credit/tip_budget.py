"""Locate public CPU and service-budget specifications in the frozen text inventory. No workload execution."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from sense_prepare import HERE,check,digest

MARKERS={
    "quarter":(b"25000 100000",b"25000/100000",b"0.25 cpu",b"cpu=0.25",b"cpuquota=25%",b"cpu-quota=25000",
               b"--cpus 0.25",b"cpu.max=25000",b"cpu.max` `25000",b"cpu: 0.25",b"cpu': 0.25",b"0.25cpu"),
    "period":(b"4s / 16",b"4s/16",b"4 s / 16",b"four second",b"four-second",b"4 seconds",b"4 second",b"4-second",
              "四秒".encode(),"4 秒".encode(),b"deadline_ms = 4000",b"deadline_ms=4000",b"timeout=4.0"),
    "size":(b"2 gib",b"2gib",b"2 gb",b"2gb",b"2147483648",b"2_147_483_648",b"memory.max",b"memoryswapmax"),
    "cell":(b"cell",b"agentd",b"hepta-neuron",b"learning_iteration","细胞".encode()),
    "parallel":(b"16",),
    "quota":(b"cpu.max",b"cpu_quota",b"cpuquota",b"cpu-quota",b"--cpus",b"cgroup"),
}


def scan(repo,path,out):
    baseline=json.loads((HERE/"tip_read.json").read_bytes())
    check(digest(path)==baseline["index"],"inventory")
    counter=Counter()
    ids=sorted(k.split()[0] for k in path.read_bytes().splitlines())
    rows=[]
    with tempfile.TemporaryFile() as file:
        file.write(b"".join(k+b"\n" for k in ids))
        file.seek(0)
        child=subprocess.Popen(["git","-C",repo,"--no-lazy-fetch","cat-file","--batch"],stdin=file,stdout=subprocess.PIPE)
        for oid in ids:
            h,t,n=child.stdout.readline().split()
            data=child.stdout.read(int(n)).lower()
            check(h==oid and t==b"blob" and child.stdout.read(1)==b"\n","reader")
            tags={k for k,v in MARKERS.items() if any(token in data for token in v)}
            counter.update(tags)
            if {"quarter","parallel"}<=tags or {"quota","period","parallel","size"}<=tags:
                rows.append(oid+b" "+",".join(sorted(tags)).encode()+b"\n")
                counter["inspect"]+=1
                counter["all_first_five"]+=int(set(MARKERS)-{"quota"}<=tags)
        check(not child.stdout.read() and child.wait()==0,"coverage")
    with out.open("xb") as f:
        f.writelines(rows)
    return dict(code=digest(Path(__file__)),input=baseline["verified"],index=baseline["index"],
                n=len(ids),selected=digest(out),counts=counter)


if __name__=="__main__":
    print(json.dumps(scan(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
