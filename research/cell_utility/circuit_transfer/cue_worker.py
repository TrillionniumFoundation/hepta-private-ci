"""Stateless replay worker. Standard library only. All frames are generated simulation data."""
import base64
from fractions import Fraction
from hashlib import sha256
import json
import struct
import time
import zlib

GOOD,BAD = -57087619628,360866002567
LOCAL,ONE = 9390829546763,4055965853263


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def identity(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def unpack(x,count,width,bound):
    check(type(x)==str and len(x)<=350000,"packed")
    dec = zlib.decompressobj()
    v = dec.decompress(base64.b64decode(x,validate=True),count*width*4+1)
    check(len(v)==count*width*4 and dec.eof and not dec.unused_data,"size")
    pairs = list(struct.iter_unpack("<HH",v))
    check(all(y<=n<=bound for n,y in pairs),"counts")
    return [pairs[j:j+width] for j in range(0,len(pairs),width)]


def channel(x):
    return [y*GOOD+(n-y)*BAD for n,y in x]


def sketch(rows):
    r = [4096*y-3624*n for n,y in rows]
    m = sum(r)
    return sum(int(48*v>m)<<j for j,v in enumerate(r))


def choose(i,training):
    check(len(training)==16 and all(type(v)==int and 0<=v<1<<48 for v in training),"history")
    def bit(x):
        return bin(x).count("1")
    x = training[i]
    n = bit(x)
    def key(j):
        y = training[j]
        m = bit(y)
        d = n*(48-n)*m*(48-m)
        a = 48*bit(x&y)-n*m
        return -Fraction(a*abs(a),d) if d else Fraction(0),j
    return sorted((j for j in range(16) if j!=i),key=key)[:3]


def decide(own,bits):
    check(len(own)==128 and len(bits)==3 and all(0<=v<1<<128 for v in bits),"stream")
    # The test uses batch transit. The recurrence consumes one bit per peer per clock.
    last = [0]
    minimum = 0
    acc = prior = offset = 0
    cue = onset = None
    for j,step in enumerate(own):
        last.append(last[-1]+step)
        if cue is None:
            acc += sum(1 if (v>>j)&1 else -1 for v in bits)
            if acc-prior>=5:
                cue,onset = j+1,offset
            if acc<prior:
                prior,offset = acc,j+1
        if last[-1]-minimum>=LOCAL or (cue is not None and last[-1]-last[onset]>=ONE):
            return j+1
        minimum = min(minimum,last[-1])
    return 129


def work(packet):
    role,mode = packet["role"],packet["mode"]
    check(type(role)==int and 0<=role<4,"role")
    if mode=="A":
        histories = unpack(packet["history"],64,48,1024)
        calls = unpack(packet["service"],192,128,4096)
        return dict(sketch=[sketch(x) for x in histories],
                    hints=[format(sum(int(v>0)<<j for j,v in enumerate(channel(x))),"032x")
                           for x in calls])
    if mode=="B":
        history = packet["sketch"]
        check(len(history)==16,"folds")
        return [choose(i,r) for r in history for i in range(role,16,4)]
    check(mode=="C","mode")
    local = unpack(packet["service"],192,128,4096)
    hints = packet["selected"]
    check(len(hints)==384,"routes")
    return [decide(channel(local[i%192]),[int(x,16) for x in row]) for i,row in enumerate(hints)]


def execute(packet):
    start = time.process_time_ns()
    value = work(packet)
    elapsed = time.process_time_ns()-start
    return json.dumps(dict(input=identity(packet),cpu_ns=elapsed,output=value),
                      sort_keys=True,separators=(",",":"))
