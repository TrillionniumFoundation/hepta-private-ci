"""A frozen, prepaid B panel for constant binary heads. Two crossings per slot."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns as now

from cache_tasks import encoded,require
from settle_payer import ask
from settle_split import experiment,receive,record,send
from settle_store import Store,form,token


def plan(ids,slot,first):
    key = first.rsplit(" ",1)[-1]
    require(key in ("read","abstain") and first==form(ids,slot,6)+key,"first observed action")
    return [form(ids,slot,i)+(key if i%2==0 else "abstain") for i in range(6,16)]


def evidence(mode,slot,actions,bits):
    require(type(bits)==list and len(bits)==len(actions)==10 and
            all(type(b)==int and b in (0,1) for b in bits),"ten scores")
    for j in range(0,10,2):
        require((bits[j]==bits[j+1])==(actions[j].endswith(" abstain")),"binary pair")
    return [mode,slot,token(encoded([mode,slot,actions,bits]))]


def exact(a,b,why):
    require(encoded(a)==encoded(b),why)


def account(channel,query,response):
    channel.update(encoded(query))
    channel.update(encoded(response))


def book(root):
    info = json.loads((root/"assignment").read_bytes())
    require(list(info["pins"])==["B"] and not any((root/k).exists() for k in "AC"),"B only")
    ids,mode = info["ids"],info["mode"]
    pin,folder = info["pins"]["B"],root/"B"
    channel = sha256()
    timings = []
    with closing(Store(folder,pin,lambda i,s:ask(folder,pin,i,s)[0])) as payer:
        send(["ready","B",mode])
        for slot in range(8):
            query = receive()
            start = now()
            require(isinstance(query,list) and len(query)==4,"booking")
            exact(query[:3],["book",mode,slot],"booking identity")
            actions = plan(ids,slot,query[3])
            bits = []
            for j,line in enumerate(actions):
                hit,status = payer.score(10*slot+j,line)
                require(status=="new","duplicate")
                bits.append(hit)
            key = evidence(mode,slot,actions,bits)
            response = ["paid",*key,bits]
            account(channel,query,response)
            timings.append(now()-start)
            send(response)
            proof = receive()
            start = now()
            exact(proof,["observed",*key],"observed panel")
            reply = ["accepted",*key]
            account(channel,proof,reply)
            timings.append(now()-start)
            send(reply)
    exact(receive(),["close",mode],"end")
    record(root,dict(mode=mode,role="B",channel=channel.hexdigest(),service_ns=timings))
    send(["done","B",mode,channel.hexdigest()])


class Frozen:
    def __init__(self,mode,ids,io=None):
        self.mode = mode
        self.ids = ids
        self.channel = sha256()
        self.times = []
        self.io = io
        self.actions = []

    def call(self,query):
        if self.io is None:
            send(query)
            response = receive()
        else:
            response = self.io(query)
        account(self.channel,query,response)
        return response

    def ask(self,index,line,stop):
        start = now()
        require(not stop and type(index)==int and index==len(self.times)<80,"sequence")
        slot,j = divmod(index,10)
        if j==0:
            self.expected = plan(self.ids,slot,line)
            quote = self.call(["book",self.mode,slot,line])
            require(isinstance(quote,list) and len(quote)==5,"bill")
            self.bits = quote[4]
            exact(quote[:4],["paid",*evidence(self.mode,slot,self.expected,self.bits)],"payment")
            self.actions = []
        require(line==self.expected[j],"action drift")
        self.actions.append(line)
        if j==9:
            key = evidence(self.mode,slot,self.actions,self.bits)
            exact(self.call(["observed",*key]),["accepted",*key],"acknowledgment")
        self.times.append(now()-start)
        return self.bits[j],"new"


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
        experiment(root,Path(args[0]).resolve(),Frozen)
