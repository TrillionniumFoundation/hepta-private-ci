import unittest
import numpy as np
from .events import session,prepare,active,words,frame


def r(kind,text="word",action="x"):
    return dict(speaker=kind,text=text,targets=[None,None,action,None,None])


class Events(unittest.TestCase):
    def test_visible(self):
        p = [r("agent"),r("customer","one"),r("customer","two"),r("agent"),
             r("action",action="z"),r("action"),r("customer","ok"),r("agent"),r("customer")]
        key,s = session(dict(delexed=p))
        self.assertEqual(s,[(("one","two"),"z"),(("ok",),"")])
        self.assertEqual(words("Hi <type_42> Hh99 <else>"),("hi","<","<"))
        old,labels,_ = prepare([dict(delexed=p)])
        p[3]["text"] = "unavailable"
        p[4]["text"] = "response"
        p[4]["targets"][2] = "new"
        new,_,_ = prepare([dict(delexed=p)],labels)
        np.testing.assert_equal(old["x"],new["x"])
        np.testing.assert_equal(new["y"],[-1,0])
        np.testing.assert_equal(old["hashes"],new["hashes"])

    def test_history(self):
        a = [r("customer"),r("action"),r("customer"),r("agent")]
        b = [r("customer"),r("agent")]
        data,c,n = prepare([dict(delexed=v) for v in (a,b,[r("agent")])])
        self.assertEqual(n,1)
        x,y,_,m = active(data,list(range(8)),len(c))
        self.assertEqual(m.tolist(),[0,1])
        want = frame(data["x"],np.array([0,1,0]),np.array([2,1,2]),2)
        np.testing.assert_equal(x,want)
        self.assertEqual(y.tolist(),[1,0,0])
