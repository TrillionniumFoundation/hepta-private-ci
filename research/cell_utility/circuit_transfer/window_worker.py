"""Stateless local learner. No user data, file access, endpoint discovery or network use."""
from hashlib import sha256
from random import Random
from fractions import Fraction as F
import base64
import json
import struct
import time


ROOT = 2258192
M,RUNS = 15,64
Q,P = F(243934234,277063967),F(293,330)
CASES = [(tag,p) for tag in ("window","shared") for p in (P,1-P,Q,1-Q)]+[("fair",F(1,2))]
LENGTH = len(CASES)*RUNS
ROW = struct.Struct("<HBHHH")
MAX = 1<<64


def require(value):
    if not value:
        raise ValueError("invalid phase or simulated observation")


def width(owner,t):
    if t==0:
        return 16
    k,b = divmod(t-1,2)
    add = int((owner-k)%15<7)
    return 36+(add^b)


def probs(trial):
    kind,center = CASES[trial//RUNS]
    rng = Random(ROOT+trial)
    bits = rng.getrandbits(225)
    if kind=="shared":
        bits = ((1<<225)-1)*(bits&1)
    return [center if kind=="fair" else center+F(2*((bits>>t)&1)-1,250) for t in range(225)]


def seed(trial,owner,phase):
    return 100*ROOT+(trial*15+owner)*2+phase


def rate_words(p):
    a,b = p.numerator,p.denominator
    return a,b,MAX-MAX%b


def feedback(raw,threshold,rng):
    a,b,limit = threshold
    while raw>=limit:
        raw = rng.getrandbits(64)
    return raw%b<a


def episode(trial,owner,phase,initial,rates):
    start = phase
    stop = 225 if phase else 1
    count = 16 if phase else 0
    positive = initial
    success = reversed_total = 0
    size = 8176 if phase else 16
    rng = Random(seed(trial,owner,phase))
    raw = rng.getrandbits(size*64).to_bytes(size*8,"little")
    stream = struct.iter_unpack("<Q",raw)
    for t in range(start,stop):
        gate = rates[t]
        for _ in range(width(owner,t)):
            reverse = 2*positive<count
            # Only this submitted direction, followed by delivered correctness, is used.
            right = feedback(next(stream)[0],gate,rng)!=reverse
            positive += int(right!=reverse)
            success += int(right)
            reversed_total += int(reverse)
            count += 1
    require(count==size+(16 if phase else 0))
    return trial,owner,positive-initial,success,reversed_total


def execute(request):
    start = time.process_time_ns()
    role,phase = request["role"],request["phase"]
    require(type(role)==int and 0<=role<4 and phase in (0,1))
    owners = list(range(role,M,4))
    rounds = request["rounds"]
    require(len(rounds)<=LENGTH and rounds==sorted(set(rounds)) and
            all(type(t)==int and 0<=t<LENGTH for t in rounds))
    if phase==0:
        require(rounds==list(range(LENGTH)))
    hist = base64.b64decode(request["initial"],validate=True)
    require(len(hist)==phase*len(rounds)*len(owners) and max(hist,default=0)<=16)
    packet = bytearray()
    for i,trial in enumerate(rounds):
        rates = [rate_words(p) for p in probs(trial)]
        for j,owner in enumerate(owners):
            h = hist[i*len(owners)+j] if phase else 0
            packet.extend(ROW.pack(*episode(trial,owner,phase,h,rates)))
    return dict(role=role,phase=phase,rows=len(packet)//ROW.size,
                result=base64.b64encode(packet).decode(),sha=sha256(packet).hexdigest(),
                cpu_ns=time.process_time_ns()-start)
