"""A pruned binary-action rule with one unresolved public observation."""
import os
from collections import defaultdict
from quarter_bare import mapped
from sense_prepare import check

LOCK = "dccf592b8298998121af7ddb0d5d7c6c99aaf6b80f942bcd3db48e6871a9b548"
BIAS = 1<<28
BAD = (1<<64)-1
MAX,LOSS = 960,1088


class Program:
    def __init__(self,folder):
        self.keep = []
        try:
            m = mapped(folder,LOCK,"branch",self.keep)
            self.fold,self.pick = m["branch_fold"],m["branch_pick"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.keep:
            os.close(self.keep.pop())

    def merge(self,fixed,active,other,price):
        value = self.fold(fixed+BIAS,active+BIAS,other,price)
        check(value!=BAD,"context score")
        return value-BIAS

    def propose(self,x,y):
        wire = self.pick(x+BIAS,y+BIAS)
        check(wire!=BAD,"context prediction")
        skip,tail = divmod(wire,4096)
        buy,act = divmod(tail,2)
        probability = 2*(skip+LOSS-buy)
        return act,probability,skip,buy


class Tree:
    def __init__(self,api,depth=3,charge=1088):
        self.api,self.depth,self.charge = api,depth,charge
        self.g = defaultdict(int)
        self.v = defaultdict(int)
        self.children = defaultdict(int)

    def add(self,path,gain):
        check(len(path)==self.depth and -LOSS<=gain<=LOSS,"one observation")
        change = 0
        for d in range(self.depth,-1,-1):
            key = path[:d]
            prev = self.v[key]
            self.g[key] += gain
            fixed = max(0,self.g[key])
            if d==self.depth:
                value = fixed
            else:
                self.children[key] += change
                value = self.api.merge(fixed,0,self.children[key],self.charge)
            self.v[key] = value
            change = value-prev

    def scores(self,path):
        check(len(path)==self.depth,"depth")
        skip,buy = 0,self.g[path]
        for d in range(self.depth-1,-1,-1):
            key = path[:d]
            other = self.children[key]-self.v[path[:d+1]]
            skip = self.api.merge(0,skip,other,self.charge)
            buy = self.api.merge(self.g[key],buy,other,self.charge)
        check(max(skip,buy)==self.v[()],"best pruned value")
        return skip,buy

    def gap(self,path):
        skip,buy = self.scores(path)
        return buy-skip

    def endpoints(self,path,last,span):
        if last is None:
            z = self.gap(path)
            return z,z
        check(0<=span<=1024,"pending variation")
        before = self.v[()]
        values = []
        for reward in (-64-span,-64+span):
            self.add(last,reward)
            values.append(self.gap(path))
            self.add(last,-reward)
            check(before==self.v[()],"return to committed state")
        return tuple(values)

    def choose(self,path,last,span):
        return self.api.propose(*self.endpoints(path,last,span))
