"""Even/odd recursion with compact exact FP32 tiles and the existing FP32 BLAS."""
import numpy as np
from structured import Structured,check


class Tiles:
    def __init__(self,book,d):
        M = 4*d
        w = book[:-1]
        check(w.shape==(M,) and np.array_equal(w[1:],w[:0:-1])
              and np.array_equal(w[:2*d],-w[2*d:]),"book symmetry required")
        self.tiles = []
        self.bytes = 0
        n,step = d,1
        while n%2==0:
            m = n//2
            odd = 2*np.arange(m,dtype="i4")+1
            tile = book[(step*odd[:,None]*odd)%M]
            tile.flags.writeable = False
            self.tiles.append(tile)
            self.bytes += tile.nbytes
            n,step = m,step*2
        rows = 2*np.arange(n,dtype="i4")+1
        addr = (step*rows[:,None]*np.arange(n,dtype="i4"))%M
        addr[:,0] = M
        self.base = book[addr]
        self.base.flags.writeable = False
        self.bytes += self.base.nbytes
        self.entries = self.bytes//4
        check(self.entries==(d*d+2*n*n)//3,"recursive size")

    def apply(self,x,transpose):
        # At each scale the odd-column kernel is symmetric.
        if transpose:
            y = np.empty_like(x)
            step = 1
            for tile in self.tiles:
                h = len(tile)
                top,rev = x[:,:h],x[:,:h-1:-1]
                y[:,step::2*step] = (top-rev)@tile
                x = top+rev
                step *= 2
            y[:,::step] = x@self.base
            return y
        depth = len(self.tiles)
        stride = 1<<depth
        y = x[:,::stride]@self.base.T
        for tile in reversed(self.tiles):
            step = stride//2
            c = np.ascontiguousarray(x[:,step::stride])@tile
            z = np.empty((len(x),stride//step*len(tile)),dtype=y.dtype)
            h = len(tile)
            z[:,:h],z[:,h:] = y+c,(y-c)[:,::-1]
            y,stride = z,step
        return y


class TiledStem(Structured):
    def __init__(self,source):
        super().__init__(source,"table")
        old = self.op
        self.op = Tiles(self.book,self.d)
        for product in self.products:
            product.T.op = self.op
        self.array_bytes += self.op.bytes-old.bytes
