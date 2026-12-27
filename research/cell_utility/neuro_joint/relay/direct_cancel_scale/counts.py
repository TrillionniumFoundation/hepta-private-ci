"""Training experiments nest the owner partitions without adding a training key."""
from collections import Counter
from hashlib import sha256
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.task import account_split,digest
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_graph.replay import PANELS,allowed
from ..direct_cancel_graph.edges import summarize,merge,transfer


PREFIXES = (21,42,84,167,333)
CELLS = (1,2,4,8,16,32)
ORDERS = (0,1,2)
ARMS = ("local","ring","dense","central","copies")


def owner(u,n):
    return digest("match-cell-v1/"+u)[0]%n


def tag(order,size,n):
    return f"{order}/{size}/{n}"


def ordered(keys,seed):
    return sorted(keys,key=lambda u:(digest(f"cancel-scale-account-v1/{seed}/"+u),u))


def deliver(rows,stamp):
    # Binary-tree all-reduce and simultaneous ring as separately priced options.
    n = len(rows)
    check(n in CELLS,"n")
    ring = []
    totals = list(rows)
    traffic = Counter(ring=0,dense=0)
    for i in range(n):
        if n==1:
            ring.append(rows[i])
            continue
        prev,size = transfer(rows[(i-1)%n],stamp+i)
        ring.append(merge([prev,rows[i]]))
        traffic["ring"] += size
    for i in range(n-1,0,-1):
        j = (i-1)//2
        child,size = transfer(totals[i],stamp+n+i)
        totals[j] = merge([totals[j],child])
        traffic["dense"] += size
    for i in range(1,n):
        j = (i-1)//2
        totals[i],size = transfer(totals[j],stamp+2*n+i)
        traffic["dense"] += size
    target = merge(rows)
    check(all(t==target for t in totals),"reduced")
    check(traffic==dict(ring=46*n if n>1 else 0,dense=92*(n-1)),"wire")
    return ring,totals,traffic


def condition(records,name,seed,size,n,baseline):
    local = [{} for i in range(n)]
    seen = {}
    reads = 0
    for u,values in records:
        for x,v in values.items():
            if allowed(x,name):
                check(seen.setdefault(x,v)==v,"status")
                local[owner(u,n)][x] = v
                reads += 1
    multiplicity = Counter(x for bucket in local for x in bucket)
    ms = Counter(multiplicity.values())
    counts = list(map(summarize,local))
    central = summarize(seen)
    copies = {t:tuple(n*x for x in row) for t,row in central.items()}
    phase = ((seed*5+PREFIXES.index(size))*6+CELLS.index(n))*3+PANELS.index(name)
    ring,dense,bill = deliver(counts,phase*128)
    if size==333:
        check(encoded(central)==encoded(baseline["central"]),"pooled parity")
        if n==8:
            check(encoded(counts)==encoded(baseline["trained"]),"shard parity")
    check(sum(multiplicity.values())<=reads and len(multiplicity)==len(seen),"coverage")
    stats = dict(reads=reads,unique=len(seen),counted=sum(multiplicity.values()),
                 shared=len(seen)-ms[1],largest=max(multiplicity.values(),default=0),
                 multiplicities=[ms[k] for k in range(1,n+1)],
                 active=sum(bool(v) for v in local),largest_bucket=max(map(len,local)),
                 dense_max=max(max(z) for z in dense[0].values()),
                 replica_max=max(max(z) for z in copies.values()),wire=bill)
    models = [dict(local=counts[i],ring=ring[i],dense=dense[i],central=central,copies=copies)
              for i in range(n)]
    return stats,models,set(seen),multiplicity


def fit(fx,reverse,baseline):
    train,held = account_split(fx.accounts)
    check(len(train)==333 and len(held)==167 and not train&held,"split")
    archive = []
    for k,u in sample(fx,train,reverse):
        _,case,issue,values,y = inspect(fx,u,k)
        check(not issue,"training")
        archive.append((u,values))
    check(len(archive)==baseline["details"] and sum(len(v) for u,v in archive)==baseline["status"],
          "reads")
    ledgers,tables,training = {},{},{}
    commit = sha256()
    for seed in ORDERS:
        ranking = ordered(train,seed)
        prev_users = set()
        for size in PREFIXES:
            keep = set(ranking[:size])
            check(prev_users<keep,"inclusion")
            prev_users = keep
            records = [(u,v) for u,v in archive if u in keep]
            prior = {}
            for n in CELLS:
                run = tag(seed,size,n)
                stats = dict(details=len(records),accounts=size,active_accounts=len({u for u,v in records}))
                models = {}
                known = {}
                for name in PANELS:
                    ledger,models[name],known[name],mult = condition(records,name,seed,size,n,
                                                                     baseline["panels"][name])
                    if n>1:
                        check(all(mult[x]>=v for x,v in prior[name].items()),"nested partitions")
                    prior[name] = mult
                    stats[name] = ledger
                check(not known["0"]&known["1"] and known["0"]|known["1"]==known["full"],"panels")
                commit.update(encoded([run,models]))
                ledgers[run],tables[run] = stats,models
                if size==333:
                    for name in PANELS:
                        nums = {flight for flight,date in known[name]}
                        check(training.setdefault(name,nums)==nums,"endpoint")
                        check(ledgers[tag(0,333,n)]==stats,"common endpoint")
    return dict(commitment=commit.hexdigest(),cases=ledgers),tables,training