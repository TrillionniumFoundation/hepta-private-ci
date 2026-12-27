"""Enumerate all four-way equality partitions for one to three independent items."""
import unittest,itertools
from triangles import cases


def row(a,b,c,d):
    values=dict(cancel_either=a==d and (a!=b or a!=c),cancel_both=a==d and a!=b and a!=c,
                joint_novel=d not in (a,b,c),only_joint=a==b==c!=d,
                upper_hidden_by_lower=a!=c and b==d,lower_hidden_by_upper=a!=b and c==d,
                single_disagreement=b!=c)
    for k,v in [('lower',b),('upper',c)]:
        values[k+'_cancelled']=a==d!=v
        values[k+'_joint_only']=a==v!=d
        values[k+'_retained']=a!=d==v
        values[k+'_third']=len({a,v,d})==3
    return tuple(int(x) for x in (a!=d,a!=b,a!=c,b!=d,c!=d)),values


class Bounds(unittest.TestCase):
    def test_all_small_margins(self):
        states=[]
        for v in itertools.product(range(4),repeat=4):
            item=row(*v)
            if item not in states:
                states.append(item)
        for n in (1,2,3):
            items={}
            for sample in itertools.combinations_with_replacement(states,n):
                m=tuple(sum(r[0][i] for r in sample) for i in range(5))
                data=items.setdefault(m,{})
                for k in states[0][1]:
                    value=sum(r[1][k] for r in sample)
                    data.setdefault(k,[]).append(value)
            for m,raw in items.items():
                expected={k:[min(v),max(v)] for k,v in raw.items()}
                self.assertEqual(cases(n,*m),expected,(n,m))

    def test_time_bounds(self):
        import json
        from temporal import evaluate,HERE,nested
        from triangles import infer
        data=json.loads((HERE/'counter.json').read_bytes())
        simple=json.loads((HERE/'triangles.json').read_bytes())
        proof=json.loads((HERE/'temporal.json').read_bytes())
        self.assertEqual(infer(data),simple)
        self.assertEqual(len(nested()),154)
        self.assertEqual(evaluate(data,proof['certificates']),proof)
        proof['certificates']['novel_128'][0]['dual'][0]='500'
        with self.assertRaises(AssertionError):
            evaluate(data,proof['certificates'])

    def test_inconsistent(self):
        with self.assertRaises(ValueError):
            cases(4,0,0,0,1,1)


if __name__=='__main__':
    unittest.main()
