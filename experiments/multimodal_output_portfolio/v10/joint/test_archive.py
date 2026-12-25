"""Reconcile published aggregates without research-host data. Optionally compile Rust."""
from network import *
from train import tag
from test_network import example
from rust_check import compile_in,check,FULL,BASE,aggregate,request_bytes,model_bytes
import unittest, subprocess, tempfile, shutil


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


class ArchiveTests(unittest.TestCase):
    def test_selections(self):
        dev=read("dev_select")
        all_digests=set()
        for f in range(3):
            ren=read("training_"+str(f))
            self.assertEqual(set(ren),{tag(mode,seed,r) for mode in MODES for seed in SEEDS for r in (0.,ETA)})
            for key,row in ren.items():
                self.assertEqual(row["first"][0],0)
                self.assertEqual(row["last"][0],128)
                self.assertLess(row["last"][1],row["first"][1])
                for edge in ("first","last"):
                    self.assertLessEqual(row["selected"][2],row[edge][2])
                self.assertEqual(len(row["distance"]),11)
                self.assertGreater(min(row["distance"].values()),0.)
                all_digests.add(row["digest"])
            scored=np.log(np.mean([np.exp(ETA*r["selected"][2]) for r in ren.values()]))/ETA
            self.assertAlmostEqual(scored,dev["dev"][f]["score"],places=12)
        self.assertEqual(len(all_digests),90)
        self.assertEqual(dev["compressed"],min(dev["dev"][1:],key=lambda a:a["score"])["projection"])

    def test_interventions(self):
        paired=read("comparisons")
        for f in range(3):
            original=read("analysis_"+str(f))
            average=read("repair_average_"+str(f))
            zero=read("repair_zero_"+str(f))
            for row in average["audit"]["models"].values():
                self.assertEqual(row["init_drift"],0)
                self.assertLess(row["unknown_mean_gap"],1.e-12)
            for name in ("reference","additional"):
                for key,values in paired[name][str(f)].items():
                    before,after,alt=[a[name]["summary"][key]["ce"][0] for a in (original,average,zero)]
                    self.assertAlmostEqual(after,values["average"],places=12)
                    self.assertAlmostEqual(alt,values["zero"],places=12)
                    for candidate,other in (("vs_zero",alt),("original",before),("v9plain",paired[name]["v9plain"]),
                                           ("v9event",paired[name]["v9event"])):
                        self.assertAlmostEqual(after-other,values[candidate][0],places=12)
                    for table in (original,average):
                        group,c=key.split("-")
                        runs=[table[name]["runs"][tag(group,j,float(c))] for j in SEEDS]
                        for r in runs:
                            self.assertEqual(sum(r["counts"]),table[name]["n"])
                            self.assertLess(r["max_error"],1.e-10)
                            self.assertEqual(int(np.dot(r["counts"],WIDTH)),r["extra_rows"])
                        score=np.log(np.exp(ETA*np.array([r["ce"] for r in runs])).mean(0))/ETA
                        np.testing.assert_allclose(score,table[name]["summary"][key]["ce"],atol=1.e-12,rtol=0.)
                    for table in (original,average,zero):
                        d=table[name]["decomposition"][group]
                        self.assertAlmostEqual(d["effect"][0],sum(d["effect"][1:]),places=13)
                        j=int(float(c)!=0.)
                        self.assertAlmostEqual(d["ce"][j][j],table[name]["summary"][key]["ce"][0],places=12)
                        self.assertAlmostEqual(d["ce"][j][j]-d["ce"][j][2],d["equal_frequency"][j]["d"],places=12)

    def test_cost(self):
        result=read("rust_results")
        self.assertEqual(result["source_sha256"],hashlib.sha256((HERE/"joint_forward.rs").read_bytes()).hexdigest())
        archive=read("repair_average_1")
        pooled=[]
        for name in ("reference","additional"):
            rows=result[name]["runs"]
            for key,row in rows.items():
                self.assertEqual(row["counts"],archive[name]["runs"][key]["counts"])
                self.assertEqual(row["media_byte_errors"]+row["action_errors"],0)
                self.assertLess(max(row["gap"]),1.e-10)
                self.assertAlmostEqual(row["ce"],archive[name]["runs"][key]["ce"][0],places=12)
                self.assertEqual(row["sparse_mac"],BASE*row["n"]+32*int(np.dot(row["counts"],WIDTH)))
                self.assertEqual(row["dense_mac"],FULL*row["n"])
                pooled.append(row)
            self.assertEqual(aggregate(list(rows.values())),result[name]["summary"])
        self.assertEqual(aggregate(pooled),result["overall"])


@unittest.skipUnless(shutil.which("rustc"),"requires rustc")
class RustTests(unittest.TestCase):
    def test_branches(self):
        actor,words,labels,a,v=example()
        a,v=[np.rint(u*255.)/255. for u in (a,v)]
        words[3]="OTHER"
        row=actor,words,labels,a,v
        _,x,y=packet(row)
        prep=prepare(x,y,1)
        p=start(28,32,(54,54,54))
        p["actor"][:]=0.
        n=len(actor)
        with tempfile.TemporaryDirectory() as tmp:
            binary=compile_in(Path(tmp))
            for action in range(4):
                p["prior"][:]=0.
                p["prior"][action]=2.
                result=check(binary,p,prep,row)
                self.assertEqual(result["counts"][action],n)
            p["prior"][:]=0.
            self.assertEqual(check(binary,p,prep,row)["counts"][0],n)
            wire=model_bytes(p,prep)+request_bytes(words,a[:,:20],v[:,:5])
            for broken in (wire[1:],wire[:-1],wire+b"\0"):
                done=subprocess.run([str(binary)],input=broken,capture_output=True)
                self.assertNotEqual(done.returncode,0)
                self.assertFalse(done.stdout)


if __name__=="__main__":
    unittest.main()
