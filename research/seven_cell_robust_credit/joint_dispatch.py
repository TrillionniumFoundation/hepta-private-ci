"""Pay only for requested partitions. Keep local receipts for a separate verifier."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

from joint_peer import ARMS, HIGH
from joint_views import PART, QUESTION, EMPTY
from share_core import W, HERE, digest, encode, require, save


def read_side(folder, i, stamp, arm, transcript):
    path = folder/f"{i}.{arm}"
    require(not path.is_symlink() and path.stat().st_size == PART.size, "record size")
    with path.open("rb", buffering=0) as fd:
        buf = fd.read(PART.size)
    key, slot, x = PART.unpack(buf)
    require((key,slot) == (b"PMR1" if arm else b"PMR0",stamp), "returned key")
    require(x == EMPTY or int(x >= 75) == arm, "returned side")
    transcript.update(bytes([arm])+buf)
    return None if x == EMPTY else arm


def execute(method, views, target, kernel):
    clock = time.monotonic_ns()
    args = [sys.executable,"-B","-S",str(HERE/"joint_peer.py"),method,str(kernel.resolve())]
    proof = sha256()
    count = 0
    out = target/(method+".jsonl")
    with out.open("xb") as stream, subprocess.Popen(args, cwd=target, stdin=subprocess.PIPE,
                                                   stdout=subprocess.PIPE) as proc:
        def send(buf):
            proc.stdin.write(buf)
            proc.stdin.flush()
        setup = (views/"public.json").read_bytes()
        send(setup)
        for folder in sorted(p for p in views.iterdir() if p.is_dir()):
            for i in range(10):
                buf = (folder/f"{i}.input").read_bytes()
                stamp, code, b = QUESTION.unpack(buf)
                require(stamp == int(folder.name)*100+9+i, "query")
                send(encode([stamp,code,b]))
                ticket = proc.stdout.readline()
                key, raw, p = json.loads(ticket)
                require(key == stamp and all(type(n) is int and 0 <= n <= W for n in (raw,p)), "ticket")
                proof.update(buf+ticket)
                selection = int(p>=HIGH)
                y = read_side(folder,i,stamp,selection,proof)
                n = 1
                if y is None:
                    y = read_side(folder,i,stamp,1-selection,proof)
                    n += 1
                count += n
                send(encode([stamp,n,y]))
                stream.write(encode([stamp,code,b,raw,p,n,y]))
                if y is None:
                    break
        proc.stdin.close()
        require(not proc.stdout.read() and proc.wait(timeout=30) == 0, "worker exit")
    return method, dict(file=digest(out), trace=proof.hexdigest(), reads=count, bytes=count*PART.size), dict(
        pid=proc.pid, elapsed_ns=time.monotonic_ns()-clock)


def run(views, target, kernel, jobs):
    require(1 <= jobs <= len(ARMS), "parallelism")
    require(json.loads((HERE/"joint_views.json").read_bytes())["table"] == digest(views/"public.json"), "table")
    require(json.loads((HERE/"joint_read_build.json").read_bytes())["kernel"]["library"]
            == digest(kernel/"joint_read.so"), "HIA image")
    target.mkdir(mode=0o700)
    start = time.monotonic_ns()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(execute,arm,views,target,kernel) for arm in ARMS]
        answers = [v.result() for v in futures]
    log = {k:timing for k,_,timing in answers}
    require(len({x["pid"] for x in log.values()}) == len(ARMS), "processes")
    save(target/"time.json",encode(dict(commands=log,jobs=jobs,elapsed_ns=time.monotonic_ns()-start)))
    return {k:receipt for k,receipt,_ in answers}


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:4]),int(sys.argv[4]))))
