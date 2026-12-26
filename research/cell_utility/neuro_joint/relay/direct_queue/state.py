"""Route by exact scalar posterior, checking the normalized gradient recurrence."""
from collections import defaultdict
from fractions import Fraction as F
from ..direct_repeated.study import IDS,check,ranking


class State:
    def __init__(self,prior):
        self.start_mass = 2 if prior is None else 1
        self.initial = [F(1)]*3 if prior is None else list(prior)
        self.count = [0]*3
        self.success = [0]*3
        self.mean = [s/self.start_mass for s in self.initial]
        self.local = defaultdict(lambda:[[0,0,F(0)] for _ in IDS])

    def action(self,key):
        scores = []
        for i in IDS:
            a,b = self.initial[i]+self.success[i],self.start_mass+self.count[i]
            extra = (0,0,F(0)) if key is None else self.local[key][i]
            n,s,mu = extra
            closed = (a+s)/(b+n)
            gradient = (b*self.mean[i]+n*mu)/(b+n)
            check(gradient==closed,"readout")
            scores.append(gradient)
        return ranking(scores)[0]

    def observe(self,key,i,z):
        check(i in IDS and z in (0,1),"reported choice")
        self.count[i] += 1
        self.success[i] += z
        b = self.start_mass+self.count[i]
        self.mean[i] -= (self.mean[i]-z)/b
        check(self.mean[i]==(self.initial[i]+self.success[i])/b,"global mean")
        if key is not None:
            n,s,mu = self.local[key][i]
            mu -= (mu-z)/(n+1)
            self.local[key][i] = [n+1,s+z,mu]
            check(mu==F(s+z,n+1),"local mean")


def announce(seq,i):
    check(0<=seq<10000 and i in IDS,"request")
    return (3*seq+i).to_bytes(2,"big")


def confirm(request,z):
    seq,i = divmod(int.from_bytes(request,"big"),3)
    check(announce(seq,i)==request and z in (0,1),"feedback")
    return (6*seq+2*i+z).to_bytes(2,"big")


def receive(request,reply):
    code,z = divmod(int.from_bytes(reply,"big"),2)
    check(request==code.to_bytes(2,"big") and confirm(request,z)==reply,"receipt")
    return z
