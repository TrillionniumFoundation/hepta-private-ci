"""Compile a fixed finite-menu policy and compare every original-coordinate row."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import menu,device as d

check = menu.check
b = menu.b
packet = d.packet
HOME = Path(__file__).parent


def verify(table,policy,levels):
    # Every terminal encoding and every legal query-depth pair, independent
    # of whether this strategy chooses that history from the root.
    by_row = {}
    count = valid = 0
    universe = packet.universe(12,False)
    for rank in range(universe):
        word = rank.to_bytes(2,"big")
        evidence = packet.decode(word,12,False)
        born = sum(packet.cost(x) for x in evidence)
        masses = []
        for subset in b.MAPS:
            row = [x if i in subset else -x for i,x in enumerate(evidence)]
            masses.append(0 if -packet.PROOF in row else
                          3**sum(x for x in row if 0<x<packet.PROOF))
        if not sum(masses):
            try:
                d.current_prior(word)
            except ValueError:
                continue
            raise ValueError("impossible old evidence accepted")
        valid += 1
        key,map_back,_ = b.canonicalize(masses)
        prior = d.current_prior(word)
        combined = [x+y for x,y in zip(masses,masses[::-1],strict=True)]
        check(all(a*sum(combined)==z*sum(prior) for a,z in zip(prior,combined,strict=True)))
        by_row[key] = min(by_row.get(key,12),born)
        for depth in range(born,13):
            count += 1
            answer = d.request(table,evidence,depth)
            order = policy.get((depth,key))
            if not order:
                check(answer is None)
            else:
                expected = tuple(map_back[i] for i in order)
                check(answer==bytes([b.PERMS.index(expected)]))
    check([sorted(k for k,n in by_row.items() if n<=t) for t in range(13)]==levels)
    return dict(universe=universe,compatible=valid,legal_depth_checks=count)


def run():
    tick = process_time_ns(),perf_counter_ns()
    body = (HOME/"results.json").read_bytes()
    previous = json.loads(body)
    m = previous["first_certain"]
    name = "full" if m is None else str(m)
    levels = b.tree()
    _,policy = menu.tables(levels,m)
    pin = previous["cases"][name]["commands"]
    check(menu.digest(levels,policy)==pin)
    solved = process_time_ns(),perf_counter_ns()
    symbols = []
    for key in levels[-1]:
        symbols.append(next(depth for depth,layer in enumerate(levels) if key in layer))
        symbols.extend(d.POW.index(x) for x in key)
    commands = [d.ORDERS.index(policy[t,row]) if policy[t,row] else d.STOP
                for t,layer in enumerate(levels[:-1]) for row in layer]
    raw = b"HC1"+bytes([m or 0])+d.encode_fields(symbols,4)+d.encode_fields(commands,5)
    record = sha256(raw).hexdigest()
    arm,state = d.load(raw,record)
    check(arm==m and sha256(bytes(state.values())).hexdigest()==pin)
    compiled = process_time_ns(),perf_counter_ns()
    stats = verify(state,policy,levels)
    final = process_time_ns(),perf_counter_ns()
    times = {label:[x-y for x,y in zip(end,start,strict=True)] for label,start,end in (
        ("solve",tick,solved),("encode_and_load",solved,compiled),("all_states",compiled,final))}
    return dict(source=sha256(body).hexdigest(),size=len(raw),model=raw.hex(),
                sha256=record,capacity=m,commands=pin,**stats),times


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,timing = run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(timing,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
