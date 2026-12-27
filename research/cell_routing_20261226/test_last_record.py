"""Verify public aggregate identities independently of the local, transient CUDA checkpoints."""
from copy import deepcopy
import json
import unittest

from open_decoder import BASE,require


def load(tag):
    return json.loads((BASE/(tag+".json")).read_bytes())


def check(key,x):
    teachers = {k:load("open_teacher_"+k) for k in ("s","q")}
    baseline = sum(v[1] for k,v in teachers[key]["counts"].items()
                   if k.startswith("free_") and "train" not in k)
    require(x["key"]==key and x["links"]=={k:r["traces"] for k,r in teachers.items()},"source")
    require(len(x["results"])==11 and x["study"]["initial"]["rank"]==16,"arms")
    arms = set()
    total = visits = 0
    for name,meta in x["study"]["details"].items():
        n = sum(meta["source"].values())
        expected = 64 if name=="gold" else 4 if name=="pair_once" or (name=="other_once" and key=="s") else 0
        require(n==expected and meta["prefix_error"]<1e-7,"training")
        fit = meta["training"]
        for method,score in fit.items():
            rows = score["rows"]
            require(rows==(176 if name=="gold" else 2*n) and 0<=score["correct"]<=rows and
                    score["quadratic"]+1e-7>=fit["direct"]["quadratic"],"objective")
            if method=="stream":
                require(score["correct"]==fit["direct"]["correct"],"same training prediction")
                continue
            tag = name+"_"+method
            arms.add(tag)
            v = x["results"][tag]
            counts = [sum(group) for group in zip(*v["counts"].values(),strict=True)]
            solved,new,loss,both = v["change"]
            require(counts[:2]==[78,solved] and baseline+new-loss==solved and
                    0<=both<=new and v["decisions"][0]==counts[0]+counts[2],"ledger")
            require(not v["verify"]["changes"] and not v["controls"]["changes"] and
                    v["verify"]["positions"]==v["decisions"][0] and v["controls"]["positions"]==32,
                    "observed argmax")
            if method=="guarded":
                require(not v["vocabulary"]["anchor"]["top"] and v["vocabulary"]["anchor"]["mean"]<1e-6,
                        "protected sample")
            if n==0:
                require(v["install"]["changed"]==0 and not new and not loss and
                        all(v["vocabulary"][k]["mean"]==0 for k in ("anchor","held")),"no edit")
            total += counts[0]
            visits += v["decisions"][0]
    require(arms==set(x["results"]),"all variants")
    return total,visits


class Recorded(unittest.TestCase):
    def test_episodes(self):
        self.assertEqual(check("s",load("last_edit_s")),(858,1755))
        self.assertEqual(check("q",load("last_edit_q")),(858,1253))

    def test_bad_summary(self):
        x = load("last_edit_q")
        for key in ("pair_free_direct","other_once_direct"):
            y = deepcopy(x)
            y["results"][key]["install"]["changed"] = 1
            with self.assertRaises(ValueError):
                check("q",y)
        x["results"]["gold_direct"]["verify"]["positions"] -= 1
        with self.assertRaises(ValueError):
            check("q",x)
