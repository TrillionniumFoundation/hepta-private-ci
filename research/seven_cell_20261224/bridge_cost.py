"""A matched-input cost comparison of transport strategies, never production dispatch."""
import argparse
import gzip
import io
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

import bridge

HERE=Path(__file__).resolve().parent


def worker(path, libs):
    stream, write = sys.stdin.buffer, sys.stdout.buffer
    for line in stream:
        kind, index, request=json.loads(line)
        output=io.BytesIO()
        original=(sys.stdin,sys.stdout)
        try:
            sys.stdin=SimpleNamespace(buffer=io.BytesIO(bytes.fromhex(request)))
            sys.stdout=SimpleNamespace(buffer=output)
            bridge.run(kind,path,libs,index)
        finally:
            sys.stdin,sys.stdout=original
        write.write(output.getvalue().hex().encode()+b"\n")
        write.flush()


def material(row):
    before=[bytes.fromhex(item) for item in row["before"]]
    request=before[0][16:-16]+before[2][16:-16]
    payload=row["status"].to_bytes(4,"little")
    for pair in zip(row["before"],row["after"],strict=True):
        payload+=bytes.fromhex("".join(pair))
    return row["kernel"],row["index"],request,payload


def measure(rows, libs, root, persistent):
    pipes=None
    elapsed=[]
    started=time.perf_counter_ns()
    try:
        if persistent:
            pipes=subprocess.Popen([sys.executable,"-B",__file__,libs,"--worker",root],
                                   stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        for kind,index,request,expected in rows:
            start=time.perf_counter_ns()
            if persistent:
                pipes.stdin.write(json.dumps([kind,index,request.hex()]).encode()+b"\n")
                pipes.stdin.flush()
                got=bytes.fromhex(pipes.stdout.readline().decode())
            else:
                got=subprocess.check_output([sys.executable,"-B",HERE/"bridge.py",kind,root,libs,str(index)],
                                            input=request,timeout=12)
            elapsed.append(time.perf_counter_ns()-start)
            if got!=expected:
                raise ValueError((index,"raw response changed"))
    finally:
        if pipes is not None:
            pipes.stdin.close()
            pipes.stdout.close()
            if pipes.wait(timeout=15):
                raise ValueError("worker failed")
    duration=time.perf_counter_ns()-started
    if len(list(root.iterdir()))!=2*len(rows):
        raise ValueError("files")
    inner=0
    for kind,index,request,expected in rows:
        name=f"{index:02}"
        start=json.loads((root/(name+".begin")).read_bytes())
        end=json.loads((root/(name+".return")).read_bytes())
        if start!={k:end[k] for k in start} or material(end)!=(kind,index,request,expected):
            raise ValueError("persisted call changed")
        inner+=end["duration_ns"]
    return {"total_ns":duration,"native_ns":inner,"median_response_ns":int(statistics.median(elapsed)),
            "calls":len(rows),"files":2*len(rows),"raw_response_mismatches":0}


def benchmark(libs):
    result={}
    for name, repeats in (("dual_parent",4),("series",2)):
        with gzip.open(HERE/"after_worker"/(name+".json.gz")) as f:
            rows=[material(r) for r in json.load(f)["calls"]]
        pairs=[]
        for i in range(repeats):
            comparison={}
            order=["fresh","reuse"] if i%2==0 else ["reuse","fresh"]
            for method in order:
                with tempfile.TemporaryDirectory() as temp:
                    comparison[method]=measure(rows,libs,Path(temp),method=="reuse")
            pairs.append({"order":order,**comparison})
        result[name]={"pairs":pairs, "ratio_of_medians":statistics.median(
            item["fresh"]["total_ns"] for item in pairs)/statistics.median(
            item["reuse"]["total_ns"] for item in pairs)}
    return {"scope":"Linux Python port replay with BEGIN/RETURN fsync. No Rust owner or adoption.",
            "python":sys.version.split()[0],"cases":result}


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("libs",type=Path)
    args.add_argument("--worker",type=Path)
    params=args.parse_args()
    if params.worker:
        worker(params.worker,params.libs)
    else:
        print(json.dumps(benchmark(params.libs.resolve()),indent=2))
