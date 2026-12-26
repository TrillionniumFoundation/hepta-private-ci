from unittest import TestCase

from . import probe as p

w=p.w


def blocks():
    return {k:b"".join(w.FIXTURE.pack(k-1,j,1)+bytes(int(m==k+j) for m in range(w.N))+bytes([j%2])
                    for j in range(3)) for k in p.IDS}


class Probe(TestCase):
    def test_star_and_chain(self):
        fixture=blocks()
        owners={i:w.Owner(i,v) for i,v in fixture.items()}
        quotes={i:p.quote(owner) for i,owner in owners.items()}
        for star in (False,True):
            got,n,_=p.collect(fixture,star,p.LENGTH)
            self.assertEqual(got,quotes)
            self.assertEqual(n,sum(30+2*len(p.subtree(i,star)) for i in p.IDS))
            got,n,_=p.collect(fixture,star,p.RECORD)
            self.assertEqual(n,sum(sum(quotes[j] for j in p.subtree(i,star)) for i in p.IDS))
            self.assertEqual(got,{(i,s):tuple(owner.bases[s]) for i,owner in owners.items() for s in range(3)})

    def test_invalid(self):
        with self.assertRaises(ArithmeticError):
            p.collect({},True,p.RECORD)
        with self.assertRaises(ArithmeticError):
            p.collect(blocks(),True,0)
