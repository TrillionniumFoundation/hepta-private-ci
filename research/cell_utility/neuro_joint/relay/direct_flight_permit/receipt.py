"""Only the sender sees current savings. The recipient sees an agreed code."""
from dataclasses import dataclass
from ..direct_flight.simulator import check
from ..direct_flight_regret.game import symbol

PRICE = 11


def ordinal(episode,t):
    check(episode>=0 and 1<=t<=143 and t%12,"active issue")
    return 132*episode+t-1-t//12


def pack(mode,slot,accepted,amount,free):
    check(mode in ("permit","amount") and slot>=0 and accepted in (0,1),"profile")
    check(free>=0 and amount%3==0 and 0<=amount<=36 and (accepted or not amount),"account")
    if mode=="permit":
        code = (slot%64)*4+2*accepted+int(free>=PRICE)
    else:
        code = (slot%18)*14+(1+amount//3 if accepted else 0)
    return bytes([code])


def unpack(mode,slot,raw):
    check(len(raw)==1 and slot>=0,"receipt")
    if mode=="permit":
        position,payload = divmod(raw[0],4)
        check(position==slot%64,"permit age")
        return payload>>1,bool(payload&1)
    check(mode=="amount","profile")
    position,payload = divmod(raw[0],14)
    check(position==slot%18,"amount age")
    return int(payload>0),max(0,3*(payload-1))


@dataclass
class Actor:
    episode:int = 0
    path:tuple = ()
    previous:int = 0
    barrier:int = 0
    pending:tuple = ()

    def choose(self,t,width,reply,policy,clock):
        check(not self.pending and self.barrier<t,"unsettled")
        self.barrier = t
        self.path += (symbol(t,width,reply,self.previous,clock),)
        if policy in ("double","continue"):
            yes = width==6 or policy=="continue" and self.previous==2
        else:
            yes = self.path in policy
        self.previous = 0
        authorized = self.authorized()
        if yes and authorized:
            self.pending = t,width,ordinal(self.episode,t)
            self.reserve()
        return bool(yes),bool(yes and authorized)

    def close(self,context,accepted):
        check(self.pending and self.pending[0]+1==context,"due")
        self.previous = 1+accepted
        self.pending = ()

    def reset(self):
        check(not self.pending,"unconfirmed")
        self.path,self.previous,self.barrier = (),0,0
        self.episode += 1


class Root(Actor):
    def __init__(self,credit):
        super().__init__()
        check(credit>=0,"capital")
        self.balance = self.low = credit

    def authorized(self):
        return self.balance>=PRICE

    def reserve(self):
        self.balance -= PRICE
        self.low = min(self.balance,self.low)

    def answer(self,mode,context,z,amount):
        check(self.pending and amount<=6*self.pending[1],"narrow")
        updated = self.balance+amount
        message = pack(mode,self.pending[2],z,amount,updated)
        self.close(context,z)
        self.balance = updated
        return message


class Permission(Actor):
    def __init__(self,initial):
        super().__init__()
        check(type(initial) is bool,"one bit")
        self.open = initial

    def authorized(self):
        return self.open

    def reserve(self):
        self.open = False

    def accept(self,context,raw):
        check(self.pending,"missing issue")
        z,next_permission = unpack("permit",self.pending[2],raw)
        self.close(context,z)
        self.open = next_permission


class Amount(Actor):
    def __init__(self,credit):
        super().__init__()
        check(credit>=0,"funded")
        self.balance = credit

    def authorized(self):
        return self.balance>=PRICE

    def reserve(self):
        self.balance -= PRICE

    def accept(self,context,raw):
        check(self.pending,"missing issue")
        z,gross = unpack("amount",self.pending[2],raw)
        check(gross<=6*self.pending[1],"full width")
        self.close(context,z)
        self.balance += gross
