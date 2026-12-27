"""Recompute every score from integer event counts and evaluate all sixteen subsets via HIA."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from four_input import mask,public
from four_sum import Four,Q,VIEWS,exercise
from four_worker import WINDOWS,validate
from native_life import packet
from open_decoder import body,require

BLOCKS = {"pre":(0,64),"test":(64,142),"withdraw":(142,220),"erased":(220,298)}


def trunc(num,den):
    return (-1 if num<0 else 1)*(abs(num)//den)


def one_head(values,labels,k):
    # Direct counts computed from the bit matrix, not the online state object.
    used = [i for i,label in enumerate(labels) if label]
    n = len(used)
    positive = [i for i in used if labels[i]>>k&1]
    p = len(positive)
    x = [sum((values[i]>>j)&1 for i in used) for j in range(64)]
    c = [sum((values[i]>>j)&1 for i in positive) for j in range(64)]
    w = [trunc(Q*(n*r-p*t),64*(n+8)**2) for r,t in zip(c,x,strict=True)]
    numerator = -sum(a*b for a,b in zip(w,x,strict=True))
    b = trunc(numerator,max(1,n))
    data = dict(n=n,y=p,x=x,xy=c)
    return w+[b],numerator,sha256(packet(data)).hexdigest()


def score(w,v):
    return w[-1]+sum(r for j,r in enumerate(w[:-1]) if v>>j&1)


def check_endpoints(frames,results):
    require(len(frames)==len(results)==4 and len({r["executable"] for r in results})==1,"peers")
    items,shards = public()
    for j,(p,r) in enumerate(zip(frames,results,strict=True)):
        validate(p)
        require(p["words"]==shards[j] and p["view"]==r["view"]==j,"projection")
        require(sha256(body(p)+b"\n").hexdigest()==r["input"],"input")
        require(p["train"]==frames[0]["train"] and set(p["train"])==set(r["panels"]),"panel")
    return [mask(v[2]) for v in items]


def replay(p,r,mode):
    words,labels = p["words"],p["train"][mode]
    panel = r["panels"][mode]
    require(len(panel["cells"])==4,"tools")
    scores,offsets,streams = [],[],[]
    logical = changes = 0
    for k,entry in enumerate(panel["cells"]):
        require(entry["tool"]==k,"tool order")
        raw = b64decode(entry["scores"],validate=True)
        actual = list(struct.unpack("<298i",raw))
        streams.append(sha256(raw).hexdigest())
        expect = []
        bias = []
        current = [0]*65
        active = []
        numerator = 0
        generation = 1
        hashes = {}
        for i,((a,b),meta) in enumerate(zip(WINDOWS,entry["panels"],strict=True),1):
            gen,head,receipt,trace,retained,length,changed = meta
            expect.extend(score(current,v) for v in words[a:b])
            bias.append([sum(v>0 for v in active),numerator,current[-1]])
            if i<=4:
                active = [s or q for s,q in labels[:16*i]]
            elif i==5:
                active = [q for _,q in labels]
            else:
                active = []
            new,num,h = one_head(words,active,k)
            generation += int(current!=new)
            require(retained==sum(v>0 for v in active) and h==receipt,"retention")
            require(gen==generation and changed==int(current!=new),"generation")
            require(hashes.setdefault(gen,head)==head and len(bytes.fromhex(trace))==32,"trace")
            logical += length
            changes += changed
            current,numerator = new,num
        require(expect==actual and not any(expect[-78:]),"native scores")
        scores.append(actual)
        offsets.append(bias)
    counts = [sum(a>0 for a,b in labels),sum(b>0 for a,b in labels),
              sum(bool(a or b) for a,b in labels),sum(bool(a and b) for a,b in labels)]
    audit = dict(input=r["input"],execution=panel["ns"],calls=len(scores)*len(scores[0]),
                 logs=logical,changes=changes,recoveries=4*len(WINDOWS),training=counts,
                 streams=streams,panels=sha256(packet(panel["cells"])).hexdigest())
    return scores,offsets,audit


def central(offsets):
    # Same quantized coefficient for each distinct vocabulary entry, truncate the bias once.
    diff = []
    for j,(a,b) in enumerate(WINDOWS):
        row = []
        for k in VIEWS:
            group = [offsets[i][k][j] for i in VIEWS]
            count = {x[0] for x in group}
            require(len(count)==1,"identical supervision")
            v = trunc(sum(x[1] for x in group),max(1,count.pop()))-sum(x[2] for x in group)
            require(abs(v)<=3,"bias rounding")
            row.append(v)
        diff.extend([row]*(b-a))
    return diff


def tally(expected,plans):
    require(len(expected)==len(plans),"length")
    return [len(plans),sum(a==b for a,b in zip(expected,plans)),
            sum(v.bit_count() for v in plans),
            sum(bool(b&~a) for a,b in zip(expected,plans)),
            sum(bool(a&~b) for a,b in zip(expected,plans)),
            sum(v==0 for v in plans)]


def scaling(expected,cells):
    total = [tally(expected,v) for v in cells]
    pairs = []
    for u in range(16):
        for j in VIEWS:
            if u>>j&1:
                continue
            next_ = u|1<<j
            v = cells[next_]
            add = sum(a!=b and c==b for a,b,c in zip(cells[u],expected,v,strict=True))
            drop = sum(a==b and c!=b for a,b,c in zip(cells[u],expected,v,strict=True))
            require(add-drop==total[next_][1]-total[u][1],"net")
            pairs.append([u,next_,add,drop])
    return dict(coverage=total,gains=pairs)


def assess(frames,results,mode,engine):
    labels = check_endpoints(frames,results)
    all_scores,bias,audits = zip(*(replay(p,r,mode) for p,r in zip(frames,results,strict=True)),strict=True)
    offsets = central(bias)
    summary,full = {},{}
    for block,(lo,hi) in BLOCKS.items():
        expected = labels[:64] if block=="pre" else labels[64:]
        plans = [[] for _ in range(16)]
        votes,whole = [],[]
        for k in range(lo,hi):
            rows = [[all_scores[i][j][k] for j in VIEWS] for i in VIEWS]
            totals = [sum(v) for v in zip(*rows,strict=True)]
            for u in range(16):
                code,values = engine.score(rows,u)
                require(values==[sum(v for i,v in enumerate(col) if u>>i&1)
                                 for col in zip(*rows,strict=True)],"sum")
                plans[u].append(code)
            votes.append(sum((sum(v>0 for v in col)>2)<<j for j,col in enumerate(zip(*rows,strict=True))))
            whole.append(sum((v+offsets[k][j]>0)<<j for j,v in enumerate(totals)))
        summary[block] = dict(**scaling(expected,plans),vote=tally(expected,votes),
                              joint=tally(expected,whole),
                              changed=sum(u!=v for u,v in zip(whole,plans[-1],strict=True)),
                              peak=max(abs(v) for row in offsets[lo:hi] for v in row))
        full[block] = plans[-1]
    require(not any(full["erased"]),"zero votes")
    return dict(domains=summary,audits=audits,choices=sha256(body(full)).hexdigest()),full


def summarize(frames,results,lib):
    engine = Four(lib)
    summaries,choices = {},{}
    for mode in sorted(frames[0]["train"]):
        summaries[mode],choices[mode] = assess(frames,results,mode,engine)
    if "script" in summaries:
        for j in VIEWS:
            views = results[j]["panels"]
            for k in VIEWS:
                values = {m:b64decode(views[m]["cells"][k]["scores"]) for m in views}
                require(values["script"][:142*4]==values["gold"][:142*4],"combine")
                require(values["script"][142*4:220*4]==values["single"][64*4:142*4],"fallback")
        require(choices["gold"]["test"]==choices["script"]["test"] and
                choices["single"]["test"]==choices["script"]["withdraw"],"actions")
    report = dict(executable=results[0]["executable"],exercise=exercise(lib),
                  runs=summaries,plans=sha256(body(choices)).hexdigest())
    return report,choices


if __name__=="__main__":
    inputs,folder,prefix,lib,dest = sys.argv[1:]
    frames = [json.loads((Path(inputs)/f"input_{j}.json").read_bytes()) for j in VIEWS]
    observed = [json.loads((Path(folder)/f"{prefix}_{j}.json").read_bytes()) for j in VIEWS]
    result,choices = summarize(frames,observed,Path(lib))
    root = Path(dest)
    root.mkdir(mode=0o700)
    for name,value in (("review",result),("plans",choices)):
        (root/(name+".json")).write_bytes(body(value)+b"\n")
