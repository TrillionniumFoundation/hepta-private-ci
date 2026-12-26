"""Use the native learned cutoff to select actual solvers for the public workload."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns

import dispatch_fit as df
from dispatch_fit import check,w,HERE,key,GRID
from native_head import compile_head
import symbol_relay as relay

U = 1<<24


def frame(rows,tasks):
    values = [len(rows),len(tasks)]
    if rows:
        values.extend(z for col in zip(*rows,strict=True) for z in col)
    values.extend(z for task in tasks for z in task)
    return struct.pack(f"<{len(values)}I",*values)


def column(rows):
    return [sum((r[k]*U)//r[0] for r in rows) for k in range(19)]


def integer(msg,cap):
    # Separate implementation of the raw-frame contract for timing.
    bad = 1,bytes([165])*cap
    invalid = 2,bad[1]
    if len(msg)<8:
        return bad
    n,nt = struct.unpack_from("<2I",msg)
    if n>24 or nt>576 or len(msg)!=8+76*n+8*nt or cap!=5+nt:
        return bad
    data = struct.unpack(f"<{19*n+2*nt}I",msg[8:])
    query = list(zip(data[19*n::2],data[19*n+1::2],strict=True))
    if any(not (1<=a<=4095 and 1<=b<=257) for a,b in query):
        return invalid
    costs = []
    for j in range(19):
        y = data[n*j:n*j+n]
        v = 0
        for num,den in zip(y,data[:n],strict=True):
            if not 0<num<den*8:
                return invalid
            v += num*U//den
        costs.append(v)
    pick = costs.index(min(costs))
    return 0,struct.pack("<BI",pick,min(costs))+bytes(w.decide(GRID[pick],a,b) for a,b in query)


def certified(rows,pick):
    # Every sum lies in a half-open interval of width len(rows) in Q24 units.
    values = column(rows)
    for j,value in enumerate(values):
        if j==pick:
            continue
        if all(r[j]==r[pick] for r in rows):
            if j<pick:
                return False
        elif value-values[pick]<len(rows):
            return False
    return True


def exact(rows):
    values = [sum(Q(r[j],r[0]) for r in rows) for j in range(19)]
    return values.index(min(values))


def live(rows,tasks,kernel,records,counters):
    packet = frame(rows,tasks)
    cap = len(tasks)+5
    rc,reply = kernel.call(packet,cap)
    check(rc==0 and (rc,reply)==integer(packet,cap))
    idx,total = struct.unpack("<BI",reply[:5])
    choice = exact(rows)
    safe = certified(rows,idx)
    counters["frames"] += 1
    counters["rows"] += len(rows)
    counters["queries"] += len(tasks)
    counters["exact_difference"] += int(idx!=choice)
    counters["ambiguous"] += int(not safe)
    check(not safe or idx==choice)
    records.append((packet,cap,reply))
    if safe:
        return GRID[idx],reply[5:]
    return GRID[choice],bytes(w.decide(GRID[choice],n,d) for n,d in tasks)


def protocol(kernel):
    cases = []
    normal = [400]*19
    test = [(1,257),(257,257),(4095,1)]
    good = frame([normal],test)
    for example,n in ((good,7),(good,9),(good[:-1],8),(good+b"!",8),(b"",5),
                      (frame([normal]*25,[]),5),(frame([],[(1,1)]*577),582)):
        cases.append((example,n,1))
    for data in ([0]+normal[1:],normal[:-1]+[0],normal[:-1]+[3200]):
        cases.append((frame([normal,data],test),8,2))
    for task in ((0,1),(1,0),(4096,1),(1,258)):
        cases.append((frame([normal],test+[task]),9,2))
    for i in range(19):
        row = [2**31]*19
        if i:
            row[i] -= 2**28
        tasks = [(1,1),(1,257),(4095,1),(4095,257)]
        for d in (1,13,64,121,257):
            c = (d*GRID[i])//16
            tasks.extend((n,d) for n in (c-1,c,c+1) if 1<=n<=4095)
        msg = frame([row]*24,tasks)
        cases.append((msg,len(tasks)+5,0))
        check(integer(msg,len(tasks)+5)[1][0]==i)
    for data in ([],[normal],[[2**32-1]*19]*24,[[2**29]+[2**32-1]*18]*24):
        cases.append((frame(data,[(1,1)]*576),581,0))
    for msg,cap,expected in cases:
        check(kernel.call(msg,cap)==integer(msg,cap) and integer(msg,cap)[0]==expected)
    # A one-unit advantage disappears on truncation. A nonempty query changes route.
    row = [100000000,99999999,99999998]+[100000000]*16
    query = [(15,16)]
    records = []
    counters = Counter()
    q,answer = live([row],query,kernel,records,counters)
    check(records[0][2][0]==1 and records[0][2][-1]==1 and q==14 and answer==bytes([0]))
    return dict(shapes=7,values=7,valid=len(cases)-14,tie=dict(counters))


def training(plan,kernel,records,counters):
    complete = []
    for host in plan["records"]:
        costs = [[0]*19 for _ in range(6)]
        for event in host["teacher"]["receipt"]["log"]:
            ids,timing,prediction,_ = event
            q,a = live([r for r in costs if r[0]],[(ids[3],ids[4])],kernel,records,counters)
            check([q,a[0]]==prediction)
            w.update(costs,event)
        check(costs==host["teacher"]["receipt"]["cost"])
        complete.append(costs)
        q,_ = live(costs,[],kernel,records,counters)
        check(q==host["metrics"]["prior"])
    pooled,q0 = live(sum(complete,[]),[],kernel,records,counters)
    check(all(p[2]==pooled for p in plan["graph"]["paths"]) and not q0)
    cv_scores = []
    for peers in df.MATCHINGS:
        overall = Q(0)
        for hold in range(6):
            for i,j in enumerate(peers):
                if i>j:
                    continue
                rows = [complete[k][f] for k in (i,j) for f in range(6) if f!=hold]
                rule,_ = live(rows,[],kernel,records,counters)
                for k in (i,j):
                    amounts = complete[k][hold]
                    overall += Q(amounts[GRID.index(rule)],amounts[0])
        cv_scores.append(str(overall))
    check(cv_scores==plan["graph"]["totals"])
    return complete


def use(site,records,thresholds,host,counters,params,log):
    stream = [r for r in records if r[0][2]>0]
    jobs = list(w.frames(stream,range(1,9)))
    tasks = [(x.shape[0],x.shape[1]) for _,x,y,meta in jobs]
    q,choices = live(params,tasks,host,log,counters)
    check(q==thresholds[0])
    proofs = []
    total = [0,0]
    for (_,x,y,meta),dual in zip(jobs,choices,strict=True):
        a,b = process_time_ns(),perf_counter_ns()
        values = w.solve(x,y,dual)
        total[0] += process_time_ns()-a
        total[1] += perf_counter_ns()-b
        proofs.append(w.validate(x,y,meta,values))
    check([int(w.decide(q,n,d)) for n,d in tasks]==list(choices))
    return dict(site=site,choice=q,n=len(jobs),dual=sum(choices),head=key(proofs)),total


def clocks(kernel,log):
    expected = [(0,v) for m,k,v in log]
    saved = []
    for order in ("HN","NH","NH","HN","NH","HN","HN","NH"):
        items = {}
        for method in order:
            run = kernel.call if method=="H" else integer
            a,b = process_time_ns(),perf_counter_ns()
            actual = [run(packet,cap) for packet,cap,_ in log]
            items[method] = [process_time_ns()-a,perf_counter_ns()-b]
            check(actual==expected)
            del actual
        saved.append(items)
    return saved


def run(root,compiler,tape_path,measure=False):
    plan = json.loads((HERE/"dispatch_lock.json").read_bytes())
    expected = json.loads((HERE/"dispatch_score.json").read_bytes())
    tape = relay.st.read(tape_path)
    check(relay.st.identify(tape)==json.loads((HERE/"symbol_receipt.json").read_bytes())["public"])
    with TemporaryDirectory() as output:
        a,b = process_time_ns(),perf_counter_ns()
        kernel,build = compile_head(root,compiler,Path(output),95,
                                    generator=lambda _: (HERE/"dispatch_pick.hia").read_bytes())
        compilation = [process_time_ns()-a,perf_counter_ns()-b]
        tests = protocol(kernel)
        counters = Counter()
        log = []
        data = training(plan,kernel,log,counters)
        operators = []
        sums = []
        for i,j in enumerate(plan["graph"]["peers"]):
            batches = relay.batches(tape,i)
            params = data[i]+data[j]
            info,duration = use(i,batches,plan["graph"]["paths"][i],kernel,counters,params,log)
            record = expected["devices"][i]
            check(record["head"]==info["head"] and info["dual"]==record["rows"][0]["dual"])
            operators.append(info)
            sums.append(duration)
        result = dict(compile=build,tests=tests,counters=dict(counters),deployed=operators,
                      production=False)
        if measure:
            result.update(compilation=compilation,control=clocks(kernel,log),solve=sums)
        return result


if __name__=="__main__":
    print(w.wire(run(*map(Path,sys.argv[1:4]),measure="--time" in sys.argv[4:])).decode("ascii"))
