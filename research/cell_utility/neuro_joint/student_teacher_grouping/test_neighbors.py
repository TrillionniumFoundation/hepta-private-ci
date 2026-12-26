from random import Random
from unittest import TestCase

from . import neighbors as m


class Neighbor(TestCase):
    def test_blind_permutations(self):
        handles = m.order_map()
        self.assertEqual(len(set(handles)),48)
        for order in m.orders():
            self.assertEqual(sorted(order),list(range(48)))
        for _,(x,y) in m.columns().items():
            self.assertLess(max(x,y),m.n.ARMS)
        self.assertLess(128*110,2**15)

    def test_comparisons_on_synthetic_scores(self):
        # No event stream is used for this transport check.
        ctx = m.multiprocessing.get_context("fork")
        rng = Random(26122693)
        inputs = {k:[[rng.randrange(16) for _ in range(126)] for _ in range(48)] for k in m.VIEWS}
        data = m.batches(inputs,m.orders())
        links = [ctx.Pipe() for _ in range(47)]
        workers,controls = [],[]
        try:
            for j,row in enumerate(data):
                listener,sender = ctx.Pipe()
                left = links[j-1][1] if j else None
                right = links[j][0] if j<47 else None
                p = ctx.Process(target=m.compare,args=(j,left,right,sender,m.pack(row)))
                p.start()
                sender.close()
                controls.append(listener)
                workers.append(p)
            traces = {step:[c.recv_bytes(96) for c in controls] for step in m.STAGES}
            swaps = tuple(map(sum,zip(*(m.SWAPS.unpack(c.recv_bytes(384)) for c in controls),strict=True)))
            paths = m.replay(data,traces,swaps)
            self.assertEqual(len(paths),480)
            for proc in workers:
                proc.join(10)
                self.assertEqual(proc.exitcode,0)
        finally:
            for a,b in links:
                a.close()
                b.close()
            for ctl in controls:
                ctl.close()
            for proc in workers:
                if proc.is_alive():
                    proc.terminate()
                proc.join(10)
