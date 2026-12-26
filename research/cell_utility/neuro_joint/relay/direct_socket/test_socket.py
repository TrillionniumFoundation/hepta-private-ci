from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_line.solver import METHODS as ORIGINAL,PRIMARY,solve
from ..direct_pcg.solver import partition
from ..direct_shards.wire import N
from ..model import check
from ..transport.client import pair
from ..transport.frames import transmit
from .oracle import reference
from .training import train
from .wire import ACK,Peer,plan,receipt


def synthetic():
    rng = np.random.default_rng(728416)
    x = np.zeros((48,N-1),"<f4")
    x[:,:64] = rng.integers(0,2,(len(x),64))
    x[:,64:72] = rng.uniform(-.15,.15,(len(x),8))
    y = rng.integers(0,2,len(x)).astype("<f4")
    rows = partition(x,y,np.repeat(np.arange(8),6))
    cap = 19572
    models,prior,_ = solve(rows,cap,*ORIGINAL[PRIMARY])
    return rows,cap,models[-1],prior


class Streams(TestCase):
    def test_unconfirmed(self):
        self.assertEqual(plan(19572),(2,19425))
        with self.assertRaises(ValueError):
            plan(19571)
        for data in (b"",b"\x00",b"\x02",b"\x01\x01"):
            with self.assertRaises(ValueError):
                receipt(data,1)
        a,b = pair()
        with a,b:
            root = Peer(a,3,17,True)
            transmit(b,16,2,ACK,3,1,b"\x01")
            with self.assertRaises(ValueError):
                root.take(ACK,2)
        a,b = pair()
        with a:
            root = Peer(a,3,17,True)
            b.close()
            with self.assertRaises(EOFError):
                root.take(ACK,2)

    def test_order(self):
        a,b = pair()
        with a,b:
            root = Peer(a,3,17,True)
            remote = Peer(b,3,17,False)
            remote.send(ACK,2,b"\x00")
            receipt(root.take(ACK,2),0)
            self.assertEqual(root.export(),remote.export())
            with self.assertRaises(ValueError):
                root.send(ACK,2,b"\x00")

    def test_peers(self):
        rows,cap,model,old = synthetic()
        ref = reference(rows,cap,model,old)
        with ExitStack() as stack, ThreadPoolExecutor(max_workers=8) as pool:
            links = [[] for _ in range(8)]
            for i in range(1,8):
                a,b = pair()
                links[0].append(Peer(stack.enter_context(a),i,1,True))
                links[i].append(Peer(stack.enter_context(b),i,1,False))
            futures = [pool.submit(train,a,y,prepare(a,y),cap,links[i],i) for i,(a,y) in enumerate(rows)]
            for node,future in enumerate(futures):
                states,decisions,_ = future.result()
                self.assertEqual(decisions+np.stack(states).astype("<f4").tobytes(),ref.state)
                self.assertEqual([peer.export() for peer in links[node]],
                                 ref.links if node==0 else [ref.links[node-1]])


def smoke():
    from ..direct_native.build import compile_c
    from ..direct_word.word import assemble
    from .client import Cluster
    from .run import measure
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        _,_,h,_ = assemble(folder/"inline.so",True)
        c,_ = compile_c(folder/"c.so")
        records = [(name,str(folder/(name+".so")),v["image"]) for name,v in (("inline",h),("c",c))]
        rows,cap,model,old = synthetic()
        panel = dict(cap=cap,variants={PRIMARY:old})
        with Cluster(records) as cluster:
            record,_ = measure(cluster,rows,panel,model,1)
            check(record["steps"]==2 and cluster.version==12,"smoke")
        print(record["frames"],cluster.cost)


if __name__=="__main__":
    smoke()
