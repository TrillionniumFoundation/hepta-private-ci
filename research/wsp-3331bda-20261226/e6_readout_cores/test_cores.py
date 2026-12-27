"""Run as python3 -B test_cores.py ../e6_library_capacity -v."""
from access import *
from ball import Ball,D,line,root
from exclusion import limits
from covercheck import count
from math import comb
import unittest

class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks,_=data()

    def test_cover(self):
        self.assertEqual(count([3,5,6],3,2),0)
        self.assertEqual(count([3,5,6],3,3),1)
        self.assertEqual(count([7,11,13],4,3),1)
        self.assertEqual(count([7,11,13,14],4,3),0)
        self.assertEqual(count([],307,3),comb(307,3))
    def test_triples(self):
        t=get('triples.json')
        ids=[i for g in t['groups'] for i in g]
        self.assertEqual(sorted(ids),list(range(len(self.tasks))))
        self.assertEqual(t['world'],tag([j.key for j in self.tasks]))
        self.assertEqual(t['verified'],t['stats']['jobs'])
        self.assertEqual(t['bad_n'],0)
        self.assertGreaterEqual(t['min_gap'],GAP)
        self.assertLessEqual(t['maxnorm'],R)
        for k in [2,3]:
            self.assertEqual(t[str(k)],dict(all=comb(307,k),missed=0))
    def test_sqrt(self):
        for x in (F(0),F(3,29),F(1,4),F(1002),F(1,2**206)):
            q=root(x)
            self.assertGreaterEqual(F(q*q,D*D),x)
            if q:self.assertLess(F((q-1)**2,D*D),x)
    def test_tangents_and_chords(self):
        for center in map(F,(-19,-2,0,1,3,17)):
            for ex in (F(0),F(1,17),F(4)):
                for i in range(-8,9):
                    actual=center+ex*F(i,8)
                    lo,hi=limits(abs(actual))
                    for direction,s in [(4,-1),(5,1)]:
                        c,b=line(1,direction,center,ex)
                        self.assertGreaterEqual(c[0]*hi+c[3]*actual+b,0)
                        if actual*s>=0:
                            c,b=line(direction,1,center,ex)
                            self.assertGreaterEqual(c[0]*lo+c[3]*actual+b,0)
    def test_ball(self):
        r=read('readouts_5.json')[0]
        actor,receipt=reload_actor(rawdelta(r).reshape(4,49))
        actual=np.column_stack((actor.network['w2'],actor.network['b2']))
        moved=[F(v)-F(w) for v,w in zip(actual.ravel(),BASE_WORDS.ravel(),strict=True)]
        z=Ball([self.tasks[j] for j in r['ids'][:3]])
        with self.assertRaises(AssertionError):
            z.cut([[0,0]])
        # Even a poor choice of multipliers must retain a genuinely feasible readout.
        for i in [0,len(z.rows)//2,len(z.rows)-1]:
            gap=z.cut([[i,100000000]])
            self.assertIsNone(gap)
            norm=sum((v-F(w,D))**2 for v,w in zip(moved,z.center.ravel(),strict=True))
            self.assertLessEqual(norm,F(z.r*z.r,D*D))
    def test_obstructions(self):
        from minimal import witness,subproof,EDGES
        from bicolor import verify_tasks
        from accumulate import prove_bundle
        evidence=witness(self.tasks,'verify')
        self.assertEqual(evidence,get('minimal.json'))
        self.assertEqual(subproof(self.tasks,'verify'),get('deletions.json'))
        verify_tasks(self.tasks,get('bicolor.json'))
        # Removing the final strict contradiction must invalidate the proof.
        sub=[self.tasks[i] for i in EDGES[0]]
        self.assertIsNone(prove_bundle(sub,evidence[0]['trace'][:-1]))
        with self.assertRaises(AssertionError):
            prove_bundle(sub,[[[0,-1]]])

    def test_binary(self):
        from verify_packed import Reader,loadstream
        report,stream=loadstream()
        reply=Reader(self.tasks,stream).finish(report)
        self.assertEqual(reply,get('verified.json'))
        self.assertEqual(reply['internal'],reply['leaves'])
        self.assertGreater(F(reply['min_negative_magnitude']),0)
        with self.assertRaises(AssertionError):
            Reader(self.tasks,bytes([0])).finish(report)
        with self.assertRaises(AssertionError):
            Reader(self.tasks,bytes([1,1])).finish(report)

    def test_weights(self):
        for f in ['four.json','rebuilt.json']:
            obj=get(f)
            self.assertEqual(len(obj),4)
            self.assertEqual(assemble(self.tasks,obj),obj)

if __name__=='__main__':
    unittest.main()
