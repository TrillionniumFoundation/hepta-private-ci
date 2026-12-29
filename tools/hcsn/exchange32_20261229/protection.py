"""Preserve the old physical readout on 19 anchor rows. Bound each lead against its own I0."""
from hashlib import sha256
from math import isfinite, sqrt, sumprod
import os
from struct import Struct

from linear import check, clip
from source import row_score

ROW = Struct("<75d")
F32 = Struct("<f")
RISK = .02


def phi(u):
    check(len(u)==16,"suffix")
    return list(u)+[x*y*(1. if i==j else sqrt(2.))
                    for i,x in enumerate(u) for j,y in enumerate(u[:i+1])]


def orthogonal(rows):
    basis = []
    pivots = []
    for row in rows:
        v = list(row)
        for _ in range(2):
            for u in basis:
                a = sumprod(v,u)
                v = [x-a*y for x,y in zip(v,u,strict=True)]
        d = sqrt(sumprod(v,v))
        check(d>1e-10,"rank loss")
        pivots.append(d)
        basis.append([x/d for x in v])
    return basis,pivots


class Shield:
    def __init__(self,rows):
        # Rows contain no observation labels. Only features, residual directions and physical outputs.
        self.rows = list(rows)
        check(len(rows)==19 and all(len(f)==36 and len(z)==20 for f,z,p in rows),"anchor shape")
        a = [phi(f[20:]) for f,z,p in rows]
        self.u,self.pivots = orthogonal(a)
        self.basis = [[sumprod(row,b) for b in self.u] for row in a]
        check(max(abs(row[j]) for i,row in enumerate(self.basis)
                  for j in range(i+1,len(row)))<1e-12,"triangular")
        self.centers = [[0.]*16]+[f[20:] for f,z,p in rows]
        self.r2 = min(self.distance(x,y) for i,x in enumerate(self.centers)
                      for y in self.centers[:i])/4.
        check(self.r2>1e-12,"distinct centers")
        self.zero = self.features([0.]*36)
        check(not any(self.zero) and all(self.taper(c)==1. for c in self.centers),"center")

    @staticmethod
    def distance(x,y):
        delta = [a-b for a,b in zip(x,y,strict=True)]
        return sumprod(delta,delta)

    def taper(self,u):
        if not any(u):
            return 1.
        d = min(self.distance(u,v) for v in self.centers)
        return max(0.,1.-d/self.r2)**2

    def features(self,f):
        v = phi(f[20:])
        return [sumprod(v,b) for b in self.u]

    def pack(self,model,w):
        t = []
        for i,(f,z,p) in enumerate(self.rows):
            d = p-(row_score(model,f)+sumprod(w,z))
            r = self.basis[i]
            t.append((d-sumprod(t,r[:i]))/r[i])
        return ROW.pack(*model,*w,*t)

    @staticmethod
    def untapered(row,f,z,u):
        return clip((row_score(row[:36],f)+sumprod(row[36:56],z))+sumprod(row[56:],u))

    def read(self,row,f,z,u):
        t = self.taper(f[20:])
        return clip((row_score(row[:36],f)+t*sumprod(row[36:56],z))+t*sumprod(row[56:],u))

    def check(self,row):
        peak = 0.
        for (f,z,p),b in zip(self.rows,self.basis,strict=True):
            # Taper is one at every checked center, verified at construction.
            q = self.untapered(row,f,z,b)
            peak = max(peak,abs(p-q))
            check(F32.pack(q)==F32.pack(p) and abs(p-q)<1e-12,"anchor restore")
        return peak


def worst(q,d):
    # max over y in [0,1] of (q+d-y)^2 - 1.02*(q-y)^2.
    v = abs(d)
    k = q if d>=0 else 1-q
    r = min(k,v/RISK)
    return v*v+2*r*v-RISK*r*r


def radius(q,d,b):
    k = q if d>=0 else 1-q
    if b<=RISK*(1+RISK)*k*k:
        return sqrt(b*(RISK/(1+RISK)))
    num = b+RISK*k*k
    return num/(sqrt(k*k+num)+k)


