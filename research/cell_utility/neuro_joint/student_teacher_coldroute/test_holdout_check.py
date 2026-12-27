from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .bridge import prepare
from .holdout import plans,trace,commit
from .holdout_check import rows,verify
from .holdout_score import assess
from .native import executable,native


class Cross(TestCase):
    def test_native(self):
        groups=[[(j%3,t,3*g+t,(t+j+g)%2) for t in range(3) for j in range(m)]
                for g,m in enumerate((6,29,32,25))]
        orders=[(1,2,3,0),(0,1,2,3),(2,1,0,3),(3,0,1,2)]
        case="mms"
        with TemporaryDirectory() as directory:
            binary=Path(directory)/"probe"
            executable(binary)
            for name in ("7","old"):
                heads=plans(case)[name]
                replays=[]
                direct=[]
                for index,o in enumerate(orders):
                    items=[groups[j] for j in o]
                    replays.append(trace(o,prepare(items),heads,case))
                    _,matrix=native(binary,items)
                    forced={case:{"sides":[0,1,0,0]}}
                    direct.append(list(rows(items,o,case,name,heads,forced,index,matrix["mask"])))
                record=commit(replays,heads,case,groups)
                answer=assess(case,groups,replays,heads,record)
                self.assertEqual(verify(case,direct,record,answer),17)
                record["actions"]="0"*64
                self.assertRaises(ArithmeticError,verify,case,direct,record,answer)
