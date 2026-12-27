from pathlib import Path
from itertools import combinations_with_replacement, permutations
from collections import Counter
import unittest,json,random
from exit_cross import decompose,CELLS,METRICS,HERE
from response import counts,events,pattern,combine,align


def fixture(seq):
    groups={k:[dict.fromkeys(METRICS,pattern(t)[j]) for t in seq] for j,k in enumerate(CELLS)}
    rec=decompose(groups)
    rec['same_prefix']=0
    return rec


class BinaryTypes(unittest.TestCase):
    def test_small_universe(self):
        # All multisets of four binary response vectors. Group independently by released marginals.
        values={}
        inputs={}
        for seq in combinations_with_replacement(range(16),4):
            doc=fixture(seq)
            key=(tuple(doc['totals'][c]['correct'] for c in CELLS),
                 tuple(v['both'] for v in doc['paired']['correct'].values()),
                 doc['effects']['correct']['positive'],doc['effects']['correct']['negative'])
            state=Counter(seq)
            vector=tuple(state[i] for i in range(16))
            values.setdefault(key,set()).add(vector)
            inputs[key]=doc
        for key,v in values.items():
            self.assertEqual(set(map(tuple,counts(inputs[key],'correct'))),v)

    def test_mechanism(self):
        z=[0]*16
        z[8]=2
        z[10]=1
        z[12]=3
        z[14]=4
        values=events(z)
        self.assertEqual(values['gain_joint_required'],2)
        self.assertEqual(values['gain_answer'],1)
        self.assertEqual(values['gain_history'],3)
        self.assertEqual(values['gain_both_sufficient'],4)

    def test_alignment(self):
        rng=random.Random(778)
        for _ in range(96):
            digits=[rng.randrange(16) for _ in range(5)]
            success=[v&rng.randrange(16) for v in digits]
            if rng.randrange(2):
                success[0]=rng.randrange(16)
            same=rng.randrange(4)
            expected=set()
            for seq in permutations(digits):
                pairs=tuple(sorted(zip(success,seq)))
                if any(s&f!=s for s,f in pairs):
                    continue
                if sum(all(pattern(k)[:2]==pattern(k)[2:] for k in a) for a in pairs)>=same:
                    expected.add(pairs)
            actual=[tuple(sorted(v)) for v in align(
                [success.count(k) for k in range(16)], [digits.count(k) for k in range(16)], same)]
            self.assertEqual(set(actual),expected)
            self.assertEqual(len(actual),len(expected))

    def test_receipt(self):
        p=HERE/'response.json'
        if not p.exists():
            self.skipTest('requires the exit receipt')
        self.assertEqual(combine(json.loads((HERE/'exit.json').read_bytes())),json.loads(p.read_bytes()))


if __name__=='__main__':
    unittest.main()
