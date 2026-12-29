"""Check the optional runtime arm and the worker's paired per-marker CPU readings."""
from hashlib import sha256
from itertools import pairwise

ARMS = {"R":"two", "T":"current"}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def summarize(mode, logs, stages, report, collected, nonce):
    expect = ARMS[mode]
    readings = []
    for raw in logs:
        lines = raw.decode().splitlines()
        require([s for s in lines if s.startswith("EXECUTOR ")] == ["EXECUTOR "+expect],
                "executor")
        markers = [i for i,s in enumerate(lines) if s.startswith("ACCOUNT ")]
        points = [i for i,s in enumerate(lines) if s.startswith("CPUPOINT ")]
        require(len(points) == len(stages) == 39 and points == [i+1 for i in markers],
                "count or pairing")
        values = []
        for mark,i,j in zip(stages,markers,points,strict=True):
            require(lines[i].split()[1]==mark and len(lines[j].split())==3 and
                    lines[j].split()[1]==mark,"accounting order")
            value = int(lines[j].split()[2])
            require(value > 0 and (not values or value>=values[-1]),"worker clock")
            values.append(value)
        readings.append(values)
    for tag,pos in zip(("B","B2","C"),(18,23,32),strict=True):
        live = report["phases"][tag][0]
        require(stages[pos]==tag and stages[pos+1]=="label" and len(live)==len(readings),
                "barrier order")
        for row,x in zip(readings,live,strict=True):
            require(type(x) is int and row[pos]<=x<=row[pos+1],"CPU barrier")
    sums = [sum(row) for row in zip(*readings,strict=True)]
    segments = [b-a for a,b in pairwise([0]+sums)]
    joined = {k:sum(x for x,m in zip(segments,stages,strict=True) if m==k) for k in set(stages)}
    require(sum(joined.values())==sums[-1] and all(v>=0 for v in segments), "conservation")
    return dict(executor=expect, template_per_batch=True, marker_count=len(logs)*len(stages),
                segment_ns=segments, merged_parent_ns=joined,
                terminal_parent_ns=sums[-1], recovered_gap_ns=collected*1000-sums[-1],
                template_id=sha256(bytes.fromhex(nonce)).hexdigest(), qualification=False)
