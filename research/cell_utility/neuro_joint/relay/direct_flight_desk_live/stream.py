"""Unframed local byte streams, one reliable ordered direction at a time."""
from math import comb
import socket
from ..direct_flight.simulator import check
from ..direct_flight.run import tick,elapsed
from ..direct_flight_ipc.channel import Lane
from ..direct_flight_phase.command import read_command
from ..direct_flight_phase.stream import Capture,after
from ..direct_flight_meter.codec import BASE,SUPPORT
from ..direct_flight_half.codec import MARKER
from ..direct_flight_windowcode.codec import frame,decode
from ..direct_flight_desk.wire import Confirmation,recover,resolve,schedule


def read_item(i,t,up,edges,due,read):
    first = read(1)
    if first==b"\xff":
        return read_command(i,t,up,Capture(b"",read).get)
    cursor = Capture(first,read)
    b = cursor.get(1)[0]
    if b==MARKER:
        bits = int.from_bytes(cursor.get(2),"big")
        check(32768<bits<=32768+1023,"charge header")
        n = bits-32768
        cursor.get(8*(n>>9)+4*(n&511) if up else 8*n)
        b = cursor.get(1)[0]
    elif b>MARKER:
        cursor.get(8 if b==MARKER+1 else 5)
        b = cursor.get(1)[0]
    if b>=BASE:
        check(t%12 and b<=BASE+3,"price")
        if b<=BASE+2:
            cursor.get(3 if b==BASE+2 else 2)
        else:
            first = cursor.get(1)[0]
            n,width = 1+(first>>3),16 if first&4 else 12
            check(n>1,"extended count")
            length = (6+(comb(32,n)-1).bit_length()+n*width+7)//8
            cursor.get(length-1)
        b = cursor.get(1)[0]
    check(b<BASE,"support")
    mask,_ = SUPPORT.receive(t,after(b,cursor.get))
    raw = bytes(cursor.raw)
    if not t%12:
        check(raw==SUPPORT.encode(t,mask),"terminal support")
        return "data",(),{},{},mask
    decoded = decode(t,edges,up,raw,due)
    check(decoded[3]==mask,"same support")
    return ("data",*decoded)


class MissingStatus(Exception):
    pass


class Wire(Lane):
    def __init__(self,stream,i,j,work,mode):
        super().__init__(stream,i,j)
        self.i = i or j
        self.mode,self.work = mode,work
        self.count["map"] = [0,0]
        self.status = Confirmation(mode!="now")
        self.tail = b""
        self.address_ns = [0,0]
        self.questions = self.acks = self.invitations = 0

    def data(self,t,bids,mask):
        parts,answers,full = bids
        if t%12:
            raw = frame(t,self.work.edges,bool(self.local),parts,answers,full,mask,self.work.next[t])
        else:
            check(not any(bids),"no final price")
            raw = SUPPORT.encode(t,mask)
        self.ledger.propose(t)
        self.price += len(raw)-len(SUPPORT.encode(t,mask))
        if not self.local:
            self.invitations += len(parts)
        if self.tail and self.mode=="abort":
            self.write("support",raw)
            self.stream.shutdown(socket.SHUT_WR)
            raise MissingStatus()
        self.acks += len(self.tail)
        self.write("support",raw+self.tail)
        self.tail = b""

    def get(self,t):
        msg = read_item(self.i,t,not self.local,self.work.edges,self.work.next[t],self.read)
        if msg[0]=="data":
            if self.status.due is not None:
                check(self.local==1 and self.status.due==t,"scheduled receipt")
                try:
                    status = self.read(1)
                except EOFError as exc:
                    raise EOFError("missing scheduler confirmation") from exc
                self.status.accept(t,status)
            self.ledger.accept(t)
        return msg

    def send_map(self,t,bids,public):
        if self.local!=1 or self.mode=="full" or not t%12:
            return
        # Public contains earlier prices too, so take only this next window.
        _,reply,full = bids
        own = reply|full
        lower = {k:v for k,v in public.items() if k in self.work.next[t] and v<own.get(k,1<<64)}
        active = recover(full,reply,lower)
        if not active:
            return
        start = tick()
        self.status.open(t)
        raw = schedule(t,active,self.work.tables[(t-1)//12],"next")
        self.write("map",raw)
        if self.mode=="now":
            self.status.accept(t,self.read(1))
        self.record_time(start)

    def resolve(self,t,final):
        check(self.local==0 and self.i==1 and self.mode!="full" and final,"directory")
        start = tick()
        packet = self.read(1+(3*len(final)+7)//8)
        targets,status = resolve(t,final,None if self.mode=="loss" else packet,False)
        self.questions += 1
        if self.mode=="now":
            self.write("map",status)
            self.acks += 1
        else:
            check(not self.tail,"one waiting status")
            self.tail = status
        self.record_time(start)
        return targets

    def record_time(self,start):
        w,c = elapsed(start)
        self.address_ns[0] += w
        self.address_ns[1] += c

    def close(self,context):
        self.status.end()
        check(not self.tail and self.questions==self.acks,"all statuses sent")
        row = super().close(context)
        row.update(acks=self.acks,confirmed=self.status.confirmed,delivered=self.status.delivered,
                   queries=self.questions,invitations=self.invitations)
        return row
