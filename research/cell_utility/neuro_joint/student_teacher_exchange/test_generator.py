from unittest import TestCase

from . import generator as g

np,m,t = g.np,g.m,g.t


class Projection(TestCase):
    def test_profiles(self):
        seed = 47
        for key in g.PANEL:
            profile = g.profiles(seed,key,1)
            self.assertTrue((profile==g.profiles(seed,key,1)).all())
            self.assertEqual(profile.shape,(48,))
            self.assertTrue((profile>=0).all() and (profile<288).all())
            if key==t.ONE:
                self.assertEqual(len(set(profile)),1)
            elif key==t.HIDDEN:
                self.assertEqual([sum(a<=v<b for v in profile) for a,b in t.t.INTERVALS],[16,16,16])
            elif key==t.SIZES:
                self.assertTrue((profile>=96).any())

    def test_edges(self):
        with g.library() as (fn,cc):
            cdf = np.random.default_rng(129).integers(0,7,size=(288,132,4),dtype=np.uint64)
            cdf.sort(axis=2)
            table = (6,cdf)
            count = g.endpoints(fn,table)
            self.assertEqual(count,288*132*10)
            persons = g.profiles(12,t.SIZES,0)
            teachers = g.initial(12,t.SIZES,0)
            rng = g.random(12,t.SIZES,0,g.PREFIX)
            numbers = rng.integers(0,6,size=(m.P,m.B),dtype=np.uint64)
            codes,final = g.simulate(fn,table,persons,teachers,numbers)
            for j,profile in enumerate(persons):
                actor = int(teachers[j])
                for draw,code in zip(numbers[j],codes[j],strict=True):
                    self.assertEqual(code,np.searchsorted(cdf[profile,actor],draw,side="right"))
                    actor = (actor+1+g.x.ALPHABET[code])%132
                self.assertEqual(final[j],actor)
            numbers[0,0] = 6
            self.assertRaises(ArithmeticError,g.simulate,fn,table,persons,teachers,numbers)
