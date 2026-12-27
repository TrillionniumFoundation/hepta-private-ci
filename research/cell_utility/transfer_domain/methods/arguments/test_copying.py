from collections import Counter
import unittest

from .copying import Context,add,inspect,norm,span,walk


def user(text):
    return dict(speaker="USER",utterance=text)


def system(text,values):
    return dict(speaker="SYSTEM",utterance=text,frames=[
        dict(service="example",service_call=dict(method="search",parameters=args))
        for args in values])


class Copy(unittest.TestCase):
    def test_boundaries(self):
        self.assertTrue(span(norm("a-b"),norm("A b c")))
        self.assertFalse(span(norm("1"),norm("11")))
        self.assertFalse(span(norm(""),norm("a")))
        ctx = Context((("USER","one"),("USER","two")),(),())
        k,v,c,m = next(inspect(ctx,("e","m",(("q","one two"),)),{}))
        self.assertFalse(c["prior"])

    def test_causality(self):
        d = dict(turns=[user("x"),system("tomorrow",[dict(when="tomorrow")]),
                        user("yes"),system("no",[dict(when="tomorrow")])])
        (first,a),(later,b) = list(walk(d,Counter()))
        self.assertFalse(next(inspect(first,a,{}))[2]["visible"])
        self.assertTrue(next(inspect(later,b,{}))[2]["visible"])
        self.assertFalse(first.prior)
        self.assertEqual(len(later.prior),1)
        d["turns"][1] = system("other",[dict(when="another")])
        self.assertEqual(first,next(walk(d,Counter()))[0])

    def test_last_and_fallback(self):
        c = Context((("USER","x"),),(("s","m",(("k","v"),)),
                    ("s","f",(("k","winner"),)),("t","m",(("k","last"),))),())
        a = ("s","m",(("k","WINNER"),("q","cold")))
        p = list(inspect(c,a,dict(q={("cold",):7,("rain",):7})))
        self.assertTrue(p[0][2]["prior"])
        self.assertFalse(p[0][2]["substring"])
        self.assertEqual(p[0][3]["carry"],(True,True))
        self.assertFalse(p[1][2]["prior"])
        self.assertTrue(p[1][2]["dictionary"])
        self.assertEqual(p[1][3]["backoff"],(True,True))
        t = Counter()
        add(t,p)
        self.assertEqual(t["carry_attempts"],1)
        self.assertEqual(t["carry_complete"],0)
        self.assertEqual(t["backoff_complete"],1)

    def test_empty_and_extra(self):
        d = dict(turns=[user("x"),system("a",[{},dict(when="t")]),
                        system("b",[dict(when="u")])])
        t = Counter()
        self.assertEqual(len(list(walk(d,t))),1)
        self.assertEqual(t["parallel_extra"],1)
        self.assertEqual(t["without_user"],1)
        add(t,[])
        self.assertEqual(t["empty"],1)
        self.assertEqual(t["current_complete"],1)
        self.assertEqual(t["carry_attempts"],0)
