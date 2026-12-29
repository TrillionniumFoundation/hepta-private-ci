"""Second calculation from primitive suffix tables, not routing outputs."""
from collections import Counter
from functools import cache
from hashlib import sha256
from itertools import chain
import json
from math import fsum,log2
from pathlib import Path
import sys

from byte_trial import LANG,read
from massive_panel import body,require

EOS = 256
ROOT = Path(__file__).resolve().parent


def stream(word):
    raw = word.encode()
    for i,y in enumerate(chain(raw,[EOS])):
        yield [raw[i-j:i] for j in range(min(i,6)+1)],y


def trains(items):
    table = {}
    for word in items:
        for keys,y in stream(word):
            for key in keys:
                table.setdefault(key,Counter())[y] += 1
    return table


def join(parts):
    result = {}
    for t in parts:
        for k,v in t.items():
            result.setdefault(k,Counter()).update(v)
    return result


def check_size(table,sizes):
    require(len(table)==sizes["contexts"] and
            sum(map(len,table.values()))==sizes["entries"] and
            sum(len(r)*(len(k)+7) for k,r in table.items())==sizes["bytes"],"size")


def traffic(parts,docs,record,b,restricted=False):
    data = join(parts)
    masks = {k:tuple(i for i,p in enumerate(parts) if k in p) for k in data}
    shared = {k:r for k,r in data.items() if len(masks[k])>b}
    boundary = {k for k in data if k not in shared and (not k or k[1:] in shared)}
    ref = record["sizes"]
    check_size(shared,ref["shared"])
    for t,row in zip(parts,ref["cells"],strict=True):
        check_size(t,row)
    require(len(boundary)==ref["index"]["keys"] and
            sum(2+len(k) for k in boundary)==ref["index"]["bytes"],"frontier")
    require(ref["router_bytes"]==ref["shared"]["bytes"]+ref["index"]["bytes"] and
            ref["cold_sync_bytes"]==sum(v["bytes"] for v in ref["cells"]),"aggregation")
    hist = [0]*(len(parts)+1)
    load = [0]*len(parts)
    req = resp = 0
    for keys,y in docs:
        private = [k for k in keys if k in data and k not in shared]
        # A direct union of endpoints for all tail rows, without using a directory.
        indices = set(chain.from_iterable(masks[k] for k in private))
        require(len(indices)<=b and (not private or private[0] in boundary),"budget")
        if restricted:
            indices &= {0,3}
        hist[len(indices)] += 1
        for i in indices:
            load[i] += 1
            req += 2+len(keys[-1])
            resp += sum(2+6*len(parts[i][k]) for k in private if k in parts[i])
    require(record["b"]==b and record["calls"]==hist and record["loads"]==load and
            (record["requests"],record["responses"])==(req,resp),"wire counts")
    return {k:r for k,r in data.items() if k in shared} | {
           k:v for k,v in join([parts[0],parts[3]]).items() if k not in shared} if restricted else data


@cache
def legal(tail):
    # Independent UTF-8 grammar using the incremental decoder.
    import codecs
    allowed = set()
    for b in range(256):
        dec = codecs.getincrementaldecoder("utf-8")("strict")
        try:
            dec.decode(tail+bytes([b]),final=False)
        except UnicodeDecodeError:
            continue
        pending = dec.getstate()[0]
        if pending:
            # A decoder can defer rejecting a surrogate until another
            # continuation arrives. Require a finite valid completion.
            def finishes():
                for n in range(3):
                    for next_byte in range(128,192):
                        try:
                            (pending+bytes([next_byte])+b"\x80"*n).decode("utf-8")
                            return True
                        except UnicodeDecodeError:
                            continue
                return False
            if not finishes():
                continue
        allowed.add(b)
    if not tail:
        allowed.add(EOS)
    return frozenset(allowed)


