import unittest
from decimal import Decimal,localcontext
from source import *
from proof_read import verify,altered,base_data,PARENT,read_patch
from fixed import finite_scores
from moving import decode,encode,secant
from prepare import jobs
from sharpen import full_group,enhanced,controls
from cardinality import dense_coordinates,dot,y_for


def load(name):
    return json.loads((HERE/(name+'.json')).read_bytes())


class Certificates(unittest.TestCase):
    def test_receipts(self):
        for name in ('lower','omitted','upper','sparse','moving','total','fixed','weak'):
            for k,v in load(name)['source'].items():
                self.assertEqual(digest(HERE/k),v)

    def test_anchors_and_double_angle(self):
        with localcontext() as ctx:
            ctx.prec=95
            for i in (0,1,2,3,1024,2023,9458,20019,32768,131072,-784):
                lo,hi=tanh_bounds(F(i,1<<A))
                q=(Decimal(i)/Decimal(1<<(A-1))).exp()
                x=(q-1)/(q+1)
                lower=Decimal(lo.numerator)/lo.denominator
                upper=Decimal(hi.numerator)/hi.denominator
                self.assertTrue(lower<=x<=upper)

    def test_maximum_order_and_domains(self):
        for key,name,ray,k in jobs():
            self.assertLess(max(abs(ray[0].ravel())),4)
            self.assertLess(sum(map(abs,map(F,ray[0].ravel()))),10)
            self.assertEqual(load('lower')['results'][key+'/'+name]['excludes'],k)
            self.assertTrue(load('omitted')['results'][key+'/'+name]['ceiling']<0)
        self.assertNotIn('double ',(HERE/'integer.cpp').read_text())
        self.assertNotIn('double ',enhanced())

    def test_certified_integer_comparison(self):
        row=[(F(3,4),F(3,4)),(F(-2),F(-2))]
        self.assertEqual(finite_scores(row,17),[3*(1<<15),-2*(1<<17)])
        with self.assertRaises(ArithmeticError):
            finite_scores([(F(-1),F(1))],17)

    def test_certified_patches(self):
        for key,n in [('627',6),('10',5)]:
            for file,label,total in [('upper','adapted_fp16',n+196),
                    ('moving','repaired',43 if key=='627' else 40)]:
                row=load(file)['results'][key]
                delta=decode(row['patch'])
                self.assertEqual(encode(delta),row['patch'])
                trial=verify(key,delta)
                self.assertEqual(trial,row[label])
                self.assertEqual(trial['total'],total)
                self.assertTrue(trial['accepted'])
                if file=='upper':
                    self.assertEqual(trial['hidden'],n)
                    self.assertEqual(trial,verify(key,read_patch(row['patch'])))
            for rows in load('fixed')['results'][key].values():
                self.assertTrue(all(r['passed']for r in rows))

    def test_bad_replacements(self):
        row=load('moving')['results']['10']
        for corrupt in ('00007e00',row['patch']+row['patch'][:8],row['patch'][:-1]):
            with self.assertRaises(AssertionError):decode(corrupt)
        wrong_case=verify('627',decode(row['patch']))
        self.assertFalse(wrong_case['accepted'])
        self.assertEqual(wrong_case,row['other_case'])

    def test_unrounded_is_not_a_receipt(self):
        for key in ('627','10'):
            r=load('moving')['results'][key]
            self.assertFalse(r['naive']['accepted'])
            self.assertTrue(r['repaired']['accepted'])
            self.assertEqual(r['repaired']['total'],r['naive']['total'])
            self.assertEqual(r['repaired']['hidden'],r['naive']['hidden'])

    def test_corrupted_word_reports(self):
        key='627'
        row=load('upper')['results'][key]
        delta=decode(row['patch'])
        delta[np.flatnonzero(delta[196:])[0]+196]=0
        result=verify(key,delta)
        self.assertFalse(result['certified'])
        self.assertFalse(result['actor_pass'])

    def test_exact_polar_relaxation(self):
        # For random sparse perturbations, reconstruct all five active
        # preactivation shifts exactly and check support-function planes.
        rng=np.random.default_rng(96602)
        for key in ('627','10'):
            X=reference(key)[0]
            latent=dense_coordinates(X)
            active=(0,7,3,5,1)
            for k in (5,9,23,86):
                u=[F()]*86
                for j in rng.choice(86,k,replace=False):
                    u[j]=F(int(rng.choice([-1,1])),32)
                v=[F()]*5
                for j,s in enumerate(active):
                    v[j]=(dot(X[s],u)-dot(latent[s][:5],v))/latent[s][j]
                self.assertLessEqual(dot(v,v),dot(u,u))
                for s in active:self.assertEqual(dot(X[s],u),dot(latent[s][:5],v))
                a=[F(int(rng.integers(-32,32)),16)for _ in active]
                scores=sorted([dot(a,col)**2 for col in zip(*(X[s]for s in active))],reverse=True)
                price=F(11,1000)
                upper=sum(scores[:5])+sum(max(0,w-price) for w in scores[5:])
                self.assertLessEqual(2*dot(a,[dot(X[s],u)for s in active])-dot(u,u)-price*(k-5),upper)

    def test_support_bounds(self):
        total=load('total')
        self.assertEqual(total['kernel'],tag(enhanced()))
        for key,n in [('627',20),('10',18)]:
            self.assertEqual(total['results'][key]['minimum'],n)
            for label,row in total['results'][key]['branches'].items():
                self.assertLess(row['bound'],0)
                self.assertGreaterEqual(row['minimum'],n)
                self.assertEqual(row['tail']['supports'],48)
                self.assertGreater(row['enumerated']['supports'],0)
                self.assertGreaterEqual(row['tail']['slack_grid'],0)

    def test_weaker_trees(self):
        for key,n in [('627',2),('10',1)]:
            for name,row in load('weak')['results'][key].items():
                self.assertFalse(row['full_tree'])
                self.assertEqual(row['hidden'],n+(name!='sign'))
                self.assertGreater(row['rational_min_times_1e15'],10**15//32768)
                for bits,margin in row['finite_min'].items():
                    self.assertGreaterEqual(margin,1<<(int(bits)-15))


if __name__=='__main__':
    unittest.main()
