import itertools
import unittest
import numpy as np
from . import alias_editor as e, alias_field as f


class TestRewards(unittest.TestCase):
    def test_exhaustive(self):
        for n in range(2,7):
            for k in range(1,n):
                masks = sorted(e.countmask(c) for c in itertools.combinations(range(n),k))
                for hidden in masks:
                    data = []
                    options = masks
                    while True:
                        ask = e.probe(n,options)
                        d = (ask^hidden).bit_count()
                        data.append((ask,(n-2*d)/n))
                        options = e.update(options,ask,d)
                        if len(options)==1:
                            break
                    self.assertEqual(e.recovered(n,masks,data),hidden)
                    self.assertEqual(e.cost(n,masks,hidden),len(data))
                    self.assertLessEqual(len(data),n-1)

    def test_closure(self):
        a=e.Sample((0,1),(2,3,4),3)
        b=e.Sample((0,),(2,5),1)
        c=e.Sample((1,),(6,7),1)
        self.assertEqual(e.compile_archive([a],5)[0],list(range(5)))
        roots,neg,_=e.compile_archive([a,b,c],8)
        self.assertEqual(roots,[0,1,0,1,4,5,1,7])
        self.assertEqual(neg[2,6],-1)
        self.assertEqual(neg[0,3],-1)
        self.assertEqual(neg[0,7],0)
        self.assertEqual(neg[3,7],-1)
        self.assertEqual(e.compile_archive([b,c,a],8)[0],roots)

    def test_contradiction(self):
        a=e.Sample((0,1),(2,3,4),3)
        b=e.Sample((1,),(4,5),1)
        with self.assertRaises(ValueError):
            e.compile_archive([a,b],6)
        for r in (np.inf,np.nan,-1.01,0.07):
            with self.assertRaises(ValueError):
                e.distance(5,r)
        with self.assertRaises(ValueError):
            e.recovered(3,[1,2,4],[(0,1/3)])

    def test_reduction(self):
        q,L=(0,1),(0,2,3,4)
        self.assertEqual(e.choices(q,L,lambda x,y:x==y,lambda x,y:False),[3,5,9])
        self.assertEqual(e.choices(q,L,lambda x,y:x==y,lambda x,y:y==2),[5,9])
        self.assertEqual(e.lexical_mask(q,L,lambda x,y:x==y),1)

    def test_hidden_no_write(self):
        index=e.Index()
        index.encode(("a",),("b","c"),True)
        before=index.ids.copy()
        q,l=index.encode(("x",),("b","x"),False)
        self.assertEqual(q[0],l[1])
        self.assertEqual(index.ids,before)

    def test_code(self):
        gram=f.codes()@f.codes().T
        self.assertTrue(np.allclose(np.diag(gram),1))
        self.assertLessEqual(float((gram-np.eye(f.N)).max()),.751)
        self.assertTrue(np.array_equal(f.response(f.GAIN*gram)>=f.THRESHOLD,np.eye(f.N,dtype=bool)))

    def test_no_false_edge_under_partial_evidence(self):
        # 36 symbols, 9 unobserved equivalence classes. No lexical input.
        random=np.random.default_rng(1201)
        archive=[]
        for _ in range(60):
            label_classes=random.choice(9,size=5,replace=False)
            q_classes=random.choice(label_classes,size=3,replace=False)
            def choose(xs):
                return tuple(int(4*v+random.integers(4)) for v in xs)
            q,L=choose(q_classes),choose(label_classes)
            truth=e.countmask(i for i,v in enumerate(label_classes) if v in q_classes)
            archive.append(e.Sample(q,L,truth))
        roots,negative,_=e.compile_archive(archive,36)
        for i,j in itertools.product(range(36),repeat=2):
            if roots[i]==roots[j]:
                self.assertEqual(i//4,j//4)
            if negative[i,j]:
                self.assertNotEqual(i//4,j//4)
