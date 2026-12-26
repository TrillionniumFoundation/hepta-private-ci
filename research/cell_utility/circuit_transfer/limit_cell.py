"""Per-attempt call caps and admission limits, using censored feedback only."""
from prefix_cell import Cell,valid

LIMITS = (16,32,64,128,250)
ARMS = ("learn","frozen","pair","reserve250")


def censor(y,c,L):
    valid(type(c) is int and 1<=c<=250 and type(y) is int and y in (0,1)
          and type(L) is int and L in LIMITS,"record")
    return (y,c) if c<=L else (0,L)


class Limited(Cell):
    def __init__(self,prior,K,mode,L):
        valid(mode in ARMS and type(L) is int and L in LIMITS,"mode")
        super().__init__(prior,K,"learn" if mode=="reserve250" else mode)
        self.ceiling = 250 if mode=="reserve250" else L
        self.limit = L

    def worst(self):
        h = self.padded[self.K//20-1]
        L = self.ceiling
        return self.potential-4*L-8-20*max(0,L+min(0,h))

    def reply(self,j,passed,calls):
        valid(type(calls) is int and calls<=self.limit,"exceeded limit")
        super().reply(j,passed,calls)
