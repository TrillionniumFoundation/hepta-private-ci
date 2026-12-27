"""Serve a fixed shard using signed integer arithmetic on the requested rows only."""
from base64 import b64decode,b64encode
from hashlib import sha256
from struct import Struct,iter_unpack
from time import process_time_ns,perf_counter_ns
import json
import sys

HEADER = Struct("<32sB")
QUERY = Struct("<32sQB64b")
REPLY = Struct("<32sQBBq")
MODEL = HEADER.size+15*2144*4
K = 8640


def need(ok,why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def load(buf,j,pin):
    need(type(j) is int and j in range(4) and len(buf)==MODEL and digest(buf)==pin,"identity")
    key,shard = HEADER.unpack_from(buf)
    need(j==shard,"columns")
    return key,tuple(iter_unpack("<2144i",buf[HEADER.size:]))


def request(packet,key,j,last):
    token,seq,owner,*z = QUERY.unpack(packet)
    need(key==token and owner==j and last<seq<4*K,"version or order")
    need(z[-1]==31 and min(z)>=-124 and max(z)<=124,"input")
    return seq,z


def apply(model,j,qs):
    key,w = model
    need(0<len(qs)<=K*4*QUERY.size and len(qs)%QUERY.size==0,"length")
    last = -1
    raw = bytearray()
    for i in range(0,len(qs),QUERY.size):
        last,z = request(qs[i:i+QUERY.size],key,j,last)
        g = sum(t*t for t in z)
        a = [g*t for t in z]
        for k,x in enumerate(z):
            a.append(31*x*x)
            a.extend(62*x*y for y in z[k+1:])
        scores = [sum(x*y for x,y in zip(a,col)) for col in w]
        best = max(scores)
        raw.extend(REPLY.pack(key,last,j,j*15+scores.index(best),best))
    return bytes(raw)


def serve(body):
    data = b64decode(body["payload"],validate=True)
    need(digest(data)==body["tag"],"transport")
    j = body["cell"]
    model = load(data[:MODEL],j,body["model"])
    qs = data[MODEL:]
    need(len(qs)>=QUERY.size,"requests")
    try:
        request(bytes([qs[0]^1])+qs[1:QUERY.size],model[0],j,-1)
    except ValueError:
        pass
    else:
        raise ValueError("stale request accepted")
    t,c = perf_counter_ns(),process_time_ns()
    ans = apply(model,j,qs)
    cpu,wall = process_time_ns()-c,perf_counter_ns()-t
    return dict(cell=j,tag=digest(data),model=body["model"],stale_rejected=True,cpu_ns=cpu,wall_ns=wall,
                result=digest(ans),payload=b64encode(ans).decode("ascii"))


if __name__=="__main__":
    print(json.dumps(serve(json.load(sys.stdin)),sort_keys=True,separators=(",",":")))
