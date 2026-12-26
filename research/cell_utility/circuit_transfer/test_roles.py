from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

import numpy as np

from roles_input import events,progress,shape,U,T,columns,MODULES
from roles_fit import HERE,stats,subtract,solve,predict,choose,PLAN
from roles_eval import contrast,ROUTES,compare


class TestRoles(unittest.TestCase):
    def test_features_ignore_current_response(self):
        a=dict(task_id="local",trial=0,messages=[
            dict(role="user",content="Yes, phone"),
            dict(role="assistant",tool_calls=[dict(name="enable_roaming",arguments={"x":2})]),
            dict(role="user",tool_calls=[dict(name="test")]),
            dict(role="tool",requestor="user",content="private"),
            dict(role="tool",requestor="assistant",content="status active"),
            dict(role="assistant",content="next")])
        items=list(events(a,"gpt"))
        self.assertEqual([r for i,r,b in items],[0,1])
        self.assertEqual(items[0][2],shape("Yes, phone",U)+bytes(64)+progress(-1,-1,0))
        self.assertEqual(items[1][2],shape("Yes, phone",U)+shape("status active",T)+progress(-1,2,1))
        a["messages"][3]["content"]="overdue"
        a["messages"][1]["tool_calls"][0]["arguments"]={"x":100}
        a["messages"][-1]["tool_calls"]=[dict(name="disable_roaming")]
        self.assertEqual(items,list(events(a,"gpt")))
        a["messages"][1]["tool_calls"][0]["name"]="get_customer_by_phone"
        changed=list(events(a,"gpt"))
        self.assertEqual(items[0],changed[0])
        self.assertNotEqual(items[1],changed[1])

    def test_width(self):
        self.assertEqual(len(columns("flat")),65)
        for k in MODULES:
            self.assertEqual(len(set(columns(k))),129)
        self.assertEqual(set().union(*(set(columns(k)) for k in MODULES)),set(range(321)))
        self.assertEqual(len(progress(14,14,200)),64)
        self.assertEqual(len(shape("",T)),64)
        with self.assertRaises(ValueError):
            progress(-1,16,2)

    def test_exact_group_deletion(self):
        rng=np.random.default_rng(411)
        x=rng.integers(2,size=(36,321),dtype=np.int64)
        x[:,0]=np.arange(36)%2
        x[:,64]=1
        x[:,-64:]=x[:,:64]*x[:,0,None]
        y=rng.integers(14,size=36)
        ids=np.arange(len(x))//9
        gh=stats(x,y)
        refs={role:{k:F() for k in MODULES} for role in (0,1)}
        for j in range(4):
            mask=ids==j
            reduced=subtract(gh,stats(x[mask],y[mask]))
            actual=stats(x[~mask],y[~mask])
            for m,n in zip(reduced,actual,strict=True):
                np.testing.assert_array_equal(m,n)
            for k in MODULES:
                pred=predict(x[mask],k,solve(actual,k))
                for r in (0,1):
                    idx=x[mask,0]==r
                    refs[r][k]+=F(int(np.sum(pred[idx]==y[mask][idx])),4*int(idx.sum()))
        route,metrics=choose(x,y,ids,gh)
        for r in (0,1):
            self.assertEqual(metrics[r]["scores"],refs[r])
            self.assertEqual(route[r],max(MODULES,key=lambda k:refs[r][k]))
        with self.assertRaises(ValueError):
            subtract(gh,gh)
        with self.assertRaises(ValueError):
            choose(x,y,[0]*len(x),gh)

    def test_tie(self):
        x=np.zeros((6,321),np.int64)
        x[:,0]=[0,1]*3
        x[:,64]=1
        y=np.zeros(6,np.int64)
        self.assertEqual(choose(x,y,[0,0,1,1,2,2],stats(x,y))[0],"UU")

    def test_role_marginals_and_joint(self):
        rows={a+b:dict(full=F(ord(a)+3*ord(b),400)) for a,b in ROUTES}
        for k in ROUTES:
            report=contrast(rows,k)
            self.assertEqual(report["learned"],rows[k])
            self.assertEqual(report["matched"],report["uniform"])
        s={k:dict(full=F(),tools=F()) for k in ("flat","reply","typed","uniform","matched","learned")}
        self.assertFalse(compare(s)["joint"])
        s["learned"]["full"]=F(1,2)
        self.assertTrue(compare(s)["joint"])
        s["flat"]["tools"]=F(1,2)
        self.assertFalse(compare(s)["joint"])

    def test_lock(self):
        self.assertEqual(sha256((HERE/"ROLES_PLAN.md").read_bytes()).hexdigest(),PLAN)
        raw=(HERE/"roles_lock.json").read_bytes()
        record=json.loads(raw)
        self.assertEqual(sum(v["search"] for v in record["records"].values()),1020)
        for f,d in record["code"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),d)
        score=json.loads((HERE/"roles_score.json").read_bytes())
        self.assertEqual(score["lock"],sha256(raw).hexdigest())
        for f,d in score["files"].items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),d)


if __name__=="__main__":
    unittest.main()
