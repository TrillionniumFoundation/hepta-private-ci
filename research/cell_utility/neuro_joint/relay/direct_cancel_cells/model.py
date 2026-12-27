"""Three categories in the same order as their decision when B is false."""
from collections import Counter
from datetime import date
from fractions import Fraction as F
from struct import Struct,pack,unpack
from ..direct_cancel_read.task import digest,CLOCK,FLYING,VALID
from ..direct_repeated.study import check

LABELS = ("refer","decline","confirm")
POLICIES = ("calendar","global","period","date","date_global","global_date",
            "split","swap","half0","half1","cells")
DAY = CLOCK.date().isoformat()
PROFILES = {"global":0,"period":1,"date":2,"half0":3,"half1":4}
BRANCHES = {"date_global":("date","global"),"global_date":("global","date"),
            "split":("half0","half1"),"swap":("half1","half0"),"cells":("date","date")}


def category(v):
    check(v in VALID,"status")
    return 0 if v in FLYING else 2 if v=="cancelled" else 1


def key(day,profile):
    if profile=="global":
        return "0"
    if profile=="period":
        return str(1 if day<DAY else 2 if day==DAY else 3)
    return str(date.fromisoformat(day).toordinal())


def statistics(observed):
    table = {k:{} for k in PROFILES}
    sizes = Counter()
    for (flight,day),value in observed.items():
        split = digest("cancel-cell-v1/"+flight+"/"+day)[0]&1
        c = category(value)
        sizes["total"] += 1
        sizes["conditional"] += int(c!=0)
        sizes["half"+str(split)] += 1
        sizes["conditional"+str(split)] += int(c!=0)
        for profile in ("global","period","date","half"+str(split)):
            cells = table[profile].setdefault(key(day,profile),[0,0,0])
            cells[c] += 1
    return dict(counts=table,labels=sizes)


def branch(counts,kind):
    d,n,c = counts
    if kind==0:
        return d,n,c
    check(kind in (1,2),"branch")
    return (d,n+c) if kind==1 else (c,n)


def packet(profile,kind,counts):
    row = Struct(">IHHH" if kind==0 else ">IHH")
    table = counts[profile]
    body = bytearray(pack(">BBH",PROFILES[profile],kind,len(table)))
    for index,values in sorted(table.items()):
        body.extend(row.pack(int(index),*branch(values,kind)))
    return bytes(body)


def parse(profile,kind,body):
    fmt,k,n = unpack(">BBH",body[:4])
    check((fmt,k)==(PROFILES[profile],kind),"profile")
    row = Struct(">IHHH" if k==0 else ">IHH")
    check(len(body)==4+n*row.size,"length")
    table = {}
    for index,*values in row.iter_unpack(body[4:]):
        check(str(index) not in table,"duplicate")
        table[str(index)] = tuple(values)
    return table


def deploy(counts):
    tables,traffic = {},{}
    for name in POLICIES:
        specs = [] if name=="calendar" else (list(zip(BRANCHES[name],(1,2),strict=True))
                if name in BRANCHES else [(name,0)])
        live = []
        sizes = []
        for profile,kind in specs:
            body = packet(profile,kind,counts)
            tab = parse(profile,kind,body)
            check(tab=={k:branch(v,kind) for k,v in counts[profile].items()},"round trip")
            live.append((profile,tab))
            sizes.append(len(body))
        tables[name],traffic[name] = live,sizes
    return tables,traffic


def probabilities(day,live):
    if not live:
        return tuple(F(x) for x in ((1,0,0) if day<DAY else (0,1,0)))
    if len(live)==1:
        p,table = live[0]
        row = table.get(key(day,p),(0,0,0))
        return tuple(F(v+1,sum(row)+3) for v in row)
    (p,dep),(q,cancel) = live
    d,other = dep.get(key(day,p),(0,0))
    c,n = cancel.get(key(day,q),(0,0))
    a = F(d+1,d+other+3)
    b = F(c+1,c+n+2)
    return a,(1-a)*(1-b),(1-a)*b


def evaluate(base,unseen,queried,live):
    if queried in FLYING:
        return F(1),F(0),F(0)
    survive = F(1)
    clear = F(0 if base or queried=="cancelled" else 1)
    for day in unseen:
        d,n,c = probabilities(day,live)
        check(d+n+c==1 and min(d,n,c)>=0,"distribution")
        survive *= 1-d
        clear *= n
    return 1-survive,clear,survive-clear


def predict(base,unseen,queried,tables):
    outputs = {k:evaluate(base,unseen,queried,live) for k,live in tables.items()}
    check(outputs["cells"]==outputs["date"],"equivalence")
    check(all(min(v)>=0 and sum(v)==1 for v in outputs.values()),"normalization")
    return outputs


def classify(values):
    return LABELS[max(range(3),key=values.__getitem__)]


def loss(values,label):
    return sum((p-int(label==k))**2 for k,p in zip(LABELS,values,strict=True))