class Risk:
    def __init__(self,reset=False):
        self.reset = reset
        self.A,self.u,self.b = 1/128,0.,0.
        self.min_slack = self.peak = self.total_q = self.total_r = 0.
        self.cnt = dict(proposed=0,negative=0,capped=0,fallback=0,equal=0,
                        anchor=0,changed=0,updates=0,resets=0)
        self.pending = None

    def propose(self,j,qraw,praw,wa,wb):
        check(self.pending is None,"credit order")
        if self.reset and j and j%32==0:
            self.A,self.u,self.b = 1/128,0.,0.
            self.cnt["resets"] += 1
        q,p = clip(qraw),clip(praw)
        g = min(1.,max(-1.,self.u/self.A))
        r = g*(praw-qraw)
        move = clip(qraw+r)-q
        self.cnt["proposed"] += 1
        self.cnt["negative"] += int(g<0.)
        anchor = j%32==31
        self.cnt["anchor"] += int(anchor)
        cap = radius(q,move,max(0.,self.b-1e-12))
        ratio = g
        if anchor or move==0. or cap<=1e-12:
            ratio = 0.
        elif abs(move)>cap:
            self.cnt["capped"] += 1
            target = q+(cap if move>0 else -cap)
            ratio = g*min(1.,max(0.,(target-qraw)/r))
        check(abs(ratio)<=1. and isfinite(ratio),"ratio")
        if ratio==0.:
            w = list(wa)
            self.cnt["fallback"] += 1
        else:
            w = [a+ratio*(b-a) for a,b in zip(wa,wb,strict=True)]
        self.pending = (j,q,p,anchor)
        return w,[g,self.b,ratio]

    def approve(self,r):
        j,q,p,anchor = self.pending
        slack = self.b-worst(q,r-q)
        self.min_slack = min(self.min_slack,slack)
        check(slack>=-1e-13 and (not anchor or q==r),"pre-label approval")
        self.cnt["equal" if q==r else "changed"] += 1

    def settle(self,j,r,y):
        t,q,p,anchor = self.pending
        check(j==t and 0.<=y<=1.,"risk settlement")
        self.pending = None
        a,b = (q-y)**2,(r-y)**2
        self.total_q += a
        self.total_r += b
        self.peak = max(self.peak,self.total_r-(1+RISK)*self.total_q)
        check(self.peak<=1e-12,"prefix violation")
        if not anchor:
            self.b += (1+RISK)*a-b
            check(self.b>=-1e-13,"budget")
            self.b = max(0.,self.b)
            self.A += (p-q)**2
            self.u += (p-q)*(y-q)
            self.cnt["updates"] += 1

    def finish(self):
        check(self.pending is None and self.cnt["proposed"]==156
              and self.cnt["updates"]==152 and self.cnt["anchor"]==4,"risk budget")
        return dict(**self.cnt,min_prelabel_slack=self.min_slack,
                    peak_positive_prefix_excess=self.peak,remaining=self.b)


class Store:
    """Private append-only issued rows and a private writable slot, reverted after each read."""
    def __init__(self,rows,slot):
        self.rows,self.slot = rows,slot
        self.chain = sha256()
        self.n = 0
        self.peak = 0.
        self.max_t = 0.

    def transfer(self,data):
        self.slot.seek(0)
        check(self.slot.write(data)==ROW.size,"physical write")
        self.slot.seek(0)
        actual = self.slot.read(ROW.size+1)
        check(data==actual,"physical read")
        return actual

    def issue(self,shield,model,w,f,z):
        base = ROW.pack(*model,*([0.]*39))
        check(not any(f[20:]),"suffix active")
        before = self.transfer(base)
        data = self.transfer(shield.pack(model,w))
        row = ROW.unpack(data)
        check(all(map(isfinite,row)),"finite")
        self.max_t = max(self.max_t,sqrt(sumprod(row[56:],row[56:])))
        self.peak = max(self.peak,shield.check(row))
        v = shield.read(row,f,z,shield.zero)
        check(v==clip(row_score(model,f)+sumprod(w,z)),"transfer identity")
        check(self.transfer(before)==base,"rollback")
        check(self.rows.write(data)==ROW.size,"append")
        self.chain.update(data)
        self.n += 1
        return v

    def sync(self):
        self.rows.flush()
        os.fsync(self.rows.fileno())
        return self.chain.hexdigest()

    def report(self):
        return dict(rows=self.n,bytes=self.n*ROW.size,slot_writes=3*self.n,
                    slot_reads=3*self.n,rollbacks=self.n,anchor_reads=self.n*19,
                    anchor_peak=self.peak,max_t_norm=self.max_t,sha256=self.chain.hexdigest())
