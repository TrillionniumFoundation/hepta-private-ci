from hashlib import sha256
from io import BytesIO
from math import comb
from pathlib import Path
import socket
import sys,json
from ..direct_flight.simulator import check,encode
from ..direct_flight_hintcode.codec import frame
from ..direct_flight_ipc.channel import next_item,PAIR
from ..direct_flight_evidence.evidence import WORD,BIT
from ..direct_flight_meter.codec import SUPPORT
from ..direct_flight_farecode.codec import CODES
from .command import masks,issue,receipt,response,Pending,END
from .stream import item

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","__init__.py","stream.py","command.py","run.py","test_phase.py",
         "../direct_flight_ipc/channel.py","../direct_flight_hintcode/codec.py",
         "../direct_flight_farecode/codec.py","../direct_flight_meter/codec.py",
         "../direct_flight_hint/wire.py","../direct_flight_half/codec.py")
EDGES = {i:(1,2) for i in range(128)}


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def collision():
    half = (2,0,0,1,0,256)
    raw,_ = frame(1,EDGES,True,True,[half],{}, {},1)
    stream = BytesIO(raw)
    _,e = next_item(stream.read,1)
    k,v = PAIR.unpack(stream.read(PAIR.size))
    check((e,k,v)==(1,0,16777217),"legacy collision")
    fresh = item(1,1,True,"partial",EDGES,BytesIO(raw).read)
    check(fresh==("data",(half,),{}, {},1),"new frame")
    return dict(prefix=raw[:8].hex(),legacy=[e,k,v],actual=list(half))


def domain():
    totals = dict.fromkeys(("decision","invite","request","result"),0)
    for i in range(1,8):
        check(len(masks(i))==1+7+comb(7,2),"all seller masks")
        for e in range(4608):
            t = 1+e//32
            if e%8==i:
                commands = [("decision",e,x) for x in masks(i)]
                commands.append(("request",e,e%384,4294967294))
            else:
                commands = [("invite",e,e%384,4294967294),("result",e,0),("result",e,1)]
            for c in commands:
                raw = issue(i,t,*c)
                check(len(raw)==(8 if c[0] in ("invite","request") else 3),"length")
                selected = item(i,t,c[0]=="request","partial",EDGES,BytesIO(raw).read)
                check(selected==c and not raw.startswith(END),"exact domain")
                totals[c[0]] += 1
    check(list(totals.values())==[7*576*29,7*576*7,7*576,7*576*7*2],"counts")
    return totals


def roundtrip(family):
    a,b = socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
    i,t = 1,9
    buyer,seller = 257,258
    mask = (1<<384)-1
    if family=="partial":
        half = (2,0,0,60,30,100)
        up,_ = frame(t,EDGES,True,True,[half],{9:60},{7:62},mask)
        down,_ = frame(t,EDGES,True,False,[half],{},{5:49},1)
        expected = [("data",(half,),{9:60},{7:62},mask),("data",(half,),{},{5:49},1)]
    else:
        c = CODES[family]
        u = {3:c.project(3,25)}
        v = {2:c.project(2,26),4:c.project(4,44)}
        up = c.prefix(u)+SUPPORT.encode(t,mask)
        down = c.prefix(v)+SUPPORT.encode(t,1)
        expected = [("data",(),{},u,mask),("data",(),{},v,1)]
    lengths = []
    def send(s,raw):
        s.sendall(raw)
        lengths.append(len(raw))
    def receive(stream,direction):
        return item(i,t,direction,family,EDGES,lambda n:stream.recv(min(n,2)))
    try:
        a.settimeout(5)
        b.settimeout(5)
        local = Pending(i,t,buyer)
        send(a,issue(i,t,"request",buyer,0,100))
        a.sendall(up)
        check(receive(b,True)==("request",buyer,0,100),"request")
        check(receive(b,True)==expected[0],"upload")
        send(b,issue(i,t,"invite",seller,7,62))
        local.take(receive(a,False))
        send(a,BIT.pack(seller,1))
        check(response(seller,b.recv(3,socket.MSG_WAITALL))==1,"accept")
        send(b,WORD.pack(seller))
        receipt(seller,a.recv(2,socket.MSG_WAITALL))
        local.finish_reply(seller,1)
        send(b,issue(i,t,"result",seller,1))
        local.take(receive(a,False))
        send(a,WORD.pack(seller))
        receipt(seller,b.recv(2,socket.MSG_WAITALL))
        local.finish_reply(seller)
        send(b,issue(i,t,"decision",buyer,12))
        local.take(receive(a,False))
        send(a,WORD.pack(buyer))
        receipt(buyer,b.recv(2,socket.MSG_WAITALL))
        send(a,BIT.pack(buyer,1))
        check(response(buyer,b.recv(3,socket.MSG_WAITALL))==1,"fulfilled")
        send(b,WORD.pack(buyer))
        b.sendall(down)
        receipt(buyer,a.recv(2,socket.MSG_WAITALL))
        local.finish_reply(buyer,1)
        local.complete()
        check(receive(a,False)==expected[1],"correction")
        a.sendall(SUPPORT.encode(144,0)+END)
        check(item(i,144,True,family,EDGES,b.recv)==("data",(),{}, {},0),"last support")
        check(item(i,144,True,family,EDGES,b.recv,True)==("end",),"end")
        check(sum(lengths)==36 and len(lengths)==10,"controls")
    finally:
        a.close()
        b.close()
    return [len(up),len(down),sum(lengths),len(lengths)]


def run():
    return dict(source=lock(),collision=collision(),domain=domain(),
                sockets={k:roundtrip(k) for k in ("partial",*CODES)})


if __name__=="__main__":
    print(encode(run() if len(sys.argv)==1 else lock()).decode())
