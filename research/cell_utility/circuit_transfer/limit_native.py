"""Session-local host for two bounded HIA kernels. No tool authority or remote state."""
from pathlib import Path
import struct
from limit_hia import ASK,POST,ask,post,check,compile_head
from prefix_cell import BUDGET,NONE


def build(hia,compiler,work):
    pair = []
    meta = {}
    for name,fn in (("ask",ask),("post",post)):
        sub = work/name
        sub.mkdir()
        native,meta[name] = compile_head(hia,compiler,sub,1,generator=lambda _:fn())
        pair.append(native)
    return tuple(pair),meta


def frame(words):
    return struct.pack("<%dI"%len(words),*words)


def invoke(model,words,n):
    status,body = model.call(frame(words),4*n)
    check(status==0,"rejected native message "+str(status))
    return struct.unpack("<%dI"%n,body)


class Local:
    def __init__(self,pair,prior,horizon):
        check(horizon in (300,500) and len(prior)==50,"scope")
        self.ask,self.post = pair
        self.K = horizon
        self.k = horizon//20
        self.rows = []
        for d,row in prior:
            check(1<=d<=266000 and len(row)==10,"trained sources")
            a = [34*d+z for z in row]
            check(all(0<=y<=231*d for y in a),"prior")
            self.rows.append((d,a))
        self.n = self.denials = 0
        self.load = [0]*10
        self.gain = [0]*10
        self.loss = [0]*self.k
        self.balance = BUDGET
        self.pending = self.last_offer = NONE

    def request(self,i,b):
        check(self.pending==NONE and self.n<self.K,"pending or exhausted")
        check(type(i) is int and type(b) is int and 0<=i<10 and 0<=b<5,"observation")
        d,a = self.rows[5*i+b]
        words = [ASK,self.n+1,i,d,self.balance,self.loss[-1]]
        for triple in zip(a,self.load,self.gain):
            words.extend(triple)
        before,after = invoke(self.ask,words,2)
        check(0<=before<=10 and after in (before,10),"action")
        self.n += 1
        self.last_offer = before if before<10 else NONE
        self.pending = after if after<10 else NONE
        self.denials += before!=after
        return self.pending

    def reply(self,turn,j,y,c):
        who = self.pending
        check(who!=NONE and all(type(z) is int and 0<=z<2**32 for z in (turn,j,y,c)),"receipt")
        words = [POST,self.n,turn,who,j,y,c,self.load[who],self.gain[who],self.balance,self.k]+self.loss
        count,value,rem,*loss = invoke(self.post,words,3+self.k)
        self.load[who],self.gain[who] = count,value
        self.balance,self.loss = rem,loss
        self.pending = NONE
