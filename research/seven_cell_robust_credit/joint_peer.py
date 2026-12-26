"""One policy worker. The custodian supplies a current view and waits for a choice."""
import json
from pathlib import Path
import sys

from joint_read_build import HIGH, load, project
from share_core import W, encode, require

U = W//4
M = 1<<52
ARMS = ("latest","persist","frozen","live","trend","guard_trend","guard_live","zero_trend")


def weight(delta):
    w = M
    for i in range(8,0,-1):
        prod = (delta*w+M//2)//M
        w = M-(prod+i//2)//i
    for _ in range(7):
        w = (w*w+M//2)//M
    return (w+(1<<14))>>15


def experts(a, b, c):
    return [(t+2)//4 for t in (a,b,c)] + [(t+4)//8 for t in (a+b,a+c,b+c)] + [
        (a+b+c+6)//12,(min(a,b,c)+2)//4,(max(a,b,c)+2)//4]


def forecast(values, state):
    floor = min(state)
    weights = [weight(v-floor) for v in state]
    den = sum(weights)
    num = sum(p*w for p,w in zip(values,weights,strict=True))
    return 4*((2*num+den)//(2*den))


def worker(arm, kernel):
    require(arm in ARMS, "method")
    guarded = arm in ("guard_trend","guard_live","zero_trend")
    func = load(kernel) if guarded else None
    source = sys.stdin.buffer
    setup = json.loads(source.readline())
    rates = {k:i for i,k in enumerate(setup["rates"])}
    prev = None
    i = 0
    day = -1
    for line in source:
        stamp, code, b = json.loads(line)
        if stamp//100 != day:
            require(stamp//100 > day and stamp%100 == 9, "issue order")
            day = stamp//100
            prev = None
            first = b
            early = code*U
            state = [0]*9
            reads, loss = (0,0) if arm == "zero_trend" else (1,W*W//8)
            i = 0
        require(stamp%100 == 9+i and code in (1,2,3) and b in rates and i<10, "visible time")
        current = rates[b]
        if arm == "persist":
            raw = (code-1)*HIGH
        elif arm == "latest":
            raw = b
        elif arm.endswith("trend"):
            raw = b if prev is None else setup["conditioned"][prev][current]
        else:
            v = experts(early,first,b)
            raw = forecast(v,state)
        if guarded:
            choice = func(b,raw,reads,loss)
            require(choice == project(b,raw,reads,loss) and 0 <= choice <= W, "native projection")
        else:
            choice = raw
        sys.stdout.buffer.write(encode([stamp,raw,choice]))
        sys.stdout.buffer.flush()
        returned, n, y = json.loads(source.readline())
        require(returned == stamp and y in (0,1,None) and n == 1+int(y != int(choice>=HIGH)), "feedback")
        if y is not None:
            if guarded:
                reads += 1+int(y != int(b>=HIGH))-n
                loss += (y*W-b)**2-(y*W-choice)**2
                require(min(reads,loss) >= 0, "prefix")
            if arm in ("live","guard_live"):
                state = [(15*t+8)//16+(x-y*U)**2 for t,x in zip(state,v,strict=True)]
        prev = current
        i = 10 if y is None else i+1


if __name__ == "__main__":
    worker(sys.argv[1],Path(sys.argv[2]))
