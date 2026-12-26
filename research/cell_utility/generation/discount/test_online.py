from concurrent.futures import ThreadPoolExecutor
from secrets import token_bytes
from threading import Barrier,Event
import json
import math
from pathlib import Path
import random
import unittest
from .observe import verify
from .online import State,adjust,project


class Observer(unittest.TestCase):
    def setUp(self):
        self.x = State()
        self.a,self.b = token_bytes(32),token_bytes(32)
        self.ta,self.tb = [self.x.open(t,approved=True) for t in (self.a,self.b)]

    def push(self,owner,token,s):
        return self.x.write(owner,token,self.x.revision(),token_bytes(32),lambda:s,accepted=True)

    def test_all_prefixes(self):
        r = random.Random(91)
        items = [[],[]]
        for _ in range(26):
            s = ''.join(r.choices('漢字abcabc',k=r.randint(1,20)))
            j = r.randrange(2)
            self.push((self.a,self.b)[j],(self.ta,self.tb)[j],s)
            items[j].append(s.encode())
            self.assertLess(verify(self.x,sum(items,[])),1e-14)
        for j in (1,0):
            self.x.withdraw((self.a,self.b)[j],(self.ta,self.tb)[j],self.x.revision())
            items[j] = []
            verify(self.x,sum(items,[]))

    def test_duplicate_and_stale(self):
        k = token_bytes(32)
        n = self.x.revision()
        self.x.write(self.a,self.ta,n,k,lambda:'ab',accepted=True)
        for a,b,v in [(self.a,self.ta,n),(self.a,self.tb,n+1),(self.b,self.tb,n+1)]:
            with self.assertRaises(ValueError):
                self.x.write(a,b,v,k,self.fail,accepted=True)
        self.x.withdraw(self.a,self.ta,n+1)
        with self.assertRaises(ValueError):
            self.x.withdraw(self.a,self.ta,n+2)
        with self.assertRaises(ValueError):
            self.x.write(self.b,self.tb,n+2,k,self.fail,accepted=True)
        verify(self.x,[])

    def test_overlap(self):
        self.push(self.a,self.ta,'aaaaaa')
        before = self.x.mass[0].copy()
        n = self.push(self.b,self.tb,'aaaaaa')
        self.assertEqual(n,len(project('aaaaaa')))
        self.assertEqual(self.x.mass[0],before)
        self.x.withdraw(self.a,self.ta,self.x.revision())
        verify(self.x,[b'aaaaaa'])

    def test_invalid(self):
        for v in (-1,0,True,.5):
            with self.assertRaises(ValueError):
                adjust(self.x.count,self.x.mass,self.x.width,0,v)
        for s in (None,'',b'a','筆'*8192,'\udcff'):
            with self.assertRaises(ValueError):
                self.push(self.a,self.ta,s)
        closed = Event()
        def loader():
            closed.set()
            return 'hello'
        with self.assertRaises(ValueError):
            self.x.write(self.a,self.ta,self.x.revision(),token_bytes(32),loader,accepted=True,cancelled=closed)
        verify(self.x,[])

    def test_race(self):
        b = Barrier(4,timeout=4)
        def race(i):
            try:
                self.x.write(self.a,self.ta,2,token_bytes(32),lambda:(b.wait(),'a')[1],accepted=True)
                return 1
            except ValueError:
                return 0
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(race,range(4))),1)
        verify(self.x,[b'a'])

    def test_record(self):
        output = json.loads(Path(__file__).with_name('online_results.json').read_bytes())
        v = output['results']
        self.assertEqual(sum(m['checks'] for m in v.values()),64)
        self.assertEqual(sum(m['mass'] for m in v.values()),2*1752996)
        self.assertEqual(sum(m['answers'] for m in v.values()),2*4176)
        for k,x in v.items():
            self.assertAlmostEqual(x['cold'],math.log2(257))
            self.assertTrue(x['transitions']<=x['touched']<=6*x['transitions'])
            self.assertLess(x['kn'],x['g'])
            self.assertLess(x['max_abs'],1e-13)
