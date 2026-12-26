"""Two independent decision states. No hidden response is visible on abstention."""
from dataclasses import dataclass
from itertools import product
from ..direct_flight.simulator import check,digest
from ..direct_flight_desk.wire import Confirmation

PRIOR = {"high":(1,0),"middle":(1,1),"upper":(3,1)}
RULES = ("all","none","alternate","first",*PRIOR,"frozen","gross")
FEES = (0,8,32)
FIELDS = ("gain","attempts","positive","negative","unasked","savings","reply","ack",
          "extra","cold","cold_attempts","changed","accepted_before","rejected_before")


@dataclass
class Agent:
    rule:str
    fee:int
    seen:int = 0
    positive:int = 0
    attempts:int = 0
    gross:int = 0

    def propose(self,price_bytes,reply):
        n = self.seen
        self.seen += 1
        cost = reply+1+self.fee
        forecast = 5*price_bytes
        if self.rule in PRIOR:
            a,b = PRIOR[self.rule]
            return (self.positive+a)*forecast>(self.attempts+a+b)*cost
        if self.rule=="gross":
            return self.gross+forecast>(1+self.attempts)*(cost+2)
        decisions = {"all":True,"none":False,"alternate":n%2==0,
                     "first":n==0,"frozen":forecast>cost}
        return decisions[self.rule]

    def observe(self,raw,t):
        check(len(raw)==(3 if self.rule=="gross" else 1),"receipt width")
        check(raw[0] in (t,255),"status")
        positive = raw[0]==t
        value = int.from_bytes(raw[1:],"big")
        check(positive or not value,"no saving on failure")
        self.attempts += 1
        self.positive += int(positive)
        self.gross += value


def play(rows,availability,rule,fee):
    check(len(rows)==len(availability) and rule in RULES and fee in FEES,"stream")
    root,peer = Agent(rule,fee),Agent(rule,fee)
    status = Confirmation(True)
    pending = None
    counts = [0]*len(FIELDS)

    def close(t):
        seq,raw = pending
        check(t==seq+1,"ordered receipt")
        status.accept(t,raw[:1])
        peer.observe(raw,seq)

    trace = []
    previous = 0
    for j,(t,price_bytes,reply,gross) in enumerate(rows):
        check(previous<t and t%12 and 1<=t<=143,"clock")
        if pending is not None:
            close(previous+1)
            pending = None
        check(root==peer,"synchronized before decision")
        cold = root.attempts==0
        counts[9] += cold
        counts[12] += root.positive
        counts[13] += root.attempts-root.positive
        yes = root.propose(price_bytes,reply)
        check(yes==peer.propose(price_bytes,reply),"no extra order")
        trace.append(int(yes))
        if rule in PRIOR or rule=="gross":
            counts[11] += int(yes!=Agent(rule,fee).propose(price_bytes,reply))
        previous = t
        if not yes:
            counts[4] += 1
            continue
        # Do not retrieve, expose or transmit the hidden outcome in the branch above.
        status.open(t)
        positive = availability[j]
        gained = gross if positive else 0
        receipt = bytes([t if positive else 255])
        if rule=="gross":
            receipt += gained.to_bytes(2,"big")
        root.observe(receipt,t)
        pending = t,receipt
        counts[0] += gained-reply-len(receipt)-fee
        counts[1] += 1
        counts[2] += int(positive)
        counts[3] += int(not positive)
        counts[5] += gained
        counts[6] += reply
        counts[7] += 1
        counts[8] += len(receipt)-1
        counts[10] += cold
    if pending is not None:
        close(previous+1)
    status.end()
    check(peer==root and status.confirmed==counts[2],"matched receipts")
    check(counts[0]==counts[5]-sum(counts[6:9])-fee*counts[1],"accounted")
    return counts,trace


def paths(rows,fee):
    check(len(rows)<=4,"enumeration cap")
    for availability in product((0,1),repeat=len(rows)):
        policies = {r:play(rows,availability,r,fee) for r in RULES}
        hindsight = sum(max(0,available*saving-cost-1-fee)
                        for (_,_,cost,saving),available in zip(rows,availability,strict=True))
        fixed = max(0,policies["all"][0][0])
        check(all(v[0][0]<=hindsight for v in policies.values()),"path ceiling")
        yield availability,policies,fixed,hindsight


def weight(stream,p):
    n = len(stream)
    k = sum(stream)
    return p**k*(4-p)**(n-k)*4**(4-n)


def proof(rows):
    record = {}
    for fee in FEES:
        data = list(paths(rows,fee))
        check(all(sum(weight(o,p) for o,*_ in data)==256 for p in range(5)),"probabilities")
        record[str(fee)] = digest(data)
    return record
