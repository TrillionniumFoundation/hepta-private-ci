"""Round-synchronous teaching in a deterministic desk with exact private feedback."""
from collections import Counter
from random import Random
import json
from pathlib import Path
import sys
from .desk_proposals import build
from .wide_peer import need
from .wide_archive import digest

PROPOSE = ("local","joined","s","q","m")
MODES = ("five","one_vote","local","joined","s","q","m","bp_s","bp_q","bp_m",
         "blind","success","frozen")
ORDERS = ("forward","reverse",2601,2602,2603)
HERE = Path(__file__).resolve().parent


def ranking(p,mode):
    count = Counter(p)
    return tuple(sorted(range(5),key=lambda a:(
        -int(count[a]>0) if mode=="one_vote" else -count[a],
        p.index(a) if a in p else len(p),a)))


def priorities(table,mode):
    need(mode in MODES,"method")
    use = (mode,) if mode in table else () if mode=="blind" else PROPOSE
    return [ranking(tuple(table[s][x] for s in use),mode) for x in range(60)]


def action(order,known,used):
    # Bits 0..4 represent exclusions. Bits 5..9 are confirmed success.
    yes = known>>5
    need(0<=known<1024 and yes.bit_count()<=1 and not (known&yes),"inconsistent evidence")
    if yes:
        need(not yes&used,"repeated verified action")
        return yes.bit_length()-1
    for k in order:
        if not ((known|used)>>k&1):
            return k
    raise ValueError("no admissible action")


def update(state,pairs):
    for x,t in pairs:
        need(0<=x<60 and 0<=t<10,"record")
        z = state[x]|(1<<t)
        need((z>>5).bit_count()<=1 and (z&31)!=31 and not z&(z>>5),"contradiction")
        state[x] = z


def shuffled(order,n):
    ids = list(range(n))
    if order=="reverse":
        ids.reverse()
    elif order!="forward":
        Random(order).shuffle(ids)
    return ids


def traffic(outgoing,distinct):
    # A peer knows all of its own outgoing facts. The relay transmits
    # only residual facts. Each nonempty message pays sixteen bytes.
    if len(outgoing)==1 or not distinct:
        return 0,0
    sizes = [len(row) for row in outgoing]
    packets = sum((s>0)+(s<len(distinct)) for s in sizes)
    return packets,16*packets+2*len(distinct)*len(outgoing)


def simulate(proposals,paths,order,n,shared,mode):
    ranks = priorities(proposals,mode)
    ids = shuffled(order,len(paths))
    need(len(ids)==4608 and len(ids)%n==0,"batch")
    states = [[0]*60 for _ in range(n)]
    seen = [set() for _ in range(n)]
    units = [0]*n
    gain = [0]*n
    hits = calls = novel = repeat = total = frames = cost = held = cold = first_loss = 0
    streams = [[0,0] for _ in range(12)]
    styles = [[0,0] for _ in range(12)]
    archive = []
    # Use an explicit copy per peer so stale local state is detectable.
    for r in range(0,len(ids),n):
        notices = []
        unique = Counter()
        for i,idx in enumerate(ids[r:r+n]):
            f,path = paths[idx]
            used = count = 0
            announcements = set()
            played = []
            for x,target in path:
                prior = states[i][x]
                first = x not in seen[i]
                cold += not prior
                seen[i].add(x)
                novel += first
                a = action(ranks[x],prior,used)
                total += 1
                played.append(a)
                count += a!=4
                ok = a==target
                first_loss += first and not ok
                held += bool(prior>>5)
                if mode!="frozen" and (ok or mode!="success"):
                    t = a+5*int(ok)
                    if not (prior>>t)&1:
                        announcements.add((x,t))
                if not ok or a==4:
                    break
                used |= 1<<a
            hits += ok
            calls += count
            for bucket in (streams[(r+i)//384],styles[f]):
                bucket[0] += ok
                bucket[1] += count
            notices.append(announcements)
            unique.update(announcements)
            units[i] += len(announcements)
            archive.append([idx,played,int(ok)])
        if shared:
            repeat += sum(unique.values())-len(unique)
            q,b = traffic(notices,unique)
            frames += q
            cost += b
        for i,own in enumerate(notices):
            gain[i] += sum(unique[k]==1 for k in own) if shared else len(own)
            update(states[i],unique if shared else own)
        if shared:
            need(all(v==states[0] for v in states),"desync")
    if mode not in ("success","frozen"):
        need(len(paths)-hits<=min(len(paths),4*60*n),"mistake bound")
    need(total<=20736 and 0<=held<=total and first_loss<=novel,"events")
    return dict(hits=hits,calls=calls,net=100*hits-calls,cold=cold,first=novel,
                first_error=first_loss,confirmed=held,observed=total,announced=units,
                exclusive=gain,duplicate=repeat,packets=frames,bytes=cost,
                styles=styles,blocks=streams,trace=digest(archive))


def run(table,paths):
    results = {}
    for o in ORDERS:
        d = {}
        for n in (1,2,4,8,16,32):
            for shared in (0,1):
                for mode in MODES if n==8 and shared else ("five",):
                    tag = f"{n}.{shared}.{mode}"
                    d[tag] = simulate(table,paths,o,n,shared,mode)
        need(d["1.0.five"]==d["1.1.five"],"single")
        results[str(o)] = d
    return results


if __name__=="__main__":
    proposals,environment,stamp = build(sys.argv[1:])
    need(stamp==json.loads((HERE/"desk_proposals.json").read_bytes()),"prior")
    print(json.dumps(run(proposals,environment),sort_keys=True,separators=(",",":")))
