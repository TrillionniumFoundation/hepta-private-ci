"""Tight conditional span of a settled score. No future observations are inputs."""
import os
from quarter_bare import mapped

LOCK = "935216ae63e4ac2e665e6d3aabff70e8b1afd75a78955484015b213122285a7e"
LIMIT = 1<<51
INVALID = (1<<64)-1


class Span:
    def __init__(self,path):
        self.owned = []
        try:
            self.raw = mapped(path,LOCK,"pending",self.owned)["pending_span"]
        except BaseException:
            self.close()
            raise

    def __call__(self,d,s):
        if not (type(d) is type(s) is int and 0<=d<=LIMIT and 0<s<=LIMIT):
            raise ValueError("pending interval")
        bound = self.raw(d,s)
        if bound>1024:
            raise ValueError("invalid span")
        return bound

    def close(self):
        while self.owned:
            os.close(self.owned.pop())


def liability(side,span):
    if side==1:
        return 64+span
    if side==-1:
        return max(0,span-64)
    if side==0:
        return 0
    raise ValueError("direction")
