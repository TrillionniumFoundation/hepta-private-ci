"""Finite conditional laws with a shared set of feasible paths and integer charges."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from scale_audit import check


PIN = "87c73dcac85b265f72e078a729961de893de1f655a28fcd37766059a4ac20e46"
BAD = 2**64-1
MAXIMUM = 10**6
PAY = 10**9


class Guard:
    def __init__(self,folder):
        self.fds = []
        self.calls = Counter()
        try:
            self.library = mapped(folder,PIN,"tvstop",self.fds)
            check(set(self.library)=={"crossing","debit","stop_if"})
        except Exception:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def invoke(self,key,*args):
        check(all(type(x)==int and 0<=x<=BAD for x in args))
        self.calls[key] += 1
        return self.library[key](*args)

    def audit(self,mass,parent,terminal,radius,base=1,proposal=4):
        # Input is a complete, coupled path law. Include feasible zero-mass paths.
        check(0<len(mass)==len(parent)==len(terminal)<=512)
        check(all(type(x)==int and x>=0 for x in mass))
        check(all(type(x)==int and abs(x)<=PAY for x in (*parent,*terminal)))
        total = sum(mass)
        check(type(radius)==int and 0<=radius<=total and 0<total<=MAXIMUM)
        check(type(base)==type(proposal)==int and base in (1,2,3) and proposal in (0,4,5))
        law = list(zip(mass,parent,terminal,strict=True))
        points = []
        for x in sorted(set(parent)|set(terminal)):
            u = sum(w for w,b,c in law if b<=x<c)
            d = sum(w for w,b,c in law if c<=x<b)
            possible = int(any(c<=x<b for _,b,c in law))
            decision = self.invoke("crossing",u,d,possible,radius,total)
            check(decision in (0,1))
            points.append([x,u,d,possible,decision])
        g = [c-b for _,b,c in law]
        raw = sum(m*v for m,v in zip(mass,g,strict=True))
        least = min(g)
        left = radius
        fee = 0
        for v,w in sorted(zip(g,mass,strict=True),reverse=True):
            if not left or v==least:
                break
            take = min(w,left)
            if take:
                fee = self.invoke("debit",take,v-least,fee)
                check(fee!=BAD)
                left -= take
        ok = int(all(p[-1] for p in points))
        # Nonpositive raw gains can never qualify after a nonnegative debit.
        act = self.invoke("stop_if",base,proposal,ok,max(raw,0),fee)
        check(act in (base,proposal))
        return dict(points=points,ordered=ok,raw=raw,worst=raw-fee,total=total,action=act)

    def choose(self,law,base,proposal):
        if type(base)!=int or base not in (1,2,3) or type(proposal)!=int or proposal not in (0,4,5):
            return base
        try:
            return self.audit(*law,base=base,proposal=proposal)["action"]
        except (ValueError,AssertionError,RuntimeError,TypeError,OverflowError):
            return base
