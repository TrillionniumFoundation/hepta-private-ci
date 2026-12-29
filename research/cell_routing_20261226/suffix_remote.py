"""A source needs only its own public-training export, the shared request and local code."""
from collections import Counter
from pathlib import Path
from functools import lru_cache
from struct import Struct
import json
import sys
import time
import zlib

from suffix_inputs import LANG, check, body, sha
from suffix_train import pack, RADIX, EOS, ORDER
from suffix_merge import increment

VERSION = "suffix-remote-1"
SCALE = 1<<160
WIDTH = 21
ROW = Struct(">I8s")


def seal(meta,stream):
    return body(dict(meta,format=VERSION,content=sha(stream)))+zlib.compress(stream,6)


def open_packet(blob):
    line,encoded = blob.split(b"\n",1)
    meta = json.loads(line)
    check(body(meta)==line+b"\n" and meta.pop("format")==VERSION,"header")
    inflater = zlib.decompressobj()
    data = inflater.decompress(encoded,4<<20)
    check(inflater.eof and not inflater.unused_data and sha(data)==meta.pop("content"),"packet")
    return meta,data


def training(folder):
    root = Path(folder)
    report = json.loads((root/"report.json").read_bytes())
    data = (root/"blocks").read_bytes()
    check(sha(data)==report["digest"] and report["name"] in LANG,"training source")
    check([r["limit"] for r in report["records"]]==[128,512,2048,8192],"training levels")
    at = 0
    counts = Counter()
    for entry in report["records"]:
        end = at+entry["sent_bytes"]
        counts.update(increment(data[at:end],entry))
        at = end
    state = sha(pack(counts))
    check(at==len(data) and state==report["records"][-1]["state"],"source state")
    return report["name"],state,counts


class Local:
    def __init__(self,counts):
        bins = {}
        for key,n in counts.items():
            bins.setdefault(key>>5,[0]*RADIX)[key&31] = n
        self.bins = {k:(row,sum(row)+8) for k,row in bins.items()}
        self.table = lru_cache(maxsize=32768)(self._raw)

    def _raw(self,h):
        den = RADIX
        vector = [1]*RADIX
        for k in range(len(h)+1):
            code = 1
            for c in h[len(h)-k:]:
                code = 32*code+c
            entry = self.bins.get(code)
            if entry is not None:
                a,z = entry
                vector = [den*b+8*x for b,x in zip(a,vector)]
                den *= z
        check(sum(vector)==den,"integer normalization")
        return tuple(vector),den

    def prefix(self,x):
        num = den = 1
        for j,y in enumerate(x):
            u,v = self.table(x[max(0,j-ORDER):j])
            num *= u[y]
            den *= v
        return num,den

    def trace(self,x,forced=None):
        num,den = self.prefix(x)
        upper = (SCALE*num+den-1)//den
        moves = bytearray()
        margins = []
        for j in range(8):
            a,b = self.table((x+bytes(moves))[-ORDER:])
            y = a.index(max(a)) if forced is None else forced[j]
            z = max(a[:y]+a[y+1:])
            margins.append((SCALE*num*(a[y]-z))//(den*b))
            moves.append(y)
            if y==EOS:
                break
            num *= a[y]
            den *= b
        return upper,bytes(moves).ljust(8,b"\xff"),margins


def words(q):
    check(-SCALE<=q<=SCALE,"margin range")
    return q.to_bytes(WIDTH,"big",signed=True)


def number(x):
    check(len(x)==WIDTH,"width")
    value = int.from_bytes(x,"big",signed=True)
    check(abs(value)<=SCALE,"value range")
    return value


def valid_path(path):
    if len(path)!=8:
        return False
    end = path.find(bytes([EOS]))
    if end==-1:
        return max(path)<EOS
    return all(u<EOS for u in path[:end]) and path[end+1:]==b"\xff"*(7-end)


def decode_request(request):
    tag,q = open_packet(request)
    check(tag["round"]==1 and len(tag["states"])==3 and
          tag["count"]*8==len(q) and q and max(q)<EOS,"batch")
    return tag,[q[i:i+8] for i in range(0,len(q),8)]


def followup(second,request,rows):
    head,buf = open_packet(second)
    check(head["round"]==2 and head["request"]==sha(request) and
          head["count"]*ROW.size==len(buf),"follow-up")
    work = list(ROW.iter_unpack(buf))
    last = -1
    for idx,path in work:
        check(last<idx<len(rows) and valid_path(path),"candidate")
        last = idx
    return head,work


def reply_meta(name,state,request,second,count):
    return dict(round=1 if second is None else 2,source=name,state=state,count=count,
                request=sha(request),challenge=None if second is None else sha(second))


def respond(local,name,state,request,second=None,previous=None):
    head,rows = decode_request(request)
    check(head["states"][LANG.index(name)]==state,"retired model")
    buf = bytearray()
    if second is None:
        count = len(rows)
        for x in rows:
            up,path,gaps = local.trace(x)
            buf.extend(words(up)+words(min(gaps))+path)
    else:
        meta,work = followup(second,request,rows)
        check(previous is not None and meta["first"][LANG.index(name)]==sha(previous)
              and open_packet(previous)[0]==reply_meta(name,state,request,None,len(rows)),
              "first version")
        count = len(work)
        for idx,forced in work:
            up,path,gaps = local.trace(rows[idx],forced)
            check(path==forced,"forced path")
            for value in gaps:
                buf.extend(words(value))
    return seal(reply_meta(name,state,request,second,count),bytes(buf))


def run(folder,question,dest,challenge=None,prior=None):
    name,state,counts = training(folder)
    local = Local(counts)
    first = Path(question).read_bytes()
    other = Path(challenge).read_bytes() if challenge else None
    previous = Path(prior).read_bytes() if prior else None
    t0 = time.time_ns()
    reply = respond(local,name,state,first,other,previous)
    t1 = time.time_ns()
    with Path(dest).open("xb") as f:
        f.write(reply)
    meta,buf = open_packet(reply)
    return dict(meta=meta,begin_ns=t0,end_ns=t1,raw_bytes=len(buf),
                app_bytes=len(reply),digest=sha(reply))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:])))
