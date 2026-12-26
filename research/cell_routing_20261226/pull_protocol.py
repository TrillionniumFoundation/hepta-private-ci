"""Contact scheduling and logical traffic with a separate account for control frames."""
from base64 import b64decode
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from peer_agent import canonical,require
from peer_protocol import HERE,SOURCE,assignments,contacts,frame,DIST,WIDTHS

NEW = "7965e0ffab28bf0546517fa6e65fc9a511bfad71bfe9df46672cdc720dd70702"
RULES = ("push","cached","ask","lag","early","directory","code","askcode")
MEASURES = ("success","questions","writes","calls","data","asks","ack","registry","bootstrap",
            "bytes","requests","packets","offered","received","fresh","duplicate","expired",
            "windows","stages","complete","long")
FIELDS = (*MEASURES,"round","history")


def source(fresh):
    p,h = ("pull_data.json",NEW) if fresh else ("peer_data.json",SOURCE)
    b = (HERE/p).read_bytes()
    require(sha256(b).hexdigest()==h,"table")
    data = json.loads(b)["rows"]
    raw = zlib.decompress(b64decode(data["packed"],validate=True))
    require(len(raw)==38*4096 and sha256(raw).hexdigest()==data["digest"],"projection")
    return raw,data["final"]


def maximum(owned):
    # For two directions only. Match opposite corners first, then neighboring corners.
    n = len(owned)
    require(n%2==0 and all(v in range(4) for v in owned),"square")
    groups = [[i for i,w in enumerate(owned) if w==m][::-1] for m in range(4)]
    result = []
    for a,b in ((0,3),(1,2),(0,1),(0,2),(1,3),(2,3)):
        while groups[a] and groups[b]:
            result.append((groups[a].pop(),groups[b].pop()))
    for group in groups:
        while group:
            result.append((group.pop(),group.pop()))
    ones = [sum(bool(w&k) for w in owned) for k in (1,2)]
    upper = sum(min(v,n-v) for v in ones)
    require(sum((owned[i]^owned[j]).bit_count() for i,j in result)==upper,"one round optimum")
    return result


def plan(rule,t,pre,post,cache,book,stats):
    n = len(pre)
    if n==1 or (rule=="directory" and book["stop"]):
        return []
    short = rule in ("code","askcode")
    wants = rule in ("ask","early","lag","askcode")
    if rule=="directory":
        pairs = maximum(post)
        stats["registry"] += n*(25+28)
        book["stop"] = min(post)==3
        stats["stages"] += 3
    else:
        pairs = [(a,b) for a,b,_ in contacts("cube",0,n,t)]
        stats["stages"] += 2 if wants else 1
    stats["windows"] += 1
    out = []
    for i,j in pairs:
        for a,b in ((i,j),(j,i)):
            if wants:
                missing = 3^(pre[b] if rule=="early" else post[b])
                if missing:
                    stats["requests"] += 1
                    stats["asks"] += 25
                bits = post[a]&missing
            elif rule=="directory":
                bits = post[a]&~post[b]
            elif rule=="push":
                bits = post[a]
            else:
                bits = post[a]&~cache[a][b]
            if bits:
                out.append((a,b,bits))
                stats["offered"] += bits.bit_count()
                stats["packets"] += 1
                stats["data"] += 24+(1 if short else 16*bits.bit_count())
    return out


def arrive(messages,owned,cache,stats):
    for i,j,bits in messages:
        stats["ack"] += 8
        stats["received"] += bits.bit_count()
        stats["fresh"] += (bits&~owned[j]).bit_count()
        stats["duplicate"] += (bits&owned[j]).bit_count()
        cache[i][j] |= bits
        cache[j][i] |= bits
        owned[j] |= bits


def experiment(world,mode,g,n,rule):
    require(rule in RULES,"rule")
    raw,held = world
    idx = [(g+i)%3 for i in range(n)]
    assigned = assignments(raw,mode,g,n)
    stats = Counter()
    if rule in ("code","askcode") and n>1:
        stats["bootstrap"] = 64*n
        stats["stages"] += 1
    x = [0]*n
    memory = [[0]*n for _ in range(n)]
    book = {"stop":False}
    later = []
    digest = sha256()
    saturated = None
    for t,batch in enumerate(assigned):
        pre = list(x)
        events = []
        for i,k in enumerate(batch):
            row = frame(raw,k,idx[i])
            m = x[i]*3
            tag,c,w = row[m:m+3]
            events.append([k,x[i],tag&1,tag>>1,c,w])
            stats["success"] += tag&1
            stats["questions"] += int(tag>1)
            stats["calls"] += c
            stats["writes"] += w
            require(not x[i]&(tag>>1),"novel question")
            x[i] |= tag>>1
        out = plan(rule,t,pre,x,memory,book,stats)
        if rule=="lag":
            # Reserve the response using this round's snapshot. No late knowledge reuse.
            arrive(later,x,memory,stats)
            later = out
        else:
            arrive(out,x,memory,stats)
        if min(x)==3 and saturated is None:
            saturated = t+1
        digest.update(canonical([events,x]))
    # Charge the last response and acknowledgement but do not update the terminal model.
    stats["expired"] = sum(bits.bit_count() for _,_,bits in later)
    stats["ack"] += 8*len(later)
    stats["complete"] = x.count(3)
    stats["long"] = sum(held[4*j+k][2] for j,k in zip(idx,x))
    stats["bytes"] = sum(stats[k] for k in ("data","asks","ack","registry","bootstrap"))
    require(stats["ack"]==8*stats["packets"],"receipts")
    require(stats["fresh"]+stats["questions"]==sum(m.bit_count() for m in x),"balance")
    require(stats["fresh"]+stats["duplicate"]==stats["received"]==stats["offered"]-stats["expired"],"messages")
    return [*[stats[k] for k in MEASURES],saturated,digest.hexdigest()]

def run(fresh,mode):
    require(mode in DIST,"placement")
    world = source(fresh)
    traces = {}
    prior = None if fresh else json.loads((HERE/("peer_"+mode+".json")).read_bytes())["runs"]
    for n in WIDTHS:
        for rule in RULES:
            key = str(n)+"_"+rule
            lines = [experiment(world,mode,g,n,rule) for g in range(8)]
            traces[key] = lines
            for g,v in enumerate(lines):
                if rule in ("cached","push") and prior:
                    p = prior[f"{mode}_{n}_"+("cube" if rule=="push" else rule)][g]
                    require([v[0],v[1],v[3],v[2],v[9],v[-1]]==p[:4]+[p[12],p[-1]],"previous")
                if rule not in ("directory","lag"):
                    require(v[-1]==traces[str(n)+"_push"][g][-1],"same states")
                if rule in ("directory","ask","askcode"):
                    require(v[15]==0,"duplicate in informed delivery")
    return dict(fields=list(FIELDS),runs=traces)


def summarize(result):
    stats = {}
    for key,rows in result["runs"].items():
        stats[key] = {k:sum(v[j] for v in rows) for j,k in enumerate(MEASURES)}
        stats[key]["censored"] = sum(v[-2] is None for v in rows)
    return stats


if __name__=="__main__":
    target = Path(sys.argv[1])
    target.mkdir(mode=0o700)
    totals = {}
    for fresh in (False,True):
        for mode in DIST:
            key = ("new" if fresh else "old")+"_"+mode
            obj = run(fresh,mode)
            (target/("pull_"+key+".json")).write_bytes(canonical(obj)+b"\n")
            totals[key] = summarize(obj)
    print(canonical(totals).decode())
