"""Fixed synthetic operations. No corpus labels and no optimization."""
from .field import COUNT,SOURCES,EMPTY


def operations():
    # Each epoch visits every (owner,key) exactly once in a different permutation.
    for i,name in enumerate(('fill','overwrite','delete','relearn')):
        for j in range(COUNT):
            k = (j*37+i*11)%COUNT
            for z in range(SOURCES):
                owner = (z+j)%SOURCES
                x = (k*7+((k%4)*owner))%16
                if i==1:
                    x = (x+1+owner)%16
                yield name,owner,k,'delete' if i==2 else 'put',None if i==2 else x
    # A previous source can undo its last change after an unrelated source writes.
    for owner,k,op,x in [(0,0,'delete',None),(1,0,'put',5),(0,0,'undo',None),
                         (1,0,'undo',None),(0,0,'put',11),(0,0,'undo',None),
                         (0,0,'delete',None),(0,0,'put',10)]:
        yield 'interleave',owner,k,op,x


class Dictionary:
    def __init__(self):
        self.values = {}
        self.undo = {}
        self.revisions = [0]*SOURCES

    def put(self,owner,k,op,value):
        pos = (owner,k)
        old = self.values.get(pos,EMPTY)
        if op=='undo':
            previous_key,new = self.undo.pop(owner)
            if previous_key!=k:
                raise ValueError('oracle undo')
        else:
            self.undo[owner] = (k,old)
            new = EMPTY if op=='delete' else value
        if old==new:
            raise ValueError('unchanged oracle')
        if new==EMPTY:
            del self.values[pos]
        else:
            self.values[pos] = new
        self.revisions[owner] += 1
        return sum(self.revisions),self.revisions[owner],old,new

    def full(self):
        return [self.values.get((i,k),EMPTY) for i in range(SOURCES) for k in range(COUNT)]

    def lookup(self,k):
        items = [v for (source,key),v in self.values.items() if k==key]
        if not items:
            return 'empty',None
        if min(items)!=max(items):
            return 'conflict',None
        return 'found',items[0]
