import unittest
from io import BytesIO
from .replay import old,sequence
from .model import Block,totals,legacy,serialize,finalize,SPLITS
from ..student_teacher_crossstream.student import select


class Exhaust(unittest.TestCase):
    def test_order_and_every_split(self):
        data={i:((i%9,bytes([i%10])),int(i%5==0)) for i in range(103)}
        banks=[list(range(30)),list(range(30,62)),list(range(62,103))]
        book=Block(data,banks,totals())
        states=[[[[],[],[]] for _ in range(2)] for _ in SPLITS]
        for i in (2,19,6,2,8,3):
            pair=(i,bytes([i]))
            act,support=finalize(book.query(pair))
            for j,source in enumerate(SPLITS):
                for col,key in enumerate(pair):
                    for t,n in enumerate(source):
                        hits=states[j][col][t]
                        if len(hits)<n and all(data[k][0][col]!=key for k in hits):
                            match=[v for v in banks[t] if data[v][0][col]==key]
                            if match:
                                hits.append(match[-1])
                    for arm in range(3):
                        votes=[]
                        for t,n in enumerate(source):
                            if not n:
                                continue
                            hits=states[j][col][t]
                            ids=select(banks[t],n)
                            ballot=[ids,hits,ids[:len(hits)]][arm]
                            votes.extend(data[m][1] for m in ballot if data[m][0][col]==key)
                        self.assertEqual(act[arm,col,j].tolist(),
                                         [bool(votes) and all(votes),4*sum(votes)>votes.count(0)])
                        self.assertEqual(support[arm,col,j],bool(votes))

    def test_reject_changed_old_bits(self):
        with self.assertRaises(ValueError):
            old([b"\0"],[BytesIO(b"\1")])
