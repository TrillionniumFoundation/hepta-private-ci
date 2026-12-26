from hashlib import sha256
from itertools import product
import json
import unittest

from reserve_state import Online
from reserve_trial import Frame,replay,compare,HERE,PLAN,BASE


class TestReserve(unittest.TestCase):
    def test_no_label_before_offer(self):
        a=Online("both")
        with self.assertRaises(ValueError):
            a.offer(0,1)
        a.start()
        with self.assertRaises(ValueError):
            a.observe(1)
        self.assertEqual(a.offer(0,1),0)
        with self.assertRaises(ValueError):
            a.offer(1,1)
        with self.assertRaises(ValueError):
            a.end()
        a.observe(1)
        self.assertEqual(a.offer(1,1),0)
        a.observe(1)
        self.assertEqual(a.offer(0,2),0)
        a.observe(14)
        self.assertEqual(a.offer(0,1),1)
        a.observe(0)
        self.assertEqual(a.end(),-1)
        self.assertEqual(a.result()["updates"],4)
        with self.assertRaises(ValueError):
            a.start()

    def test_exhausted_shadow_signal(self):
        a=Online("both")
        a.start()
        chosen=[]
        for truth in (1,0,0,1,1):
            chosen.append(a.offer(0,1))
            a.observe(truth)
        self.assertEqual(chosen,[0,1,1,0,0])
        self.assertEqual(a.balance,0)
        self.assertEqual(a.end(),-2)
        a.start()
        self.assertEqual(a.offer(0,1),1)
        a.observe(1)
        self.assertEqual(a.end(),4)
        m=a.result()
        self.assertEqual((m["fifths"],m["gap"],m["foregone"],m["oracle"]),(2,4,8,14))
        self.assertEqual((m["floor"],m["foregone_hits"],m["subtractions"]),(-2,2,1))
        self.assertFalse(a.table)

    def test_finite_words(self):
        # Encode binary exogenous outcomes over two episodes of length five,
        # then compute the payoff independently from all prior observations.
        for seq in product(range(2),repeat=10):
            o=Online("both")
            history=[]
            net=0
            for i,z in enumerate(seq):
                if i in (0,5):
                    o.start()
                    local=0
                want=int(5*sum(history)>len(history) and local>-2)
                self.assertEqual(o.offer(0,1),want)
                o.observe(z)
                local+=want*(5*z-1)
                self.assertGreaterEqual(local,-2)
                history.append(z)
                if i in (4,9):
                    self.assertEqual(o.end(),local)
                    net+=local
            r=o.result()
            self.assertEqual(net,r["fifths"])
            self.assertEqual(max(0,5*sum(seq)-10),r["oracle"])

    def test_address_optimizers(self):
        events=[[Frame(j%2,1+(j//2)%2,(t+j)%3) for j in range(5)] for t in range(12)]
        a=replay(events)
        compare(a,replay(reversed(events)))
        best=max(sum((4 if v.proposal==v.truth else -1)*bits[2*v.role+v.proposal-1]
                     for e in events for v in e) for bits in product(range(2),repeat=4))
        self.assertEqual(best,a["both"]["oracle"])

    def test_invalid_inputs(self):
        a=Online("both")
        a.start()
        for v in [(True,0),(0,14),(2,1),(-1,2)]:
            with self.assertRaises(ValueError):
                a.offer(*v)
        a.offer(0,1)
        for v in (True,-1,15):
            with self.assertRaises(ValueError):
                a.observe(v)
        a.observe(0)
        a.end()
        a.table[0,1]+=1
        with self.assertRaises(ValueError):
            a.result()

    def test_frozen(self):
        for k,pin in (("RESERVE_PLAN.md",PLAN),("mode_score.json",BASE)):
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),pin)
        path=HERE/"reserve_score.json"
        record=json.loads(path.read_bytes())
        for k,pin in {**record["files"],**record["code"]}.items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),pin)


if __name__=="__main__":
    unittest.main()
