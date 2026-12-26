"""Public credit becomes available only on acceptance of a delayed receipt."""
from dataclasses import dataclass
from ..direct_flight.simulator import check

WIDTH = {"status":1,"implicit":1,"explicit":2,"gross":3}


def encode(contract,t,success,amount):
    check(1<=t<=143 and t%12 and success in (0,1) and 0<=amount<=36,"status")
    check(success or not amount,"no credit on failure")
    if contract=="implicit":
        return bytes([amount if success else 255])
    head = bytes([t if success else 255])
    return head if contract=="status" else head+amount.to_bytes(WIDTH[contract]-1,"big")


def decode(contract,t,raw,limit):
    check(len(raw)==WIDTH[contract],"length")
    if contract=="implicit":
        success = raw[0]!=255
        value = raw[0] if success else 0
    else:
        check(raw[0] in (255,t),"sequence")
        success = raw[0]==t
        value = int.from_bytes(raw[1:],"big")
    check(0<=value<=limit and (success or value==0),"gross envelope")
    return int(success),value


@dataclass
class Ledger:
    contract:str
    balance:int
    pending:tuple = ()
    last:int = 0
    minimum:int = 0
    attempts:int = 0
    rejects:int = 0
    credits:int = 0
    confirmed:int = 0

    def __post_init__(self):
        check(self.balance>=0 and self.contract in WIDTH,"funded")
        self.minimum = self.balance

    def reserve(self,t,size):
        check(not self.pending and self.last<t<=143 and t%12 and size in (3,6),"clock")
        self.last = t
        outlay = 10+WIDTH[self.contract]
        if self.balance<outlay:
            self.rejects += 1
            return False
        self.balance -= outlay
        self.minimum = min(self.balance,self.minimum)
        self.pending = t,size
        self.attempts += 1
        return True

    def settle(self,context,raw):
        check(self.pending and self.pending[0]+1==context,"barrier")
        t,size = self.pending
        accepted,value = decode(self.contract,t,raw,6*size)
        self.balance += value
        self.credits += value
        self.confirmed += accepted
        self.pending = ()
        return accepted

    def restart(self):
        check(not self.pending,"uncertain receipt")
        self.last = 0
