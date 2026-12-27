"""Fully metered one-byte preannouncements. Branches observe no timing choices."""
from bisect import bisect_right
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import check
from ..direct_poll_edge.series import hull,slopes,optimum,bounds,PRICES
from ..direct_poll_edge.bridge import summarize,placement,feed,frame


FIELDS = ("poll","return","both")
PROBES = (*PRICES,F(5))


def code(name,counts):
    p,r,s = counts
    both = frame("arrivals",p,r,s)[0]
    if name=="poll":
        return bytes([p])
    if name=="return":
        return bytes([r])
    check(name=="both","mask")
    return bytes([both])


def deterministic(panels,n):
    # Test agreement across the union, including permanent loss and the finite clock.
    lookup = {}
    conflicts = [set() for _ in range(n)]
    versions = [set() for _ in range(n)]
    sources = 0
    for series in panels:
        for w,tape in series:
            sources += 1
            counts,_ = summarize(tape,n)
            ops = [[] for i in range(n)]
            for op,options,obs in tape:
                ops[op[1]].append((op,obs))
            prefix = b""
            for j,x in enumerate(counts):
                prefix += code("both",x)
                record = tuple(ops[j])
                versions[j].add(prefix)
                check(lookup.setdefault(prefix,record)==record,"ambiguous prefix")
                conflicts[j].add((prefix,x[2]))
    check(all(len(a)==len(b) for a,b in zip(conflicts,versions,strict=True)),"reward determined")
    return dict(worlds=sources,distinct=len(lookup),per_position=[len(a) for a in versions],
                terminal=len(versions[-1]))


def capacity(a,b,weight):
    # Largest support-value difference per unit price, expressed in average bill units.
    if optimum(a,0)>optimum(b,0):
        return None
    knots = set(slopes(a)+slopes(b))
    if not knots:
        return F()
    return max(F(optimum(a,x)-optimum(b,x),weight*x) for x in knots)


def price(table,local,weight,supplement):
    rows = {}
    for extra in (1,7):
        for active in (True,False):
            origin = (0,0) if active else supplement
            result = bounds(table,local,weight*extra,origin)
            result["values"] = []
            for p in PROBES:
                net = F(optimum(table,p)-optimum(local,p)+origin[0]-p*origin[1],weight)-extra*p
                allowed = result["zero"] if not p else any(a<p<b for a,b in result["positive"])
                check(allowed==(net>0),"breakpoints")
                result["values"].append(net)
            rows[("live" if active else "start")+str(extra)] = result
    return rows


def projected(profiles,counts,target,field,slot,reverse):
    augmented = []
    seen = set()
    for (w,tape),x in zip(profiles,counts,strict=True):
        token = code(field,x[slot])
        seen.add(token)
        augmented.append((w,feed((token,),tape,target)))
    return hull(augmented[::-1] if reverse else augmented)[0],len(seen)


def run_side(paired,src,dst,delay,old,reverse=False):
    pos = placement(src,dst,delay)
    W = sum(w for w,a,b in paired)
    before = old["arms"][str(delay)]
    check(pos==before["delivery"] and W==old["measure"],"same tape clocks")
    counter = [summarize(a,len(src))[0] for w,a,b in paired]
    active = [(w,b) for w,a,b in paired]
    low = hull(active)[0]
    check(low==[tuple(v) for v in old["local"]] and root(counter)==old["source"]["sequence"],"same source")
    source = old["source"]
    supplement = F(source["gain"])*W,(F(source["wire"])+F(source["rounds"]))*W
    full = [tuple(v) for v in before["arrivals"]["hull"]]
    check(full==[tuple(v) for v in before["success"]["hull"]],"same complete optimum")
    maximum = capacity(full,low,W)
    output = dict(ceiling=maximum,all_prefix=price(full,low,W,supplement),slots={})
    for name in FIELDS:
        profiles,labels,cardinality = [],[],[]
        for j in range(len(src)):
            # The delivered messages are always a known prefix of the scheduled releases.
            target = [int(m>j) for m in pos]
            if full==low or not target[-1]:
                selected = low
                distinct = len({code(name,x[j]) for x in counter})
            else:
                selected,distinct = projected(active,counter,target,name,j,reverse)
            if j==0:
                check(distinct==1 and selected==low,"fixed first release")
            for p in [0,*slopes(selected),*slopes(full),*slopes(low)]:
                check(optimum(low,p)<=optimum(selected,p)<=optimum(full,p),"information order")
            if selected not in profiles:
                profiles.append(selected)
            labels.append(profiles.index(selected))
            cardinality.append(distinct)
        menu = []
        for h in profiles:
            menu.append(dict(hull=h,fee=price(h,low,W,supplement),ceiling=capacity(h,low,W)))
        output["slots"][name] = dict(by_release=labels,cardinality=cardinality,menu=menu)
    return output
