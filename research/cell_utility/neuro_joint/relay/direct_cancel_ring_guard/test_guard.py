from hashlib import sha256
from unittest import TestCase
from ..direct_cancel_read.task import Case
from ..direct_cancel_graph.edges import summarize,merge
from .replay import panel,audit_cell,group


class Tool:
    def get_flight_status(self,number,day):
        return "cancelled" if int(number)%3==0 else "on time"


def sample():
    day = "2024-05-16"
    own = [{("old"+str(i),day):("available" if i<4 else "cancelled")} for i in range(8)]
    counts = list(map(summarize,own))
    tables = [(local,dict(ring=merge([counts[i],counts[i-1]]),dense=merge(counts)))
              for i,local in enumerate(own)]
    rows = []
    labels = {}
    for i in range(8):
        group = []
        for j in range(9):
            key = str(i*9+j)
            group.append((b"",key,str(i),Case(((key,day),),1,False,False,False)))
            labels[key] = "confirm" if int(key)%3==0 else "decline"
        rows.append(group)
    return rows,tables,labels


class Test(TestCase):
    def test_joint_policy(self):
        requests,tables,labels = sample()
        data,bills = panel(Tool(),requests,tables,"fixed",sha256())
        for stream in data:
            for k,base,values in stream[:8]:
                for arm in ("ring","dense"):
                    self.assertEqual(values[arm,0],values[arm,8])
        results = group([audit_cell(s,labels) for s in data],[bills])
        for arm,v in results["rules"].items():
            self.assertEqual(v["wire"],828+(644 if arm.endswith("8") else 0))
            direction,s = arm.split("/")
            self.assertEqual(v["metrics"]["project/0"][0],results["controls"][direction+"/local"])
            if s=="0":
                target = "dense" if direction=="ring" else "ring"
                self.assertEqual(v["metrics"]["proposal"][0],results["controls"][target+"/local"])

    def test_missing_table(self):
        requests,tables,labels = sample()
        tables[0][1]["ring"] = tables[0][1]["dense"]
        with self.assertRaises(ValueError):
            panel(Tool(),requests,tables,"fixed",sha256())