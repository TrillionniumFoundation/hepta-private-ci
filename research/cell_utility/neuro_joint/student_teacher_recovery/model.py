"""A single 32-board restart. Condition on the whole prefix at every decision."""
from fractions import Fraction as Q

from ..student_teacher_lag import model as prior

a,f,t,margin=prior.a,prior.f,prior.t,prior.margin
check,G,D,Q0=prior.check,prior.G,prior.D,prior.Q0
ZERO,ONE=[0,0],[G,G]
NAMES=prior.NAMES
REJECTED,RETIRED="unopened","retired"
MODES=(REJECTED,RETIRED)
OFFSETS=(0,16,32,48,64,80,96,128,160,192,256,384,512)
TARGETS=(0,8*G,128*G//10,16*G,20*G,24*G)
PRIMARY=TARGETS[2]
CAP=477
FIELDS=("pilot","verify","extra","wait","opening","active","sent")


def complement(p):
    check(0<=p[0]<=p[1] and p[0]<=G)
    return [max(0,G-p[1]),G-p[0]]


def union(first,second):
    # r2 must hold after every unsuccessful first history. Maxima are reachable
    # under rectangular mixtures and fresh conditional replacement allowances.
    return complement(f.product(complement(first),complement(second)))


def risk(first,second,mode):
    check(mode in MODES)
    any_open=union(first,second)
    again=mode==RETIRED
    return dict(any=any_open,both_upper=f.product(first,second)[1] if again else 0,
                count_upper=first[1]+second[1] if again else any_open[1])


def lifetime(test,bin_id):
    """Bin zero denotes the mutually exclusive policy. The others reserve extra risk."""
    check(0<=bin_id<=5)
    bound=Q(bin_id,100)
    def duration(cap,n):
        return tuple(x+1 for x in test(cap,n-4))
    second=duration(CAP,32)
    check(second[1]<=8)
    def test_width(cap):
        first=duration(cap,64)
        if not bin_id:
            return tuple(max(x,y) for x,y in zip(first,second))
        return tuple(max(y,x+bound*y) for x,y in zip(first,second))
    original=test_width(CAP)
    width=CAP
    if original[1]>8:
        left,right=0,CAP
        while right-left>1:
            middle=(right+left)//2
            if test_width(middle)[1]<=8:
                left=middle
            else:
                right=middle
        width=left
    check(width>0 and test_width(width)[1]<=8)
    neighbor=test_width(width+1)
    check(neighbor[0]>8)
    return dict(bin=bin_id,cap=width,first=f.span(duration(width,64)),second=f.span(second),
                sufficient=f.span(test_width(width)),neighbor=f.span(neighbor),unchanged=f.span(original))


def altered(source,offset):
    check(offset in OFFSETS and len(source)>=9)
    changed=[]
    for kind,s,lo,hi in source[:9]:
        check(kind==a.WINDOW and lo==s-256 and hi==s+160)
        changed.append([kind,s+offset,lo+offset,hi+offset])
    return changed


def arrivals(first,stats):
    """The two outcomes of verification are mutually exclusive."""
    m=len(stats)
    check(1<=m<=9)
    hit,fee=first
    start=[ZERO]*(m+3)
    verify=extra=ZERO
    for tick,(yes,ask,late) in enumerate(stats,1):
        current=hit[tick-1]
        verify=f.add(verify,current)
        extra=f.add(extra,f.product(current,ask))
        start[tick+1]=f.add(start[tick+1],f.product(current,yes))
        start[tick+2]=f.add(start[tick+2],f.product(current,late))
    total=a.add(*start)
    return dict(pilot=fee[m-1],verify=verify,extra=extra,opening=total,times=start)


def branches(start,stay,n):
    """L[h+1]-L[h] = P(T>h). Last queued action falls at p+T+1."""
    check(n in (32,64) and len(stay)>=62)
    active=ongoing=ZERO
    for paid,prob in enumerate(start["times"][2:],2):
        h=32-paid-1
        check(h>=1)
        continuing=[max(0,stay[h+1][0]-stay[h][1]),min(G,stay[h+1][1]-stay[h][0])]
        ongoing=f.add(ongoing,f.product(prob,continuing))
        active=f.add(active,f.product(prob,stay[n-paid-1]))
    waiting=start["opening"]
    charge=a.add(start["pilot"],start["verify"],start["extra"],waiting,active)
    entry=dict(unopened=complement(waiting),retired=complement(ongoing))
    bill=dict(active=active,wait=waiting,sent=charge,**{k:v for k,v in start.items() if k!="times"})
    return dict(bill=bill,entry=entry)


def combine(first,second,mode):
    p=first["entry"][mode]
    empty=first["entry"][REJECTED]
    early_stop=ZERO if mode==REJECTED else [max(0,p[0]-empty[1]),min(G,p[1]-empty[0])]
    both=f.product(early_stop,second["opening"])
    extra={k:f.product(p,second[k]) for k in FIELDS}
    total={k:f.add(first["bill"][k],v) for k,v in extra.items()}
    return dict(**total,eligible=p,both=both,added=extra,first=first["bill"])


def trade(first,second,mode):
    lines={name:combine(first[name],second[name]["bill"],mode) for name in NAMES}
    added={bad+"_to_"+good:f.product(lines[bad]["eligible"],second[good]["bill"]["active"])
           for bad in NAMES[2:] for good in NAMES[:2]}
    minimum=[min(data[side] for data in added.values()) for side in (0,1)]
    return dict(laws=lines,resource=f.resource(lines),additional=added,minimum=minimum)


def priority(item,opportunity=False):
    x=item["resource"][0]
    y=item["minimum"][0]
    return ((y,x) if opportunity else (x,y))+(item["laws"]["one"]["active"][0],-item["m1"],-item["m2"],
                                                -item["h1"],-item["h2"],int(item["mode"]==REJECTED))
