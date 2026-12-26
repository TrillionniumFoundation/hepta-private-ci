"""Separate host, weekly policy subprocess and metered archive. Keep raw traces local."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import Struct
import subprocess
import sys
import time

from meter_source import HERE,check,packed
from retention_index import sample
from retention_search import ORDER as NAMES
from retention_worker import book,POLICIES

WORD = Struct(">Q")
ARMS = ("parent",*NAMES,*POLICIES)
RECEIPT = Struct(">IQ")


def prepare(folder,work,wave):
    work.mkdir()
    # Host alone handles true values. Never pass two adjacent cache weeks together.
    cohorts = [sample(folder,wave,g,"C") for g in range(10)]
    with (work/"private").open("xb") as hidden,(work/"inputs").open("xb") as inputs:
        for w in range(5):
            for g,group in enumerate(cohorts):
                batch = []
                for col,rows in group.items():
                    part = rows[28*w:28*(w+1)]
                    check(len(part)==28,"partial week")
                    batch.append([col,*[x for _,x,_ in part]])
                    hidden.write(b"".join(WORD.pack(y) for _,_,y in part))
                inputs.write(packed(dict(cache=batch,sequence=10*w+g)))
    check((work/"private").stat().st_size==51800*WORD.size,"billing table")


def charge(fd,index,bits,history):
    check(len(bits)==28 and all(type(x)==int and x in (0,1) for x in bits),"invalid request")
    for j,b in enumerate(bits,index):
        if b:
            data = os.pread(fd,WORD.size,j*WORD.size)
            check(len(data)==WORD.size,"incomplete response")
            history.write(RECEIPT.pack(j,WORD.unpack(data)[0]))


def handle(work,child,traces,tables,log,duration):
    billing = Counter()
    with (work/"private").open("rb") as private,(work/"inputs").open("rb") as public:
        for i in range(50):
            request = public.readline()
            packet = json.loads(request)
            check(packet["sequence"]==i,"host order")
            child.stdin.write(request)
            child.stdin.flush()
            raw = child.stdout.readline(400000)
            reply = json.loads(raw)
            check(raw==packed(reply) and reply["sequence"]==i,"reply identity")
            log.write(raw)
            check(set(reply["bits"])==set(ARMS) and set(reply["scores"])==set(NAMES),"methods")
            limits = []
            for (col,_,h),inputs in zip(tables[i%10]["prices_and_cuts"],packet["cache"],strict=True):
                check(inputs[0]==col,"customer")
                parent = [int(b>h) for b in inputs[1:]]
                limits.append(parent)
            check(limits==reply["bits"]["parent"],"reference actions")
            for arm in ARMS:
                start = time.perf_counter_ns()
                for k,(bits,base) in enumerate(zip(reply["bits"][arm],limits,strict=True)):
                    check(sum(bits)==sum(base),"weekly overspend or missing read")
                    charge(private.fileno(),(i*37+k)*28,bits,traces[arm])
                    billing[arm] += sum(bits)
                duration[arm] += time.perf_counter_ns()-start
        check(not public.read(1),"tail")
    check(len(set(billing.values()))==1,"unmatched queries")
    child.stdin.close()
    check(not child.stdout.read(1) and child.wait(timeout=60)==0,"worker exit")
    return dict(billing=billing,rank_calls=len(NAMES)*51800)


def dispatch(work,root,native,out,tables,wave,freeze):
    from contextlib import ExitStack
    out.mkdir()
    start = time.perf_counter_ns()
    duration = Counter()
    with ExitStack() as stack:
        traces = {name:stack.enter_context((out/name).open("xb")) for name in ARMS}
        log = stack.enter_context((out/"actions").open("xb"))
        err = stack.enter_context((out/"worker_time").open("xb"))
        args = [sys.executable,"-B","-u",HERE/"retention_worker.py",root.resolve(),native.resolve(),
                str(wave),freeze]
        with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,cwd=HERE,
                              close_fds=True) as child:
            try:
                status = handle(work,child,traces,tables,log,duration)
            except BaseException:
                if child.poll() is None:
                    child.kill()
                raise
    elapsed = time.perf_counter_ns()-start
    timing = json.loads((out/"worker_time").read_bytes())
    timing.update(billing=duration,elapsed=elapsed)
    (out/"time_ns").write_bytes(packed(timing))
    status["digest"] = {k:sha256((out/k).read_bytes()).hexdigest() for k in (*ARMS,"actions")}
    return status


def run(folder,root,native,work,wave,freeze):
    tables = book(wave,freeze)
    prepare(folder,work,wave)
    first = dispatch(work,root,native,work/"forward",tables,wave,freeze)
    cold = dispatch(work,root,native,work/"cold",tables,wave,freeze)
    check(first==cold,"different cold reply")
    for k in ("actions",*ARMS):
        check((work/"forward"/k).read_bytes()==(work/"cold"/k).read_bytes(),"replay "+k)
    return dict(frozen=freeze,wave=wave,new_process_equal=True,one_run=first)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(run(*map(Path,sys.argv[1:5]),int(sys.argv[5]),sys.argv[6]),sort_keys=True,indent=2))
