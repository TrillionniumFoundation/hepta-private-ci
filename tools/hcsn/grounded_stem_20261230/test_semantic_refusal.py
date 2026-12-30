"""Check refusal under state changes with original VM gates and finite order classes."""
from collections import Counter
from itertools import product
import json
import unittest
from desktop_expand import pick
from semantic_refusal import agree,checked,MIN,MAX_R,MIN_R,PENALTY


def columns(raw,b):
    return [r-PENALTY*i for r,i in zip(raw,b,strict=True)]


def finite():
    # Representative boundary values with three distinct admissible scores.
    values=(MIN_R,MIN-1,MIN,MIN+1,MAX_R)
    counts=Counter()
    for n in range(1,5):
        for raw in product(values,repeat=n):
            states={}
            for b in product((0,1),repeat=n):
                before,pointer,after=checked(raw,columns(raw,b),b,pick)
                expected=pointer if pointer>=0 and not b[pointer] else -1
                if after!=expected or after not in (-1,before):
                    raise ValueError('refusal invariant')
                if before>=0 and after<0:
                    counts['prior_redirect' if pointer>=0 else 'prior_tie_resolution']+=1
                counts['inputs']+=1
                states[b]=after
            for b,old in states.items():
                for i,flag in enumerate(b):
                    if not flag:
                        new=b[:i]+(1,)+b[i+1:]
                        if states[new] not in (-1,old):
                            raise ValueError('nonmonotone eligibility')
                        counts['single_disable']+=1
    return counts


class TestRefusal(unittest.TestCase):
    def test_redirect(self):
        self.assertEqual(agree([2800,2600],[-1296,2600],[1,0]),(1,0,-1))
        self.assertEqual(agree([2600,2600],[-1496,2600],[1,0]),(1,-1,-1))

    def test_usable(self):
        self.assertEqual(agree([2800,2600],[2800,-1496],[0,1]),(0,0,0))
        self.assertEqual(agree([],[],[]),(-1,-1,-1))
        self.assertEqual(agree([MIN],[MIN],[0]),(0,0,0))
        self.assertEqual(agree([MIN-1],[MIN-1],[0]),(-1,-1,-1))
        xs=[MIN]*63+[MIN+1]
        self.assertEqual(agree(xs,xs,[0]*64),(63,63,63))

    def test_negative(self):
        for args in [([2600],[2600],[1]),([2600],[2600],[False]),([MIN],[],[0]),
                     ([MAX_R+1],[MAX_R+1],[0]),([0]*65,[0]*65,[0]*65)]:
            with self.assertRaises(ValueError):
                agree(*args)

    def test_finite(self):
        result=finite()
        self.assertEqual(result['inputs'],11110)
        self.assertGreater(result['prior_redirect'],0)
        print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    unittest.main()
