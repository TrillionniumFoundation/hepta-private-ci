from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .bridge import prepare
from .holdout import plans
from .native import native,executable
from .remaining import replay
from .remaining_score import evaluate
from .remaining_check import counterfactual,events,verify


class Replay(TestCase):
    def test_masks(self):
        groups=[[(j%4,t,i*3+t,(j+2*t+i)%3==1) for t in range(3) for j in range(n)]
                for i,n in enumerate((10,26,28,14))]
        keys=[tuple(row[0] for row in group) for group in groups]
        with TemporaryDirectory() as out:
            binary=Path(out)/"native"
            executable(binary)
            for order in ([1,0,2,3],[0,1,3,2]):
                stream=[groups[j] for j in order]
                _,array=native(binary,stream)
                for case in ("mobile12","mms","mms12","service"):
                    for name in ("7","old"):
                        heads=plans(case)[name]
                        expected=list(replay(case,heads,order,prepare(stream),keys))
                        records=[]
                        for i,row in enumerate(counterfactual(groups,order,case,name,heads,array["mask"])):
                            ids,branch,z,actions,cost=row
                            self.assertEqual((ids,branch,z,actions,[cost]*len(ids)),expected[i])
                            records.append((branch,z,len(ids),cost,list(events(groups,ids,actions))))
                        result=evaluate(case,heads,groups,keys,expected,None)
                        self.assertEqual(verify(records,case,None,result),6)
