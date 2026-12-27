"""Reconstruct the four-endpoint transcript and measure paired serialization costs."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
import zlib

from .wide_peer import envelope,parse,need,decode
from .wide_rank import encode,unpack,inflate,transmit
from .wide_archive import body
from .wide_verify import task,HERE


def script(payload):
    return ((HERE/"wide_peer.py").read_bytes()+b"\n"+(HERE/"wide_rank.py").read_bytes()+
            b"\nrequest = json.loads('"+json.dumps(payload,separators=(",",":")).encode()+
            b"')\nprint(json.dumps(transmit(request),sort_keys=True,separators=(',',':')))\n")


def ordinary(rows,m,b):
    return envelope(rows,m,7,b)


def plain(buf,m,b):
    return parse(buf,m,7,b)


def compressed(rows,m,b):
    return zlib.compress(ordinary(rows,m,b),6)


def clock(rows,m,b):
    arms = [("old",ordinary,plain),("rank",encode,unpack),("zlib",compressed,inflate)]
    ns = {k:[] for k,_,_ in arms}
    sizes = {}
    for turn in [0]+[i%3 for i in range(9)]:
        for name,pack,read in arms[turn:]+arms[:turn]:
            start = perf_counter_ns()
            buf = pack(rows,m,b)
            split = perf_counter_ns()
            back = read(buf,m,b)
            stop = perf_counter_ns()
            need(back==rows and sizes.setdefault(name,len(buf))==len(buf),"codecs")
            ns[name].append((split-start,stop-split))
    return dict(bytes=sizes,nanoseconds=ns)


def summarize(items):
    result = {}
    for name in ("old","rank","zlib"):
        size = sum(v["bytes"][name] for v in items)
        trials = [sum(sum(v["nanoseconds"][name][j]) for v in items) for j in range(1,10)]
        result[name] = dict(bytes=size,min_ns=min(trials),median_ns=median(trials),max_ns=max(trials))
    for name in ("rank","zlib"):
        base,item = result["old"],result[name]
        saved = base["bytes"]-item["bytes"]
        extra = item["median_ns"]-base["median_ns"]
        item.update(saved=saved,extra_ns=extra,break_even_bps=8*saved*10**9//extra
                    if saved>0 and extra>0 else None)
    return result


def check(data,prior,trace,measure=False):
    need(len(trace)==3 and all(len(t)==4 for t in trace),"frames")
    basis = bytes.fromhex(data["basis"])
    inbound = outbound = actions = 0
    frames = []
    times = []
    prev = []
    for t in range(3):
        stage = []
        for i in range(4):
            payload = task(data,i,t,prev)
            current = transmit(payload)
            actual = trace[t][i]
            observed = actual["output"].copy()
            anchor = prior[t][i]["output"]
            need(anchor["packet"]==observed["prior"],"original")
            count = len(script(payload))
            need(count==actual["stdin"],"input")
            inbound += count
            record = {k:v for k,v in current.items() if k not in ("ns","send")}
            if t<2:
                packet = decode(current["send"])
                need(current["bytes"]==len(packet),"wire")
                m = (1<<i) if not t else (1<<i)|(1<<(i^1))
                rows = unpack(packet,m,basis)
                reconstructed = ordinary(rows,m,basis)
                need(sha256(reconstructed).hexdigest()==anchor["packet"],"decoded bytes")
                frames.append(len(packet))
                if measure:
                    times.append(clock(rows,m,basis))
                length = len(body(dict(observed,send=current["send"])))+1
            else:
                length = len(body(observed))+1
                need(observed["results"]==anchor["results"],"retained decisions")
                actions += 512*len(observed["results"])
                clocks = observed.pop("ns")
                need(set(clocks)==set(observed["results"]) and
                     all(len(v)==3 and min(v)>=0 for v in clocks.values()),"cost")
            need(length==actual["stdout"] and json.loads(body(record))==observed,"result")
            outbound += length
            stage.append(current)
        prev = stage
    need(actions==18432 and len(set(r["packet"] for r in prev))==1,"convergence")
    answer = dict(bytes=sum(frames),directed=frames,actions=actions,stdin=inbound,stdout=outbound,
                  total_io=inbound+outbound,below_single=sum(frames)<21568,verified=True)
    if measure:
        answer.update(calls=times,summary=summarize(times),zlib=zlib.ZLIB_RUNTIME_VERSION)
    return answer


if __name__=="__main__":
    data = json.loads(Path(sys.argv[1]).read_bytes())
    prior,trace = [json.loads((HERE/p).read_bytes()) for p in ("wide_transfer.json","rank_transfer.json")]
    print(json.dumps(check(data,prior,trace,"--time" in sys.argv),indent=2,sort_keys=True))
