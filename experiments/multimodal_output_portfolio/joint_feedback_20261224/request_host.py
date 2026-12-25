"""Single-use synchronous binder for learning_orders.rs. Does not load targets or model code."""
import os
from pathlib import Path
from time import perf_counter_ns

from request_book import (sha256,numbers,native,sense,check,Output,Book,FIRST,FEES,DEN,ABSENT,
                          SEND,MUTE,PENDING)


def exact(sock,n):
    buf=b""
    while len(buf)<n:
        part=sock.recv(n-len(buf))
        check(bool(part),"missing acknowledgement")
        buf+=part
    return buf


class Wire:
    def __init__(self,stack,base):
        self.active=False
        self.events=[]
        def start(k):
            return stack.enter_context((base/k).open("rb",buffering=0)).fileno()
        self.fd=[start("first79.bin")]+[start("beat79-%d.bin"%t) for t in (1,2,3)]+[start("paid79.bin")]

    def read(self,t,i):
        check(0<=t<=4 and 0<=i<84 and (t<3 or self.active is True),"not released")
        n=FIRST.size if t==0 else 1
        v=os.pread(self.fd[t],n,i*n)
        check(len(v)==n,"missing row")
        self.events.append((t,i))
        return FIRST.unpack(v) if t==0 else v[0]


class Dispatch:
    def __init__(self,wire,book,transition,force=False):
        self.wire=wire
        self.book=book
        self.transition=transition
        self.force=force
        self.results=[]
        self.closed=False
        self.elapsed=[]
        self.waited=[]

    def admit(self,*args):
        value=self.transition(*args)
        check(sense(*args)==value and value<2048,"transition")
        return value

    def deliver(self,peer):
        # Fail permanently on any malformed or interrupted transaction in this test.
        check(not self.closed and not self.wire.active,"session closed")
        self.closed=True
        i=len(self.results)
        check(i<84 and exact(peer,2)==bytes((1,i)),"request index")
        start=perf_counter_ns()
        events=len(self.wire.events)
        t0,*initial=self.wire.read(0,i)
        output=Output(self.book,initial)
        output.add(t0)
        output.add(self.wire.read(1,i))
        token=self.wire.read(2,i)
        gate=output.u*32+token
        fee=FEES[i%len(FEES)]
        buy=0 if self.force else self.book.order(fee,gate)
        decision=bytes((i,buy))
        state=self.admit(DEN,fee,buy,ABSENT)
        check(state==(PENDING+DEN-fee if buy else MUTE+DEN),"balance")
        contact=perf_counter_ns()
        peer.sendall(decision)
        ack=exact(peer,3)
        check(ack==b"\x02"+decision and peer.recv(1)==b"","confirmation")
        confirmed=perf_counter_ns()
        self.wire.active=True
        sent=0
        b=ABSENT
        try:
            if buy:
                measured=self.wire.read(4,i)
                check(measured<4,"paid value")
                sent=self.book.forward(fee,gate,measured)
                state=self.admit(state,0,sent,measured)
                if sent:
                    b=measured
            balance=state-(SEND if sent else MUTE)
            check(balance==DEN-buy*fee,"settlement")
            output.add(token,b)
            output.add(self.wire.read(3,i),b)
        finally:
            self.wire.active=False
        expected=[0,1,2]+([4] if buy else [])+[3]
        check(self.wire.events[events:]==[(k,i) for k in expected],"read order")
        record=dict(index=i,fee=fee,buy=buy,sent=sent,retained=balance,initial=initial,rows=output.rows)
        self.results.append(record)
        self.elapsed.append(perf_counter_ns()-confirmed+contact-start)
        self.waited.append(confirmed-contact)
        peer.sendall(decision)
        self.closed=len(self.results)==84

    def settle(self):
        check(len(self.results)==84 and self.closed,"incomplete")
        payments=[0]*6
        signals=[0]*6
        for i,x in enumerate(self.results):
            payments[i%6]+=x["buy"]
            signals[i%6]+=x["sent"]
        paid=sum(payments)
        check(len(self.wire.events)==84*4+paid,"read count")
        return dict(n=84,bought=payments,sent=signals,paid_reads=paid,prefix_reads=4*84,
            retained=sum(x["retained"] for x in self.results),ack=84,
            prediction_hash=sha256(numbers(self.results)).hexdigest(),trace_hash=sha256(numbers(self.wire.events)).hexdigest(),
            dispatch_ns=sum(self.elapsed),slowest_ns=max(self.elapsed),wait_ns=sum(self.waited),
            settlement_calls=84+paid,force=self.force)


def serve(listener,state):
    listener.settimeout(90)
    for _ in range(84):
        sock,_=listener.accept()
        with sock:
            sock.settimeout(5)
            state.deliver(sock)
    return state.settle()


def start(stack,folder,lib,sha,force=False):
    return Dispatch(Wire(stack,Path(folder)),Book(Path(folder)/"orders79.xz"),native(lib,sha),force)
