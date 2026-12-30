import json,unittest
import numpy as np
from . import bind_cell as b,bind_eval as a,massive_cell as m


class TestBound(unittest.TestCase):
    def test_ambiguity(self):
        for k,v in (("zh","不要删除日程"),("en","set an alarm or a meeting"),("es","no borres la alarma"),
                    ("fr","annuler puis ajouter une reunion"),("en","move my meeting")):
            self.assertEqual(b.match(k,v)[1],-1)

    def test_event(self):
        for k,v,f,j in (("zh","删除日程",1,1),("en","create a list",2,0),("es","cual es mi alarma",0,2),
                        ("fr","ajoute aux courses",2,0)):
            self.assertEqual(b.match(k,v)[1],m.LANG.index(k)*9+f*3+j)

    def test_columns(self):
        for i in range(13):
            for j in range(3):
                w=b.extra([i if k==j else 0 for k in range(3)])
                self.assertEqual(np.count_nonzero(w),0 if not i else 12 if i==1 else 36)
                self.assertEqual(np.count_nonzero(w[np.arange(36)%3!=j]),0)

    def test_no_fallback(self):
        x=np.array([[1,0,1,1],[2,0,1,2],[3,0,1,3]])
        y=x.copy()
        y[2,2]=2
        self.assertEqual(b.select(x,y,False)["use"],0)
        self.assertEqual(b.select(x,y,True)["use"],2)
        y[2,2]=1
        self.assertEqual(b.select(x,y,False)["use"],2)

    def test_table(self):
        cfg=json.loads((m.HERE/"bind_plan.json").read_bytes())
        for j,v in enumerate(cfg["writes"]["steps"]):
            table=b.tensor(m.content()[1],a.configs(cfg)["step"+str(j)])
            self.assertEqual(m.c.fingerprint(table),v["logical"])
            self.assertEqual(v["before"]==v["after"],v["changed"]==0)
