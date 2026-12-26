"""Fixed mixtures with two overlapping feedback periods. Downward rounded at each operation."""
from math import isqrt
import os
from quarter_bare import mapped
from sense_prepare import check

LOCK = "a4de4d790c04b3cfd49434987b329a30fa9dbf82c611233d6e8911d34e8ee161"
Q = tuple(1<<j for j in range(11,17))
WORD = 1<<40
GRID = 1<<24
BAD = (1<<64)-1


class Program:
    def __init__(self,path):
        self.owned = []
        try:
            self.step = mapped(path,LOCK,"overlap",self.owned)["overlap_product"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.owned:
            os.close(self.owned.pop())


def lower_root(m,e,cap):
    # floor(GRID * sqrt(m * 2**e / WORD)). Saturate before a large shift.
    shift = e+8
    if shift>2*cap.bit_length():
        return cap
    return min(cap,isqrt((m<<shift) if shift>=0 else (m>>-shift)))


class Overlap:
    def __init__(self,program,threshold):
        check(type(threshold) is int and threshold>0,"threshold")
        self.step = program.step
        self.line = GRID*len(Q)*threshold
        self.cells = [(WORD,0)]*len(Q)
        self.n = self.net = self.changes = self.peak = 0
        self.score = len(Q)*GRID
        self.first = None

    def update(self,d):
        check(type(d) is int and -1088<=d<=1088,"score difference")
        self.n += 1
        self.net += d
        if d:
            self.changes += 1
            score = 0
            for j,(q,(m,e)) in enumerate(zip(Q,self.cells,strict=True)):
                wire = self.step(m,q,d+1088)
                word,code = divmod(wire,4)
                check(WORD<=word<2*WORD,"normalized product")
                exponent = e+code-2
                self.cells[j] = (word,exponent)
                score += lower_root(word,exponent,self.line)
            self.score = min(score,self.line)
        if self.first is None and self.score>=self.line:
            self.first = self.n
        self.peak = max(self.peak,self.score)
        return self.score>=self.line

    def result(self):
        return dict(n=self.n,net=self.net,changes=self.changes,first=self.first,
                    peak=self.peak,end=self.score,line=self.line,passed=self.score>=self.line,
                    cells=self.cells)
