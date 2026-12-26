"""Verify grouped question counts by an independent shortest path calculation."""
from collections import Counter,defaultdict
from itertools import product
from math import prod
from pathlib import Path
import json
import sys

from duty_verify import truth
from sense_prepare import HERE,check,digest


def forced(lo,hi,sequence):
    # For each true prefix, compute the furthest consistently necessary question.
    # The high endpoint is required to be strictly positive while undecided.
    frontier = []
    for k,(width,gain) in enumerate(sequence):
        check(lo<=0<hi and 0<=gain<=width,"early or invalid response")
        optimistic,pessimistic = lo,hi
        for j in range(k,len(sequence)):
            optimistic += sequence[j][0]
            pessimistic -= sequence[j][0]
            if optimistic>0 or pessimistic<=0:
                frontier.append(j+1)
                break
        lo += gain
        hi -= width-gain
    check((lo>0 or hi<=0) and len(frontier)==len(sequence),"completion")
    check(frontier==sorted(frontier),"nested stopping times")
    return frontier


def shortest(frontier):
    steps = [0]*(1+len(frontier))
    for i in reversed(range(len(frontier))):
        steps[i] = 1+min(steps[i+1:frontier[i]+1])
    edges = []
    start = 0
    while start<len(frontier):
        n = frontier[start]
        edges.append(n-start)
        start = n
    check(steps[0]==len(edges),"shortest")
    return edges


def tiny():
    # Complete response tree. Each response can occupy either endpoint or any interior integer.
    histories = nodes = 0
    for length in range(1,5):
        for widths in product(range(1,4),repeat=length):
            def walk(low,high,actual):
                nonlocal histories,nodes
                if low>0 or high<=0:
                    histories += 1
                    return len(actual)
                k = len(actual)
                children = [walk(low+s,high-widths[k]+s,actual+[s]) for s in range(widths[k]+1)]
                l,h = low,high
                for i in range(k,length):
                    h -= widths[i]
                    l += widths[i]
                    if l>0 or h<=0:
                        check(i+1==min(children),"possible completion time")
                        break
                nodes += 1
                return min(children)
            total = sum(widths)
            for start in range(-total+1,1):
                walk(start,start+total,[])
    return dict(states=nodes,histories=histories)


def policy(row,observations):
    q,u,t,v = row["path"]
    queries = defaultdict(list)
    for s,i,j in observations["asks"]:
        queries[s].append((i,j))
    selected = set()
    groups = []
    for s in (0,1,3,4):
        if (s==1 and q==0) or (s==4 and u==t):
            check(not queries[s],"unnecessary comparison")
            continue
        weights = {s:1} if s!=3 else dict(enumerate((7,4 if not q else 7,2+q,7)))
        den = prod(len(row["bounds"][i]) for i in weights)
        lo = hi = 0
        alternatives = {}
        for i,coef in weights.items():
            bucket = row["bounds"][i]
            factor = den//len(bucket)*coef
            for j,(a,b,c) in enumerate(bucket):
                if (i,j) in selected:
                    a = b = c
                if s==4 and t==0:
                    a,b,c = -b,-a,-c
                lo += factor*a
                hi += factor*b
                if b>a:
                    alternatives[i,j] = (factor*(b-a),factor*(c-a))
        order = sorted(alternatives,key=lambda key:(-alternatives[key][0],key))
        check(queries[s]==order[:len(queries[s])],"retained width order")
        frontier = forced(lo,hi,[alternatives[a] for a in queries[s]])
        groups.extend(shortest(frontier))
        selected.update(queries[s])
    return groups


def audit(folder,log):
    spec = json.loads((HERE/"duty_batch.json").read_bytes())
    evidence = json.loads((HERE/"duty_live.json").read_bytes())
    check(spec["original"]==evidence["results"]["width"]==digest(log),"unbatched")
    check(spec["source"]==digest(HERE/"duty_batch.py") and
          spec["scorer"]==digest(HERE/"duty_batch_score.py"),"program")
    feed = json.loads((HERE/"sharp_feed.json").read_bytes())
    check(feed["evaluation"]==digest(folder/"gold") and feed["proposals"]==digest(folder/"arms"),"packets")
    visible = json.loads((folder/"arms").read_bytes())
    labels = json.loads((folder/"gold").read_bytes())
    recorded = json.loads((HERE/"sharp_host_trace.json").read_bytes())["records"]
    records = json.loads(log.read_bytes())
    result = []
    for k,(path,history) in enumerate(zip(records,recorded,strict=True)):
        i,j = divmod(k,6)
        data = truth(visible[i],labels[i],feed["pairs"][j],history)
        check(data["path"]==path["path"],"decision")
        result.append(policy(data,path))
    check(len(result)==48 and result==spec["batches"],"shortest batches")
    dist = Counter(len(x) for x in result)
    return dict(code=digest(Path(__file__)),tiny=tiny(),histogram=dist,max_total=7+max(dist),
                supplemental=sum(map(len,result)),questions=sum(map(sum,result)),
                total=336+sum(map(len,result)),paths=len(result))


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
