"""Three ways to assemble the exact deltas for the locked desk service."""
from pathlib import Path
import json
import statistics
import sys
import time
from .desk_node import encode, HUB, facts
from .desk_online import priorities, action, shuffled, update, ORDERS
from .desk_proposals import build
from .wide_archive import digest
from .wide_peer import need

HERE = Path(__file__).resolve().parent
N = 8
EMPTY = (b"",)*N


def targeted(t,full,delta):
    if not full:
        return EMPTY
    common = bytes(v for p in sorted(full) for v in p)
    return tuple(common if not own else bytes(v for p in sorted(full-own) for v in p)
                 for own in delta)


def process(rows,mode):
    states = [[0]*60 for _ in range(N if mode==0 else 1)]
    out = []
    for t,delta in enumerate(rows):
        full = set().union(*delta)
        if mode==2:
            out.append(targeted(t,full,delta))
        else:
            out.append(tuple(encode(t,HUB,i,full-own)[16:] for i,own in enumerate(delta)))
        for state in states:
            update(state,full)
    return states,out


def reconstruct(table,paths,o,model):
    ranks = priorities(table,model)
    ids = shuffled(o,len(paths))
    state,rows,log = [0]*60,[],[]
    for start in range(0,len(ids),N):
        row = []
        for idx in ids[start:start+N]:
            seq,own = [],set()
            used = 0
            for x,goal in paths[idx][1]:
                a = action(ranks[x],state[x],used)
                seq.append(a)
                ok = a==goal
                v = a+5*int(ok)
                if not (state[x]>>v)&1:
                    own.add((x,v))
                if not ok or a==4:
                    break
                used |= 1<<a
            log.append([idx,seq,int(ok)])
            row.append(own)
        rows.append(row)
        update(state,set().union(*row))
    return rows,state,digest(log)


def validate(rows,state,expected,result):
    states,output = result
    need(len(output)==len(rows) and states and all(s==state for s in states),"mirrors")
    size = 0
    for row,out in zip(rows,output):
        need(len(out)==N and len(row)==N,"peers")
        full = set().union(*row)
        for own,b in zip(row,out):
            need(facts(b)==full-own,"residual")
            size += len(b)
    need(size==expected,"wire")


def trial(rows,state,expected):
    for i in range(3):
        validate(rows,state,expected,process(rows,i))
    result = [[],[],[]]
    for r in range(9):
        for j in range(3):
            i = (j+r)%3
            start = time.perf_counter_ns()
            cpu = time.process_time_ns()
            res = process(rows,i)
            used = time.process_time_ns()-cpu
            elapsed = time.perf_counter_ns()-start
            result[i].append([used,elapsed])
            validate(rows,state,expected,res)
            del res
    return result


def run(args):
    table,paths,lock = build(args)
    need(lock==json.loads((HERE/"desk_proposals.json").read_bytes()),"sources")
    base = json.loads((HERE/"desk_pipe.json").read_bytes())
    old = json.loads((HERE/"desk_online.json").read_bytes())
    out = {}
    for o in ORDERS:
        for model in ("five","bp_m"):
            k = str(o)+"."+model+".2"
            ref = base[k]
            rows,state,trace = reconstruct(table,paths,o,model)
            need(len(rows)==576 and trace==ref["trace"]==old[str(o)]["8.1."+model]["trace"],"policy")
            byte_count = ref["traffic"]["feedback"][1]
            raw = trial(rows,state,byte_count)
            medians = [[statistics.median(a) for a in zip(*arm)] for arm in raw]
            out[k] = dict(trace=trace,bytes=byte_count,nonempty=sum(any(r) for r in rows),
                          parent_ns=ref["host_cpu"],active_ns=ref["active"],median_ns=medians,raw_ns=raw)
    return out


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1:]),sort_keys=True,separators=(",",":")))
