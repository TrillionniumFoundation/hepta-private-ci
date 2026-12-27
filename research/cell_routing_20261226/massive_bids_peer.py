"""One local voter, using published integer summaries and only its own development slice."""
from base64 import b64decode
from hashlib import sha256
import json
from math import fsum,sqrt
from pathlib import Path
from struct import iter_unpack
import sys
from time import perf_counter_ns as clock
import zlib

from collect_kernel import Kernel,need
from massive_peer import GRAM,PACK,TRI,assignment,body,check,combine,decode,encode,read_scope,stamp

FRAMES = ["46762498886832d9bd6bed3c99356f2265b245e1d2b76a466b3f3b6c2f182c0d","5e57c173e33e7df932a852a5fe09db8b832d05b80046021bd7c0f6079499ce41","11ff120191c6a6af89aac715e65b7b2c5dc72e1f4995a4a0918901dd881e84e7","e3eb1f83c4efd16c818431755b527640637d7079f4af6fed9efc52414cf444b6"]
DEV = ["735a2c0707bdeb115765431e6d7fd7181782c8e00079c990eef3d04571addf4f","d5ae7a86ed98c0825fdfd2deacc6509deb257938165b4048944746f4c0b6de29","41d9ddafa4123599320d45f307994caa9b09a02f08fccf4413dfe8adc6c339a0","3208628caf35fa96f1dbb077d0f9356764cab8944fc1d4c23f2ed72eafe65e9e"]
TERMS = "8f767f2c2f5721485e24ab8977df61ef9d7ad86f296bad7b47c4e42f595012cd"
SESSION = stamp(["bid_v1",FRAMES,DEV,TERMS,64,2,1,2,1])


def dot(a,b):
    return fsum(x*y for x,y in zip(a,b,strict=True))


def chol(state):
    matrix = [[0]*64 for _ in range(64)]
    for (i,j),v in zip(TRI,state[:GRAM],strict=True):
        matrix[i][j] = v
        matrix[j][i] = v
    out = []
    for i,row in enumerate(matrix):
        l = []
        for j in range(i):
            l.append((row[j]-dot(l,out[j][:j]))/out[j][j])
        out.append(l+[sqrt(row[i]+64*31*31-dot(l,l))])
    return out


def solve(a,b):
    y = []
    for i,r in enumerate(a):
        y.append((b[i]-dot(r[:i],y))/r[i])
    for i in reversed(range(64)):
        y[i] = (y[i]-fsum(a[j][i]*y[j] for j in range(i+1,64)))/a[i][i]
    return y


def choose(rows,weights):
    def best(q):
        return max(range(60),key=lambda j:dot(q,weights[j])-j/10**10)
    return [best(q) for q in rows]


def act(state,n,test,prior,initial):
    present = check(state,n)
    lower = chol(state)
    def column(j,p):
        start = GRAM+64*j
        rhs = [state[start+i]+64*31*31*v for i,v in enumerate(p)]
        return solve(lower,rhs)
    fit = [column(j,p) for j,p in enumerate(prior)]
    guess = choose(test,fit)
    return [b if present[a] and present[b] else a for a,b in zip(initial,guess,strict=True)]


class Station:
    def __init__(self,work):
        part = read_scope(work/"local.json")["e"]
        i,scope,rows = assignment(part,"e")
        self.i = i
        package = read_scope(work/"dev.json")
        raw = zlib.decompress(b64decode(package["packed"],validate=True))
        need(len(raw)==118*64 and i==package["peer"] and
             sha256(raw).hexdigest()==DEV[i]==package["raw"],"development")
        records = list(iter_unpack("<64b",raw))
        self.test = [r[:-1]+(31,) for r in records]
        self.gold = [r[-1] for r in records]
        terms = read_scope(work/"residual_terms.json")
        need(stamp(terms)==TERMS,"terms")
        self.prior = [[v/(62*sqrt(dot(t,t))) for v in t]+[0.] for t in terms]
        self.initial = choose(self.test,self.prior)
        packets = [zlib.decompress(b64decode(s,validate=True)) for s in read_scope(work/"frames.json")]
        need([sha256(p).hexdigest() for p in packets]==FRAMES and
             packets[i]==encode(i,"e",scope,rows)[0],"frames")
        self.local = [decode(p,j,"e",scope) for j,p in enumerate(packets)]
        self.kernel = Kernel(work)
        self.calls = 0

    def change(self,current,j,sign):
        n,total = current
        m,state = self.local[j]
        merged = combine(self.kernel,total,state,sign)
        self.calls += 10
        check(merged,n+sign*m)
        return n+sign*m,merged

    def make(self,mask):
        need(type(mask) is int and 0<mask<16 and mask.bit_count()<=3 and mask&(1<<self.i),"mask")
        current = self.local[self.i]
        for j in range(4):
            if j!=self.i and mask&(1<<j):
                current = self.change(current,j,1)
        return current

    def score(self,data):
        n,state = data
        action = act(state,n,self.test,self.prior,self.initial)
        hits = sum(a==b for a,b in zip(action,self.gold,strict=True))
        return [hits,sha256(bytes(action)).hexdigest(),sha256(PACK.pack(*state)).hexdigest()]

    def initialize(self):
        start = clock()
        table = {str(m):self.score(self.make(m)) for m in range(1,16) if m&(1<<self.i) and m.bit_count()<=3}
        return dict(rank=self.i,session=SESSION,table=table,calls=self.calls,ns=clock()-start)

    def settle(self,table,mask):
        start = clock()
        active = self.make(mask)
        need(self.score(active)==table[str(mask)],"install")
        trace = []
        for j in range(4):
            if j==self.i or not mask&(1<<j):
                continue
            left = self.change(active,j,-1)
            after = self.score(left)
            need(after==table[str(mask^(1<<j))],"withdraw")
            back = self.change(left,j,1)
            need(back==active and self.score(back)==table[str(mask)],"restore")
            trace.append([j,after])
        return dict(rank=self.i,session=SESSION,mask=mask,trace=trace,calls=self.calls,ns=clock()-start)


def bid(rank,table,ticket):
    session,index,prices = ticket
    need(session==SESSION and type(index) is int and 0<=index<=1000 and len(prices)==4
         and all(type(p) is int and 0<=p<=256 for p in prices),"ticket")
    def gain(m):
        incoming = m^(1<<rank)
        return 2*table[str(m)][0]-incoming.bit_count()-sum(p for j,p in enumerate(prices)
                                                             if incoming&(1<<j))
    options = sorted(map(int,table))
    need(options==[m for m in range(1,16) if m&(1<<rank) and m.bit_count()<=3],"options")
    high = max(map(gain,options))
    return [stamp(ticket),rank,[m for m in options if gain(m)==high]]


def run(work,mode,args):
    cache = work/"values.json"
    if mode=="init":
        local = Station(work).initialize()
        with cache.open("xb") as fp:
            fp.write(body(local)+b"\n")
        return local
    stored = read_scope(cache)
    rank = stored["rank"]
    need(stored["session"]==SESSION,"version")
    if mode=="quote":
        return bid(rank,stored["table"],args)
    need(mode=="settle" and args[0]==SESSION,"mode")
    terminal = Station(work)
    need(terminal.i==rank,"station")
    return terminal.settle(stored["table"],args[1][rank])


if __name__=="__main__":
    result = run(Path("."),sys.argv[1],json.loads(sys.argv[2]))
    print(body(result).decode())
