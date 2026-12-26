from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_schur.exact import projected
from ..direct_shards.wire import N
from ..model import check
from .rectangles import Rectangle,reference


def samples():
    rng = np.random.default_rng(634126)
    for n in (0,1,17,49,512,513):
        a = np.zeros((n,N))
        a[:,0] = 1.
        a[:,1:17] = rng.integers(0,2,(n,16))
        a[:,65:73] = rng.integers(-4,4,(n,8))/8.
        a[::2,65:] = 0.
        y = rng.integers(0,2,n).astype(float)
        yield a,y,np.zeros(256),not 1<=n<=512
        yield a,y,rng.integers(-4,4,256)/8.,not 1<=n<=512
    a = np.ones((258,N))
    yield a,np.zeros(258),np.ones(256),False
    a = np.ones((259,N))
    yield a,np.zeros(259),np.ones(256),True
    a = np.ones((3,N))
    a[0,65] = 2.**-149
    yield a,np.ones(3),np.ones(256),True
    v = np.ones(256)
    v[0] = 2.**-149
    yield np.ones((3,N)),np.ones(3),v,True
    # Both individual products fit; the transposed sum across rows would overflow.
    v = np.zeros(256)
    v[0] = 2.**125
    yield np.ones((4,N)),np.zeros(4),v,True


def compare(a,y,v,unsafe,call):
    source = prepare(a,y)
    item = Rectangle(a,y,call)
    check(item.products(v)==reference(source,v),"t and c")
    check(item.reduce(v)==projected(source,v),"projected terms")
    if call is not None:
        fallback = bool(item.cost["forward_fallback"]+item.cost["backward_fallback"])
        check(fallback==unsafe,"admission")


class Rectangles(TestCase):
    def test_exact(self):
        for case in samples():
            compare(*case,None)

    def test_rejections(self):
        a = np.zeros((1,N))
        a[:,1] = .5
        with self.assertRaises(ValueError):
            Rectangle(a,np.zeros(1),None)
        a[:,1] = 1.
        a[:,67] = np.nan
        with self.assertRaises(ValueError):
            Rectangle(a,np.zeros(1),None)


def native():
    from ..direct_native.build import compile_c,entry
    from ..direct_stream.test_stream import synthetic
    from ..direct_schur.exchange import allocate,exchange
    from ..direct_schur.exact import P
    from .run import measure,replay
    from ..direct_word.word import assemble
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        assemble(folder/"inline.so",True)
        compile_c(folder/"c.so")
        calls = {}
        for name in ("inline","c"):
            fn = entry(folder/(name+".so"))
            calls[name] = fn
            count = 0
            for case in samples():
                compare(*case,fn)
                count += 1
            print(name,count)
        blocks = synthetic()[1]
        rows = [(np.c_[np.ones(len(y)),x],y.astype(float)) for x,y,_ in blocks]
        sources = [prepare(a,y) for a,y in rows]
        orders = allocate([(a,y,None) for a,y in rows],[100000]*8,1,[[0]*8 for _ in range(8)],
                          [0]*8,[0]*8,"natural")
        examples = []
        for root,order in enumerate(orders):
            state = np.zeros(P*(P+3)//2,"<i8")
            known = exchange(rows,sources,order,1,root,state.copy(),"diagonal")[2]
            examples.append(replay(root,rows,sources,state,order,1,known))
        result,_ = measure(rows,examples,calls,1,1)
        print(result["cost"])



if __name__=="__main__":
    native()
