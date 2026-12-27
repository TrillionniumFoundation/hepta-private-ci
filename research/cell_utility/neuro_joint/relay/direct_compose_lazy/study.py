"""Rebuild all original requests with three senders and a separate receiver."""
from collections import Counter
from .lazy import Lazy,occupancy
from ..direct_repeated.study import check
from ..direct_compose_patch.codec import Index,packet,expand,handshake
from ..direct_compose_exit.force import Controller
from ..direct_compose_exit.schedule import cohort
from ..direct_compose_needed.replay import ordering,provider
from ..direct_compose_needed.request import dispatch

KINDS = ("raw","zlib","eager","lazy","lru32","uncached")


def queries(archive,d,engine,old,seals,control,reverse):
    groups = cohort(archive,d,engine,False,reverse)
    ctrl = Controller(old)
    rule = "state_normal"
    plan = seals["rules"][rule]["optimum"]
    order = ordering(plan,ctrl.order,"fixed")
    frames = []
    costs = Counter()
    for group in groups.values():
        ask = provider(group)
        def fetch(i,kind):
            value = ask(i,kind)
            if kind=="raw":
                frames.append((i,value))
            return value
        _,_,counts = dispatch(ctrl,rule,"attached",order,fetch)
        costs.update(counts)
    previous = control["rules"][rule]["previous"]
    check(costs==Counter(previous),"fixed observation path")
    return frames


def build(model,kind):
    if kind in ("raw","zlib"):
        return (None,)*4
    if kind=="eager":
        return tuple(Index.from_base(model) for _ in range(4))
    limit = dict(lazy=None,lru32=32,uncached=0)[kind]
    return tuple(Lazy(model,limit) for _ in range(4))


def one(indexes,frames,kind,reference=None):
    mode = kind if kind in ("raw","zlib") else "patch"
    packets = []
    for i,(sender,body) in enumerate(frames):
        buf = bytes(memoryview(packet(body,indexes[sender],mode)))
        if reference is not None:
            check(buf==reference[i],"changed bytes")
        value = expand(buf,indexes[3],mode,len(body))
        check(value==body,"round trip")
        packets.append(buf)
    return packets


def order_state(indexes):
    return tuple(tuple(index.cache) if isinstance(index,Lazy) else () for index in indexes)


def execute(model,frames,control,d):
    profile_id = 1 if d=='airline' else 2
    ref = one(build(model,"eager"),frames,"eager")
    out = dict(endpoints=[sum(i==j for i,_ in frames) for j in range(3)],requests=len(frames),modes={})
    for kind in KINDS:
        mode = kind if kind in ("raw","zlib") else "patch"
        expected = control["rules"]["state_normal"]["modes"][mode]
        base = build(model,kind)
        for has_db in (True,False):
            profile,setup = handshake((1,profile_id),(1,profile_id),has_db,mode)
            check(profile==(mode if has_db else "raw"),"fallback")
            check(handshake((1,profile_id),(2,profile_id),has_db,mode)[0] is None,"wrong release")
        row = out["modes"][kind] = dict(first_bytes=expected["first"],warm_bytes=expected["warm"],
                                        fallback=expected["raw_if_missing"],setup=3*setup)
        snapshots = []
        for step in range(3):
            encoded = one(base,frames,kind,None if kind in ("raw","zlib") else ref)
            check(sum(map(len,encoded))==expected["counts"]["payload"],"payload size")
            snapshots.append(order_state(base))
            if kind not in ("raw","zlib"):
                row[str(step+1)] = [occupancy(index) for index in base]
        check(snapshots[0]==snapshots[1]==snapshots[2],"unstable cache order")
        if kind in ("lazy","lru32","uncached"):
            for a,b,c in zip(row["1"],row["2"],row["3"],strict=True):
                for field in ("hits","misses"):
                    check(b[field]-a[field]==c[field]-b[field],"period counters")
    # An unlimited cache contains every distinct row after the first pass.
    unique = out["modes"]["lazy"]["1"]
    out["distinct_per_index"] = [v["records"] for v in unique]
    return out
