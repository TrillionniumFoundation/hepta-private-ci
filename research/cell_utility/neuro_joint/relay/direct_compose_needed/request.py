"""Exact demand-driven state disclosure on three synchronized synthetic slots."""
from collections import Counter
from itertools import combinations
from struct import unpack
from ..direct_repeated.study import check
from ..direct_compose_exit.force import PARTITIONS,PAIRS,STATE

MODES = ("direct","attached","separate")


def alternatives(meta,lengths,states):
    cases = set()
    for labels in PARTITIONS:
        status = []
        for a,b in PAIRS:
            if a not in meta or b not in meta:
                status.append(-1)
                continue
            rows,other = meta[a][1],meta[b][1]
            equal = labels[a]==labels[b]
            if equal and rows!=other or not equal and rows==other==0:
                break
            if a in lengths and b in lengths and equal and lengths[a]!=lengths[b]:
                break
            if a in states and b in states and equal!=(states[a]==states[b]):
                break
            status.append(int(equal))
        else:
            cases.add(tuple(status))
    check(bool(cases),"inconsistent state information")
    return tuple(sorted(cases))


def distinguish(options,order):
    """Use any informative pair with minimum worst additional query count."""
    outcomes = {}
    for a,b in combinations(order,2):
        idx = PAIRS.index(tuple(sorted((a,b))))
        labels = {status[idx] for status in options}
        if labels!={0,1}:
            continue
        extra = any(len({v for status,v in options.items() if status[idx]==bit})>1 for bit in labels)
        outcomes[a,b] = 2+int(extra)
    check(outcomes,"no informative pair")
    return min(outcomes,key=outcomes.get)


def resolve(ctrl,rule,mode,meta,lengths,states,query,cost):
    check(rule in STATE and mode in MODES,"state protocol")
    while True:
        options = {s:ctrl.forced(rule,meta,s) for s in alternatives(meta,lengths,states)}
        actions = set(options.values())
        if len(actions)==1:
            return actions.pop()
        indices = []
        for j,(a,b) in enumerate(PAIRS):
            if {s[j] for s in options}=={0,1}:
                indices.extend((a,b))
        pending = [k for k in ctrl.order if k in indices]
        if mode=="separate":
            needed = [k for k in pending if k not in lengths]
            if needed:
                for k in needed:
                    lengths[k], = unpack(">I",query(k,"length"))
                cost["length_queries"] += len(needed)
                cost["length_bytes"] += 4*len(needed)
                cost["length_rounds"] += 1
                continue
        if states:
            need = [k for k in pending if k not in states]
        else:
            need = list(distinguish(options,ctrl.order))
        check(0<len(need)<=2,"query progress")
        for k in need:
            check(k in meta and k not in states,"activation")
            if k in lengths:
                data = query(k,"raw")
            else:
                packet = query(k,"framed")
                lengths[k], = unpack(">I",packet[:4])
                data = packet[4:]
                cost["length_bytes"] += 4
            check(len(data)==lengths[k],"length response")
            states[k] = data
            cost["delta"] += len(data)
            cost["state_queries"] += 1
        cost["state_rounds"] += 1


def dispatch(ctrl,rule,mode,ordering,query):
    meta,lengths,states = {},{},{}
    count = Counter()
    i = ordering[0]
    for depth in range(3):
        check(i not in meta,"activation")
        payload = query(i,"attached" if mode=="attached" else "meta")
        meta[i] = unpack(">BBB",payload[:3])
        if mode=="attached" and meta[i][1]:
            lengths[i], = unpack(">I",payload[3:])
            count["length_bytes"] += 4
        else:
            check(len(payload)==3,"metadata")
        count["dispatch"] += 1
        count["metadata"] += 3
        count["writes"] += meta[i][0]
        action = resolve(ctrl,rule,mode,meta,lengths,states,query,count)
        if action is not None:
            check(action in meta,"unknown winner")
            count["replies"] += depth+1
            count["rounds"] += count["dispatch"]+count["length_rounds"]+count["state_rounds"]
            count["bytes"] += sum(count[k] for k in ("dispatch","metadata","replies","length_bytes",
                                                    "length_queries","state_queries","delta"))
            return tuple(meta),action,count
        if depth==0:
            i = ordering[1](meta[i])
        elif depth==1:
            i = 3-sum(meta)
    raise ValueError("no terminal action")
