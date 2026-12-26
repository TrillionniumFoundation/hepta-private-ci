"""Book a fixed action panel outside observer callbacks. Validate every action before use."""
from hashlib import sha256
import os
from pathlib import Path
import sys
from time import monotonic_ns as now

from cache_tasks import encoded,require
from settle_panel import Frozen,book,evidence,exact,plan
from settle_split import experiment
from settle_store import form


class Gate:
    def __init__(self,remote,stream,slot):
        self.remote,self.stream,self.slot = remote,stream,slot
        self.stage = 0
        self.seen = 0

    def write(self,data):
        return self.stream.write(data)

    def flush(self):
        self.stream.flush()

    def read(self,n):
        require(self.stage==2 and self.seen==19,"closed sequence")
        return self.stream.read(n)

    def readline(self,n):
        if self.seen in (7,17):
            raw = self.stream.readline(n)
            require(raw.endswith(b"\n") and len(raw)<n,"closed frame")
            line = raw[:-1].decode("ascii")
            phase,status = [("P","booked"),("V","verified")][self.stage]
            action = line.split(" ")[-2]
            row = self.remote.ids[self.slot]
            require(action in ("read","abstain") and
                    line==f"{phase} {self.slot} {row[3]} {row[7]} {action} abstain","declared panel")
            start = now()
            if self.stage==0:
                self.remote.reserve(self.slot,action)
            else:
                self.remote.confirm(self.slot,action)
            self.remote.network.append(now()-start)
            answer = encoded([line,status])
            self.remote.fences.update(raw+answer)
            self.write(answer)
            self.flush()
            self.stage += 1
        self.seen += 1
        return self.stream.readline(n)


class Prepaid(Frozen):
    def __init__(self,mode,ids,io=None):
        super().__init__(mode,ids,io)
        self.network = []
        self.fences = sha256()
        self.open = None

    def wire(self,stream,slot):
        require(len(self.network)==slot*2 and self.open is None,"previous settlement")
        return Gate(self,stream,slot)

    def reserve(self,slot,action):
        require(self.open is None and len(self.times)==slot*10 and 0<=slot<8,"reserve")
        first = form(self.ids,slot,6)+action
        expected = plan(self.ids,slot,first)
        reply = self.call(["book",self.mode,slot,first])
        require(isinstance(reply,list) and len(reply)==5,"bill shape")
        bits = reply[-1]
        exact(reply[:4],["paid",*evidence(self.mode,slot,expected,bits)],"payment")
        self.open = slot,action
        self.expected,self.bits,self.actions = expected,bits,[]

    def ask(self,index,line,stop):
        start = now()
        require(not stop and type(index)==int and index==len(self.times)<80,"sequence")
        slot,j = divmod(index,10)
        require(self.open is not None and self.open[0]==slot and line==self.expected[j],"action drift")
        self.actions.append(line)
        self.times.append(now()-start)
        return self.bits[j],"new"

    def confirm(self,slot,action):
        require(self.open==(slot,action) and self.actions==self.expected and len(self.actions)==10,"completion")
        key = evidence(self.mode,slot,self.actions,self.bits)
        exact(self.call(["observed",*key]),["accepted",*key],"acknowledgment")
        self.open = None

    def summary(self):
        require(len(self.network)==16 and self.open is None,"all panels")
        return dict(fences=self.fences.hexdigest(),exchange_ns=self.network)


if __name__=="__main__":
    os.umask(0o077)
    if os.isatty(0):
        import tty
        tty.setraw(0)
    role,folder,*args = sys.argv[1:]
    root = Path(folder)
    require(not (root/"observed").exists() and not (root/"failure").exists(),"existing result")
    if role=="B":
        require(not args,"B arguments")
        book(root)
    else:
        require(role=="AC" and len(args)==1,"AC arguments")
        experiment(root,Path(args[0]).resolve(),Prepaid,prepaid=True)
