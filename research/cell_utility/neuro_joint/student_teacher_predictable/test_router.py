from random import Random
from unittest import TestCase

from . import router as r

x,np = r.x,r.np


def sample():
    rng = Random(813)
    raw = bytes(rng.choice(x.ALPHABET) for _ in range(r.P*r.N))
    idx = r.project(raw)
    groups = [j%3 for j in range(r.P)]
    order = list(range(r.P))
    rng.shuffle(order)
    return raw,idx,groups,order


class NoLookahead(TestCase):
    def test_packets(self):
        raw,idx,groups,order = sample()
        peer,bills = r.broadcast(idx[:,:r.B],groups,order)
        self.assertEqual(len(peer),12)
        self.assertEqual(bills[r.MAIN]["used"],48*15*6)
        self.assertEqual(bills["sorted_1"]["required"],48*47*6)
        self.assertRaises(ArithmeticError,r.project,raw[:-1]+b"\x04")
        self.assertRaises(ArithmeticError,r.restore,x.codec.pack(x.MODE,(31,0,0,0,0),0))
        self.assertRaises(ArithmeticError,r.restore,x.codec.pack(x.codec.models()[1],(32,0,0,0,0),0))

    def test_history(self):
        _,idx,groups,order = sample()
        def run(seq):
            peers,_ = r.broadcast(seq[:,:r.B],groups,order)
            return r.selected(seq,peers)
        original = run(idx)
        for pos in (0,17,31,32,78,256,511):
            altered = idx.copy()
            altered[:,pos:] = (altered[:,pos:]+1)%5
            replay = run(altered)
            for name in r.METHODS:
                self.assertTrue(np.array_equal(original[name][:,:pos+1],replay[name][:,:pos+1]))

    def test_only_neighbors(self):
        _,idx,groups,order = sample()
        before,_ = r.broadcast(idx[:,:r.B],groups,order)
        for row in (0,4,39):
            modified = idx.copy()
            modified[row,:r.B] = 4
            after,_ = r.broadcast(modified[:,:r.B],groups,order)
            self.assertTrue(np.array_equal(before[r.MAIN][row],after[r.MAIN][row]))
            for j in range(r.P):
                diff = not np.array_equal(before[r.MAIN][j],after[r.MAIN][j])
                self.assertEqual(diff,j!=row and groups[j]==groups[row])

    def test_scalar(self):
        _,idx,groups,order = sample()
        peer,_ = r.broadcast(idx[:,:r.B],groups,order)
        schedules = r.selected(idx,peer)
        for name,choices in schedules.items():
            stops,scores = r.decisions(idx,choices)
            for row in (0,9,31):
                totals = list(x.PRIOR)
                running = first = 0
                for j,symbol in enumerate(idx[row]):
                    if name in r.FIXED:
                        chosen = r.FIXED.index(name)
                    elif name==r.STEP or j%r.B==0:
                        data = totals.copy()
                        if j>=r.B and name in peer:
                            data = [v+int(w) for v,w in zip(data,peer[name][row],strict=True)]
                        def log(k):
                            return sum(a*int(b) for a,b in zip(data,x.weights()[k],strict=True))
                        chosen = max(range(r.K),key=log)
                    self.assertEqual(choices[row,j],chosen)
                    running += int(x.weights()[chosen,symbol])
                    self.assertEqual(scores[row,j],running)
                    if not first and running>x.TARGET:
                        first = j+1
                    totals[symbol] += 1
                self.assertEqual(stops[row],first)

    def test_positive_and_negative(self):
        _,_,groups,order = sample()
        for symbol,ever in ((0,True),(6,False)):
            result = r.simulate(bytes([symbol])*(r.P*r.N),groups,order)
            for row in result["records"].values():
                self.assertEqual([n>0 for n in row["first"]],[ever]*r.P)
