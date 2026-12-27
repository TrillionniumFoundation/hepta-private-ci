"""Compile the frozen C++ comparison and retain every run in both orders."""
from hashlib import sha256
from pathlib import Path
import json
from statistics import median
from subprocess import run,PIPE
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns
from resource import getrusage,RUSAGE_CHILDREN

HERE = Path(__file__).parent
FLAGS = ["-std=c++17","-Wall","-Wextra","-Werror","-O3","-ffp-contract=off"]
METHODS = ["edit","cold","direct","cold_mean","warm_mean","step","cached"]
VOLUMES = (-2,-1,0,1,16,64)


def require(ok):
    if not ok:
        raise ValueError("inconsistent fixture or measurement")


def clock():
    child = getrusage(RUSAGE_CHILDREN)
    return process_time_ns(),int((child.ru_utime+child.ru_stime)*1e9),perf_counter_ns()


def elapsed(tick):
    return [b-a for a,b in zip(tick,clock(),strict=True)]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def summarize(raw):
    records = iter(raw["runs"])
    stats = {}
    for queue in (0,1):
        stats[queue] = {}
        for q in VOLUMES:
            amounts = {}
            digests = set()
            changes = 0 if q==-2 else 2808 if q==-1 else 101088
            for repeat in range(3):
                for reverse in (0,1):
                    for name in (METHODS[::-1] if reverse else METHODS):
                        *title,(edits,read,trace,cpu,wall) = next(records)
                        require(title==[queue,q,repeat,reverse,name])
                        require(edits==changes and read==max(0,q)*changes and min(cpu,wall)>0)
                        digests.add(trace)
                        amounts.setdefault(name,[[],[]])[reverse].append((cpu,wall))
            require(len(digests)==1)
            middle = {k:[[median(z) for z in zip(*order,strict=True)] for order in v]
                      for k,v in amounts.items()}
            stats[queue][q] = middle
    require(next(records,None) is None)
    stable = {}
    for q in VOLUMES:
        timings = [stats[j][q] for j in (0,1)]
        ahead = {}
        for other in METHODS[1:]:
            ahead[other] = all(row["edit"][rev][index]<row[other][rev][index]
                              for row in timings for rev in (0,1) for index in (0,1))
        stable[q] = dict(against=ahead,best=all(ahead[x] for x in METHODS[1:-1]))
    return stats,stable


def measure(path):
    start = clock()
    evidence = json.loads((HERE/"input.json").read_bytes())
    for key,expected in evidence["files"].items():
        require(digest(HERE/key)==expected)
    require(digest(path)==evidence["packet"] and path.stat().st_size==evidence["bytes"])
    with TemporaryDirectory(prefix="crossedits-") as out:
        exe = Path(out)/"compare"
        tic = clock()
        run(["g++",*FLAGS,str(HERE/"compare.cc"),"-o",str(exe)],check=True)
        compile_clock = elapsed(tic)
        version = run(["g++","--version"],check=True,stdout=PIPE).stdout.decode().splitlines()[0]
        tic = clock()
        raw = json.loads(run([str(exe),str(path)],stdout=PIPE,check=True).stdout)
        execute_clock = elapsed(tic)
        size = exe.stat().st_size
        checksum = digest(exe)
    stats,verdict = summarize(raw)
    files = {key:digest(HERE/key) for key in ("input.json","bench.py","compare.cc")}
    return dict(source=files,compiler=version,flags=FLAGS,executable=size,build=checksum,
                medians=stats,stable=verdict,native=raw),dict(
                compile=compile_clock,execute=execute_clock,total=elapsed(start))


if __name__=="__main__":
    require(len(sys.argv)==3)
    result,timing = measure(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(timing,sort_keys=True,indent=2),file=stream)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
