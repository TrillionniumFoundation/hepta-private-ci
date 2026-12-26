"""Precision guard in the HIA worker. Reuse the exact same run receipts and cutoffs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import struct
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns

import dispatch_native as d
from dispatch_native import compile_head,HERE,GRID,check,w


def guarded(msg,cap):
    status,value = d.integer(msg,cap)
    if status:
        return status,value
    n,_ = struct.unpack_from("<2I",msg)
    costs = struct.unpack_from(f"<{19*n}I",msg,8)
    columns = [costs[j*n:(j+1)*n] for j in range(19)]
    winner,total = struct.unpack_from("<BI",value)
    for col in columns:
        if col!=columns[winner] and sum(v*d.U//b for v,b in zip(col,columns[0]))<total+n:
            return 3,bytes([165])*cap
    return 0,value


def controlled(kernel,rows,tasks):
    rc,value = kernel.call(d.frame(rows,tasks),5+len(tasks))
    if rc==3:
        index = d.exact(rows)
        return index,bytes(w.decide(GRID[index],*t) for t in tasks),True
    check(rc==0)
    return value[0],value[5:],False


def examples():
    for n in (0,1,2,5,6,10,12,24):
        for minimum in range(19):
            row = [2**32-1]*19
            if minimum:
                row[minimum] -= 2**29
            yield [row]*n
            yield [[100000000,99999999,99999998]+[100000000]*16]*n
            yield [[2**29]+[2**32-1]*18]*n
    g = random.Random(960523)
    for i in range(1024):
        n = i%24+1
        table = []
        for j in range(n):
            b = g.randrange(10**6,10**8)
            mode = i%5
            if mode==0:
                values = [b+g.randrange(-6,7) for _ in range(18)]
            elif mode==1:
                values = [g.randrange(1,8*b) for _ in range(18)]
            elif mode==2:
                values = [b//3]*14+[b-1]*4
            elif mode==3:
                values = [b+g.randrange(-20,10) for _ in range(18)]
                values[i%18] = b//2
            else:
                values = [b-50,b-51]+[b]*16
            table.append([b]+values)
        yield table


def controls(kernel):
    trials = Counter()
    tasks = [(1,1),(4095,1),(4095,257),(15,16),(16,16)]
    cap = 5+len(tasks)
    for rows in examples():
        packet = d.frame(rows,tasks)
        result = kernel.call(packet,cap)
        check(result==guarded(packet,cap))
        q = d.exact(rows)
        approximate = d.integer(packet,cap)[1][0]
        certified = d.certified(rows,approximate)
        check((result[0]==0)==certified)
        index,choices,fallback = controlled(kernel,rows,tasks)
        check(index==q and choices==bytes(w.decide(GRID[q],*x) for x in tasks))
        trials["valid"] += 1
        trials["fallback"] += int(fallback)
        trials["changed"] += int(q!=approximate)
        trials["changed_action"] += int(any(w.decide(GRID[q],*x)!=w.decide(GRID[approximate],*x)
                                           for x in tasks))
    malformed = []
    clean = d.frame([[300]*19],tasks)
    for msg,c in ((b"",5),(clean[:-1],cap),(clean,cap-1),(clean,cap+1),
                  (d.frame([[300]*19]*25,[]),5),(d.frame([],[(1,1)]*577),582)):
        malformed.append((msg,c,1))
    for value in (0,2400,2**32-1):
        for index in (1,9,18):
            row = [300]*19
            row[index] = value
            malformed.append((d.frame([[300]*19,row],tasks),cap,2))
    for query in ((0,1),(4096,1),(1,0),(1,258)):
        malformed.append((d.frame([],tasks+[query]),cap+1,2))
    for msg,c,expected in malformed:
        check(kernel.call(msg,c)==(expected,bytes([165])*c))
        trials["invalid"] += 1
    return dict(trials)


def time_all(old,new,frames):
    expected = [(0,z) for x,n,z in frames]
    methods = dict(H=new.call,G=guarded,F=old.call,I=d.integer)
    result = []
    for order in ("HGIF","GFHI","IHFG","FIGH","FIGH","IHFG","GFHI","HGIF"):
        clocks = {}
        for k in order:
            fun = methods[k]
            t,u = process_time_ns(),perf_counter_ns()
            values = [fun(packet,cap) for packet,cap,_ in frames]
            clocks[k] = [process_time_ns()-t,perf_counter_ns()-u]
            check(values==expected)
            del values
        result.append(dict(order=order,cost=clocks))
    return result


def run(root,compiler,path,measure=False):
    plan = json.loads((HERE/"dispatch_lock.json").read_bytes())
    prior = json.loads((HERE/"dispatch_native.json").read_bytes())
    tape = d.relay.st.read(path)
    check(d.relay.st.identify(tape)==json.loads((HERE/"symbol_receipt.json").read_bytes())["public"])
    with TemporaryDirectory() as out:
        old,before = compile_head(root,compiler,Path(out),95,
                                  generator=lambda _: (HERE/"dispatch_pick.hia").read_bytes())
        check(before==prior["compile"])
        new,after = compile_head(root,compiler,Path(out),96,
                                 generator=lambda _: (HERE/"dispatch_checked.hia").read_bytes())
        tests = controls(new)
        frames = []
        c = Counter()
        costs = d.training(plan,new,frames,c)
        jobs = []
        for i,j in enumerate(plan["graph"]["peers"]):
            batches = d.relay.batches(tape,i)
            reply,_ = d.use(i,batches,plan["graph"]["paths"][i],new,c,costs[i]+costs[j],frames)
            jobs.append(reply)
        check(jobs==prior["deployed"] and c==prior["counters"])
        summary = sha256()
        for x,n,z in frames:
            check(guarded(x,n)==(0,z))
            summary.update(x+z)
        data = dict(compile=after,guard=tests,frames=len(frames),summary=summary.hexdigest(),
                    jobs=jobs,production=False)
        if measure:
            data["time"] = time_all(old,new,frames)
        return data


if __name__=="__main__":
    print(w.wire(run(*map(Path,sys.argv[1:4]),measure="--time" in sys.argv[4:])).decode("ascii"))