def cost(s,table):
    import codecs
    dec = codecs.getincrementaldecoder("utf-8")("strict")
    c = Counter()
    scores = {k:[] for k in ("raw","u","z","h","word")}
    for keys,y in stream(s):
        permitted = legal(dec.getstate()[0])
        require(y in permitted,"UTF-8")
        uniform = 1./len(permitted)
        pp = 1./257
        viable = len(permitted)/257.
        for k in keys:
            if k not in table:
                break
            row = table[k]
            count = sum(row.values())
            pp = (pp*8+row[y])/(count+8)
            viable = (viable*8+sum(n for v,n in row.items() if v in permitted))/(count+8)
            if not k:
                z = pp/viable
        h = pp/viable
        word = (c[y]+8*uniform)/(sum(n for v,n in c.items() if v in permitted)+8)
        for k,p in zip(scores,[pp,uniform,(127*z+uniform)/128,(127*h+uniform)/128,word],strict=True):
            scores[k].append(-log2(p))
        if y!=EOS:
            dec.decode(bytes([y]),final=False)
        c[y] += 1
    out = {k:fsum(r) for k,r in scores.items()}
    # Scale by the best achievable expert loss for long sequences.
    for key,weights in [("old",[2,2,12,0]),("mix",[1,1,12,2])]:
        loss = [out[k] for k in ("u","z","h","word")]
        best = min(v for w,v in zip(weights,loss,strict=True) if w)
        out[key] = best+4.-log2(fsum(w*2.**(best-v) for w,v in zip(weights,loss,strict=True) if w))
    return sum(c.values()),out


def verify(summary,test,data):
    gaps = []
    for mode in ["all","clean"]:
        for label in ["seen","new",*LANG]:
            valid = [v for row,v in zip(test,data,strict=True)
                     if (mode=="all" or not row[3]) and
                     label in (LANG[row[1]],"seen" if row[1]<4 else "new")]
            record = summary[mode]
            if label in LANG:
                record = record["languages"]
            bucket = record[label]
            count = sum(v[0] for v in valid)
            require(bucket["rows"]==len(valid) and count==bucket["symbols"],"coverage")
            for k,target in bucket["rate"].items():
                gaps.append(abs(target-fsum(v[1][k] for v in valid)/count))
    require(max(gaps)<1e-10,"independent score")
    return max(gaps)


def run(path):
    names,data = read(path)
    raw = (ROOT/"suffix_trial.json").read_bytes()
    report = json.loads(raw)
    test = data["test"]
    docs = [v for row in test for v in stream(row[-1])]
    require(len(docs)==87627 and len(test)==2320,"panel")
    parts = [trains(r[-1] for r in data["train"] if r[1]==j) for j in range(4)]
    gaps = []
    for b,record in enumerate(report["costs"]):
        total = traffic(parts,docs,record,b)
    fixed = traffic(parts,docs,report["restricted"],2,True)
    check_size(total,report["full"])
    for kind,table in [("routed",total),("fixed",fixed)]:
        gaps.append(verify(report["route"][kind],test,[cost(r[-1],table) for r in test]))
    for j,row in enumerate(report["exits"]):
        reduced = traffic(parts[:j]+parts[j+1:],docs,row["cost"],2)
        require(j==row["removed"],"withdrawal")
        check_size(reduced,row["pooled"])
        gaps.append(verify(row["result"],test,[cost(r[-1],reduced) for r in test]))
    for n in (22,44,89,178):
        t = trains(chain.from_iterable([r[-1] for r in data["train"] if r[1]==j][:n] for j in range(4)))
        gaps.append(verify(report["scales"][str(n)],test,[cost(r[-1],t) for r in test]))
    held = []
    for j,name in enumerate(names):
        t = trains(r[-1] for r in data["train"] if r[2]!=j)
        held.extend((r,cost(r[-1],t)) for r in test if r[2]==j)
    gaps.append(verify(report["domains"]["overall"],[x[0] for x in held],[x[1] for x in held]))
    return dict(trial=sha256(raw).hexdigest(),traffic=10*len(docs),sequences=len(test)*len(gaps),
                max_abs_diff=max(gaps),decoder_states=legal.cache_info().currsize,settlement=False)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
