"""Quantize five likelihood scores up to a common offset. All computations are integer."""
from dataclasses import dataclass
from fractions import Fraction as Q
from pathlib import Path

from ..student_teacher_tail import refine as a

l,x,p,check = a.l,a.x,a.p,a.check
np = a.np
HERE = Path(__file__).parent
U = x.UNIT
N = l.PERIODS
GRID = l.GRID
COARSE,SHIFT,SEARCH,FINE = OPTIONS = ("original","compensated","searched","fine")
DEEP = 8192


@dataclass(frozen=True)
class Approximation:
    grid:int
    steps:tuple
    center:int  # denominator 2*U, measured in grid units
    spread:int  # twice the maximum per-step absolute error, denominator U, in grid units

    def gap(self,n=N):
        return Q(n*self.spread+U,2*U*self.grid)

    def line(self,shape):
        check(len(shape)==N+1 and shape[0]==0)
        raw = []
        for r in range(1,N+1):
            t = N+1-r
            # nearest integer to grid*c_r/GRID - t*center/(2U)
            v = 2*U*self.grid*int(shape[r])//GRID-t*self.center
            raw.append((v+U)//(2*U))
        shift = max(0,-min(raw))
        return np.array([0]+[v+shift for v in raw],dtype=np.int32),shift

    def audit(self,coeff):
        errors = [2*(U*w-self.grid*raw)-self.center for w,raw in zip(self.steps,coeff,strict=True)]
        check(max(max(errors),2*self.grid-min(errors))==self.spread)
        check(-U<=self.center<U and self.spread>=self.grid)
        check(all(i>j for i,j in zip(self.steps,self.steps[1:])) and self.steps[3]>0>self.steps[4])


def entries(coeff,grid):
    residues = tuple((-grid*v)%U for v in coeff)
    for start in sorted(set(residues)):
        lifted = [start+(r-start)%U for r in residues]
        edge = max(lifted)
        middle = start+edge-grid
        offset = ((middle+U)//(2*U))*U
        center = middle-2*offset
        steps = tuple((grid*raw+v-offset)//U for raw,v in zip(coeff,lifted,strict=True))
        yield Approximation(grid,steps,center,edge-start+grid)


def optimize(coeff,begin,end):
    check(1<=begin<=end<=DEEP)
    best = None
    for g in range(begin,end+1):
        for candidate in entries(coeff,g):
            if best is None or ((N*candidate.spread+U)*best.grid<=(N*best.spread+U)*g):
                best = candidate
    return best


def options(rate):
    coeff = tuple(map(int,x.weights()[x.RATES.index(rate)]))
    previous = tuple(map(int,l.steps(rate)))
    error = [U*w-GRID*z for w,z in zip(previous,coeff,strict=True)]
    old = Approximation(GRID,previous,0,2*max(max(error),GRID-min(error)))
    cases = {COARSE:old,SHIFT:optimize(coeff,GRID,GRID),SEARCH:optimize(coeff,1,GRID)}
    if rate==244:
        cases[FINE] = optimize(coeff,1,DEEP)
    for entry in cases.values():
        entry.audit(coeff)
    gaps = [v.gap() for v in cases.values()]
    check(gaps==sorted(gaps,reverse=True))
    return cases
