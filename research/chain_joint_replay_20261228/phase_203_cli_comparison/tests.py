"""Local negative controls over copies of real records. No original program is executed."""
import copy
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import verify as v


class TestArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=v.check()
        cls.sealed=v.load("inputs")
        cls.cases,cls.roster,_=v.runner(cls.sealed)
        cls.batches=[v.load("first196"),v.load("cross203")]

    def test_evidence(self):
        self.assertEqual(self.report,v.json.loads((HERE/"verified.json").read_bytes()))
        self.assertEqual(self.report["initial"]["failures"],[23,24,25,26,27])
        self.assertEqual(self.report["cross"]["failed_attempts"],[0,3,8,11,13,14,16,19])
        self.assertEqual(self.report["comparison"]["adjacent_pairs"],
                         {"neither":0,"only_A":0,"only_B":8,"both":2})

    def test_indeterminate_unsupported_cause(self):
        rows=self.report["cross"]["records"]
        for n in (0,3,8,11):
            self.assertNotIn("diagnostic",rows[n])
            self.assertEqual(rows[n]["caller"],"child_status_not_success_no_message")
        self.assertIn("diagnostic",self.report["initial"]["old_five"][0])

    def test_interleaving(self):
        r=self.report["initial"]["old_five"][3]
        self.assertEqual(r["caller"],"ConnectionReset")
        self.assertNotIn("diagnostic",r)
        self.assertIn("PQ_WITNESS_DEADLINE",r["interleaved_visible_tokens"])

    def test_diagnostic_does_not_define_exit(self):
        for r in self.report["cross"]["records"][4:8]:
            self.assertEqual(r["native_code"],0)
            self.assertEqual(r["diagnostic"]["stage"],"tls_handshake")
        self.assertEqual(self.report["initial"]["old_five"][1]["caller"],"WouldBlock")

    def test_capture_retains_processes(self):
        for batch,inputs in enumerate(self.batches):
            for index in inputs["logs"]:
                broken=copy.deepcopy(inputs)
                broken["logs"][index]+="\n"
                with self.assertRaises(ValueError):
                    v.evidence(self.sealed,batch,self.cases,self.roster,broken)

    def test_old_rows_missing(self):
        d=copy.deepcopy(self.batches[0])
        d["records"]="".join(d["records"].splitlines(True)[:-1])
        with self.assertRaises(ValueError):
            v.evidence(self.sealed,0,self.cases,self.roster,d)

    def test_only_exact_argv(self):
        for key in ("s196resume","s203cross"):
            d=copy.deepcopy(self.sealed)
            d["jobs"][key]["body"]=d["jobs"][key]["body"].replace("timeout=740","")
            with self.assertRaises(ValueError):
                v.runner(d)

    def test_only_declared_mount(self):
        d=copy.deepcopy(self.sealed)
        j=d["jobs"]["s203cross"]
        j["output"]=j["output"].replace("['ext4', '8:2']","['tmpfs', '0:24']",1)
        with self.assertRaises(ValueError):
            v.evidence(d,1,self.cases,self.roster,self.batches[1])

    def test_reordered_group(self):
        rows=copy.deepcopy(self.report["cross"]["records"])
        rows[0],rows[3]=rows[3],rows[0]
        with self.assertRaises(ValueError):
            v.pairs(rows,self.cases)

    def test_clipping(self):
        for batch,label in enumerate(["s196cap","s203capture"]):
            d=copy.deepcopy(self.sealed)
            d["jobs"][label]["output"]=d["jobs"][label]["output"][5:]
            with self.assertRaises(ValueError):
                v.evidence(d,batch,self.cases,self.roster,self.batches[batch])

    def test_wrong_exit(self):
        line=self.batches[1]["logs"]["8"]
        with self.assertRaises(ValueError):
            v.typed_log(line,self.cases[25][1],6,True)

    def test_root_scope(self):
        d=copy.deepcopy(self.sealed)
        d["jobs"]["s203paths"]["output"]=d["jobs"]["s203paths"]["output"].replace("output.status.success(),","")
        with self.assertRaises(ValueError):
            v.source_receipt(d["jobs"])

    def test_earlier_setup_failure_preserved(self):
        d=copy.deepcopy(self.sealed)
        d["jobs"]["s196native"]["exit"]=0
        with self.assertRaises(ValueError):
            v.runner(d)

    def test_replayed_status_missing(self):
        d=copy.deepcopy(self.sealed)
        d["jobs"]["s203cross"]["output"]=d["jobs"]["s203cross"]["output"].replace("status 8 101","status 8 0")
        with self.assertRaises(ValueError):
            v.evidence(d,1,self.cases,self.roster,self.batches[1])

    def test_output_equality_not_imputed(self):
        first=self.report["initial"]["old_five"][-1]
        later=self.report["cross"]["records"][-1]
        self.assertEqual((first["diagnostic"]["stage"],first["caller"]),("request_dispatch","UnexpectedEof"))
        self.assertEqual((later["diagnostic"]["stage"],later["caller"]),("request_read","ConnectionReset"))


if __name__=="__main__":
    unittest.main()
