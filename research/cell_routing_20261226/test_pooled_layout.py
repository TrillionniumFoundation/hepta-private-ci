"""Recalculate the dimensions, traffic, errors and medians without NumPy."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from unittest import TestCase

HERE=Path(__file__).resolve().parent
D=384


def read(name):
    b=(HERE/("pooled_"+name+".json")).read_bytes()
    return json.loads(b),sha256(b).hexdigest()


def check(doc):
    def need(x):
        if not x:
            raise ValueError("inconsistent layout")
    reference,pin=read("scores")
    need(doc["previous"]==pin and doc["source"]==reference["inputs"]==read("source")[1])
    need(set(doc["cases"])==set(reference["cases"])=={t+str(n) for t in "cd" for n in [2,5,10]})
    for key,c in doc["cases"].items():
        k,n=(77 if key[0]=="c" else 7),int(key[1:])
        need(c["shots"]==n and c["k"]==k and c["solve_size"]==min(D,k*(n-1)))
        dense=c["dense_arrays"]
        need(dense==4*reference["cases"][key]["partitions"]["one_block_bytes"]==32*(D*D+k*D+k))
        need(0<=c["max_compact_error"]<1.e-10 and len(c["removed"])==4)
        def verify(row,keep,center):
            participants=len(keep)
            N=sum(i%4 in keep for i in range(n*k))
            need(row["workers"]==keep and 0<=row["error"]<1.e-10)
            need(row["arrays"]==8*(N*D+participants*k))
            need(row["origin_upload"]==8*center*participants*(1+D))
            need(row["broadcast"]==8*center*participants*D)
            need(type(row["rebuild_ns"]) is int and row["rebuild_ns"]>0)
        verify(c["full"],list(range(4)),True)
        for j,both in enumerate(c["removed"]):
            need(len(both)==2)
            for centered,row in enumerate(both):
                verify(row,[i for i in range(4) if i!=j],centered)
        t=c["timing"]
        need(set(t["samples"])==set(t["medians"])=={"bp","dense","compact"})
        for algo,pairs in t["samples"].items():
            need(len(pairs)==30 and all(type(x) is int and type(y) is int and 0<x<y for x,y in pairs))
            need(t["medians"][algo]==[median(z) for z in zip(*pairs,strict=True)])


class Layout(TestCase):
    def setUp(self):
        self.d,self.pin=read("layout")

    def test_frozen(self):
        self.assertEqual(self.pin,"a58490e968af26282b9d60f0e2b69843f4cdf4bbdb1f29310c192e7312349f00")
        check(self.d)

    def test_missing_counts(self):
        self.d["cases"]["d5"]["full"]["arrays"]-=4*8*7
        self.assertRaises(ValueError,check,self.d)

    def test_stale_basis(self):
        self.d["cases"]["d10"]["removed"][0][1]["origin_upload"]=0
        self.assertRaises(ValueError,check,self.d)

    def test_wrong_workers(self):
        self.d["cases"]["c2"]["removed"][3][0]["workers"]=[0,1,3]
        self.assertRaises(ValueError,check,self.d)

    def test_published_median(self):
        self.d["cases"]["c5"]["timing"]["medians"]["bp"][1]+=1
        self.assertRaises(ValueError,check,self.d)

    def test_missing_trial(self):
        self.d["cases"]["d2"]["timing"]["samples"]["dense"].pop()
        self.assertRaises(ValueError,check,self.d)
