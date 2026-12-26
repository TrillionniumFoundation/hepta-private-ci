from itertools import product
from unittest import TestCase
from . import law as a


class Enclosure(TestCase):
    def test_information(self):
        x,y=[1,2,5],[2,3,3]
        for m in (1,2,3):
            pairs=list(zip(x,y,strict=True))
            ref=[]
            for row in product(pairs,repeat=m):
                u=v=1
                for k,h in row:
                    u*=k
                    v*=h
                ref.append((u,v))
            split=[]
            for k,h in pairs:
                j,left,right,z,_=a.refinement(k,h,64)
                split.extend(((left,left*z),(right,right*z*a.Q(65,64))))
            finer=[]
            for row in product(split,repeat=m):
                u=v=1
                for k,h in row:
                    u*=k
                    v*=h
                finer.append((u,v))
            for weight in (a.Q(7,10),a.Q(1),a.Q(11,10),a.Q(2)):
                simple=sum(min(weight*u,v) for u,v in ref)
                extra=sum(min(weight*u,v) for u,v in finer)
                self.assertLessEqual(extra,simple)

    def test_discard(self):
        half=a.S//2
        x=a.np.array([a.S-half,half-1,0],dtype=a.np.uint64)
        y=a.np.array([0,half-1,half],dtype=a.np.uint64)
        case=a.evidence((x,y),64,455,False)
        self.assertEqual(case["missing"],[1,1])
        self.assertEqual(case["index"],0)
        self.assertFalse(case["success"])

    def test_links(self):
        read=a.p.a.read
        fixed=read("../student_teacher_ratio/fit")["affinity"][0]
        self.assertEqual(read("../student_teacher_ratio/power")["general"]["affinity"],fixed)
        self.assertEqual(read("../student_teacher_round/rechecked")["verified"]["first"],a.CAP)
