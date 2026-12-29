"""Resolve the remaining rows by asking sources for distributions along the generated path."""
from pathlib import Path
import json
import math
import sys
import time

from suffix_inputs import LANG, check, sha, body
from suffix_remote import Local, WIDTH, decode_request, followup, number, open_packet, training
from suffix_train import EOS, put

TAG = "suffix-exact-next-v1"


def read(paths):
    return [Path(p).read_bytes() for p in paths]


def start(batch,first,challenge,last):
    from suffix_challenge import propose, verified
    # No access to a training stream or replica during demultiplexing.
    head,prefix = decode_request(batch)
    done,chosen,expected = propose(batch,first)
    check(open_packet(expected)==open_packet(challenge),"proposal")
    _,items = followup(challenge,batch,prefix)
    raw = verified(batch,last,challenge,len(items))
    left = []
    at = 0
    for idx,path in items:
        minimum = None
        for y in path:
            if y==255:
                break
            gap = sum(number(s[at:at+WIDTH]) for s in raw)
            at += WIDTH
            minimum = gap if minimum is None else min(minimum,gap)
        if minimum>0:
            done[idx] = path
        else:
            left.append([idx,[]])
    check(all(len(r)==at for r in raw) and len(left)+len(done)==len(prefix),"partition")
    request = dict(format=TAG,step=0,batch=sha(batch),challenge=sha(challenge),rows=left)
    return request,done


def validate(batch,challenge,q):
    head,rows = decode_request(batch)
    _,eligible = followup(challenge,batch,rows)
    pool = {i for i,path in eligible}
    check(q["format"]==TAG and q["batch"]==sha(batch) and
          q["challenge"]==sha(challenge) and 0<=q["step"]<8,"context")
    prev = -1
    for i,tail in q["rows"]:
        check(i>prev and i in pool and len(tail)==q["step"] and
              all(type(v) is int and 0<=v<EOS for v in tail),"active histories")
        prev = i
    return head,rows


def packet(local,source,version,batch,challenge,query):
    q = json.loads(query)
    check(body(q)==query,"canonical")
    head,rows = validate(batch,challenge,q)
    check(head["states"][LANG.index(source)]==version,"generation")
    raw = bytearray()
    for i,actions in q["rows"]:
        h = rows[i]+bytes(actions)
        num,den = local.prefix(h)
        scores,scale = local.table(h[-6:])
        common = math.gcd(*scores)
        bottom = den*(scale//common)
        factor = math.gcd(num,bottom)
        put(raw,num//factor)
        put(raw,bottom//factor)
        for value in scores:
            put(raw,value//common)
    label = dict(count=len(q["rows"]),source=source,state=version,query=sha(query),
                 step=q["step"],batch=q["batch"],challenge=q["challenge"],format=TAG)
    return body(label)+raw


def serve(folder,batch,challenge,request,reply):
    query = Path(request).read_bytes()
    first,second = read([batch,challenge])
    t0 = time.perf_counter_ns()
    name,state,counts = training(folder)
    model = Local(counts)
    t1 = time.perf_counter_ns()
    buf = packet(model,name,state,first,second,query)
    t2 = time.perf_counter_ns()
    with Path(reply).open("xb") as f:
        f.write(buf)
    chunks = [sha(buf[p:p+65535]) for p in range(0,len(buf),65535)]
    sys.stdout.buffer.write(body(dict(bytes=len(buf),digest=sha(buf),chunks=chunks,
                                      query=sha(query),load_ns=t1-t0,compute_ns=t2-t1)))


def prepare(batch,challenge,*paths):
    first,second = read([batch,challenge])
    q,done = start(first,read(paths[:3]),second,read(paths[3:]))
    with Path("accepted.json").open("xb") as f:
        f.write(body({str(i):p.hex() for i,p in done.items()}))
    sys.stdout.buffer.write(body(q))


if __name__=="__main__":
    {"prepare":prepare,"serve":serve}[sys.argv[1]](*sys.argv[2:])
