"""Settle a full panel of actual, unlabelled terminal outputs. Check every replay."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from time import monotonic_ns as now

from cache_tasks import encoded,require
from settle_panel import Frozen,account,evidence,exact
from settle_payer import ask
from settle_split import experiment,receive,record,send
from settle_store import Store,form,token


def valid(text):
    return type(text)==str and re.fullmatch("[a-f0-9]{64}",text) and text!="0"*64


def unpack(query,ids,mode,slot):
    require(type(query)==list and len(query)==6,"panel width")
    exact(query[:3],["outputs",mode,slot],"panel scope")
    flags,stamp,pin = query[3:]
    require(type(flags)==str and re.fullmatch("[01]{10}",flags) and valid(stamp),"output identity")
    words = ["read" if b=="1" else "abstain" for b in flags]
    require(len(set(words[::2]))==1 and words[1::2]==["abstain"]*5,"nonstationary")
    actions = [form(ids,slot,6+j)+word for j,word in enumerate(words)]
    require(pin==token(encoded([mode,slot,actions,stamp])),"observed assignment")
    return actions,stamp


def settle(root,*,reader=None,panels=False):
    info = json.loads((root/"assignment").read_bytes())
    require(list(info["pins"])==["B"] and not any((root/k).exists() for k in "AC"),"B only")
    ids,mode = info["ids"],info["mode"]
    pin,folder = info["pins"]["B"],root/"B"
    channel = sha256()
    timings,stamps = [],[]
    from settle_group import Group
    if reader is None:
        def reader(i,s):
            return ask(folder,pin,i,s)[0]
    factory = Group if panels else Store
    with closing(factory(folder,pin,reader)) as payer:
        send(["ready","B",mode])
        for slot in range(8):
            query = receive()
            start = now()
            actions,stamp = unpack(query,ids,mode,slot)
            require(stamp not in stamps,"reused panel")
            stamps.append(stamp)
            if panels:
                bits,status = payer.settle(slot,actions)
                require(status=="new","duplicate panel")
            else:
                bits = []
                for j,line in enumerate(actions):
                    hit,status = payer.score(10*slot+j,line)
                    require(status=="new","duplicate")
                    bits.append(hit)
            key = [*evidence(mode,slot,actions,bits),stamp]
            reply = ["scored",*key,bits]
            account(channel,query,reply)
            timings.append(now()-start)
            send(reply)
            proof = receive()
            start = now()
            exact(proof,["replayed",*key],"replay proof")
            reply = ["verified",*key]
            account(channel,proof,reply)
            timings.append(now()-start)
            send(reply)
    exact(receive(),["close",mode],"close")
    record(root,dict(mode=mode,role="B",channel=channel.hexdigest(),service_ns=timings,stamps=stamps))
    send(["done","B",mode,channel.hexdigest()])


class Gate:
    def __init__(self,remote,stream,slot):
        self.remote,self.stream,self.slot = remote,stream,slot
        self.seen = 0

    def write(self,data):
        return self.stream.write(data)

    def flush(self):
        self.stream.flush()

    def read(self,n):
        require(self.seen==19 and self.remote.open is None,"unfinished session")
        return self.stream.read(n)

    def readline(self,n):
        if self.seen in (7,17):
            first = self.seen==7
            for _ in range(10 if first else 1):
                raw = self.stream.readline(n)
                require(raw.endswith(b"\n") and len(raw)<n,"frame")
                line = raw[:-1].decode("ascii")
                if first:
                    self.remote.observe(self.slot,line)
                else:
                    self.remote.confirm(self.slot,line)
                answer = encoded([line,"observed" if first else "verified"])
                self.remote.fences.update(raw+answer)
                self.write(answer)
                self.flush()
        self.seen += 1
        return self.stream.readline(n)


class Observed(Frozen):
    def __init__(self,mode,ids,io=None):
        super().__init__(mode,ids,io)
        self.network,self.rows,self.stamps = [],[],[]
        self.fences = sha256()
        self.receipts = set()
        self.open = None

    def wire(self,stream,slot):
        require(len(self.network)==slot*2 and self.open is None and len(self.rows)==10*slot,
                "previous settlement")
        return Gate(self,stream,slot)

    def exchange(self,query):
        start = now()
        answer = self.call(query)
        self.network.append(now()-start)
        return answer

    def observe(self,slot,line):
        n,j = divmod(len(self.rows),10)
        require(self.open is None and type(slot)==int and 0<=slot==n<8 and
                len(self.times)==10*n and len(self.network)==2*n,"observation order")
        head,_,receipt = line.rpartition(" ")
        word = head.rsplit(" ",1)[-1]
        require(valid(receipt) and receipt not in self.receipts,"observation receipt")
        require(word in ("read","abstain") and head=="O"+form(self.ids,slot,j+6)[1:]+word,"output")
        self.receipts.add(receipt)
        self.rows.append(line)
        if j!=9:
            return
        batch = self.rows[-10:]
        expected = ["S"+v[1:].rsplit(" ",1)[0] for v in batch]
        flags = "".join("1" if v.endswith(" read") else "0" for v in expected)
        stamp = token(encoded(batch))
        key = token(encoded([self.mode,slot,expected,stamp]))
        query = ["outputs",self.mode,slot,flags,stamp,key]
        require(unpack(query,self.ids,self.mode,slot)==(expected,stamp),"packing")
        reply = self.exchange(query)
        require(type(reply)==list and len(reply)==6,"panel result")
        bits = reply[-1]
        exact(reply[:-1],["scored",*evidence(self.mode,slot,expected,bits),stamp],"settlement")
        self.stamps.append(stamp)
        self.open,self.expected,self.bits,self.actions = slot,expected,bits,[]

    def ask(self,index,line,stop):
        start = now()
        require(not stop and type(index)==int and index==len(self.times)<80,"sequence")
        slot,j = divmod(index,10)
        require(self.open==slot and self.expected[j]==line,"replay drift")
        self.actions.append(line)
        self.times.append(now()-start)
        return self.bits[j],"new"

    def confirm(self,slot,line):
        require(type(slot)==int and self.open==slot and len(self.actions)==10 and
                self.actions==self.expected,"incomplete replay")
        row = self.ids[slot]
        word = self.actions[0].split()[-1]
        require(line==f"V {slot} {row[3]} {row[7]} {word} abstain","replay assignment")
        key = [*evidence(self.mode,slot,self.actions,self.bits),self.stamps[slot]]
        exact(self.exchange(["replayed",*key]),["verified",*key],"replay response")
        self.open = None

    def summary(self):
        require(len(self.network)==16 and len(self.times)==len(self.receipts)==80 and
                self.open is None and len(self.stamps)==8,"all panels")
        return dict(fences=self.fences.hexdigest(),exchange_ns=self.network,
                    observations=self.rows,stamps=self.stamps)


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
        settle(root)
    else:
        require(role=="AC" and len(args)==1,"AC arguments")
        experiment(root,Path(args[0]).resolve(),Observed,observed=True)
