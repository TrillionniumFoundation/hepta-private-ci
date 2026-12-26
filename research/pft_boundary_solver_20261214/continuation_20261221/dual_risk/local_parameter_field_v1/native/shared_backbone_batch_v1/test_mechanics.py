"""Small numerical and persistence checks; no torch import, model or corpus."""
import tempfile
from pathlib import Path
import unittest
import numpy as np
from common import atomic_json, compare_logits, identity, save_array

GATES={"logit_atol":2e-4,"logit_rtol":2e-5,"per_row_nll_atol":2e-4}


class Checks(unittest.TestCase):
    def test_full_vocabulary_frozen_label_nll_and_small_error(self):
        ref=np.array([[1,2,-4,3],[2,-3,1,0]],dtype=np.float32)
        got=ref+np.float32(1e-5)
        labels=np.array([2,3],dtype=np.int64)
        result=compare_logits(ref,got,labels,GATES)
        self.assertTrue(result["all_passed"])
        for i,row in enumerate(result["rows"]):
            expected=float(np.log(np.exp(ref[i].astype(float)).sum())-ref[i,labels[i]])
            self.assertAlmostEqual(row["reference_nll"],expected,places=14)
        self.assertLess(result["max_absolute_nll_change"],1e-6)

    def test_large_logit_error_and_nll_change_rejected(self):
        ref=np.array([[0,2,1]],dtype=np.float32)
        got=ref.copy()
        got[0,2]+=np.float32(.01)
        r=compare_logits(ref,got,np.array([2],dtype=np.int64),GATES)
        self.assertFalse(r["all_passed"])
        self.assertFalse(r["rows"][0]["logits_within_tolerance"])
        self.assertFalse(r["rows"][0]["nll_within_tolerance"])

    def test_exact_tie_uses_lowest_index_and_no_near_tie_exemption(self):
        ref=np.array([[2,2,0]],dtype=np.float32)
        got=ref.copy()
        got[0,1]+=np.float32(1e-5)
        r=compare_logits(ref,got,np.array([0],dtype=np.int64),GATES)
        self.assertEqual(r["rows"][0]["reference_top1"],0)
        self.assertEqual(r["rows"][0]["reference_exact_max_ties"],2)
        self.assertTrue(r["rows"][0]["logits_within_tolerance"])
        self.assertEqual(r["near_tie_argmax_changes"],1)
        self.assertFalse(r["all_passed"])

    def test_nonfinite_dtype_shape_or_labels_rejected(self):
        ref=np.array([[0,1,2]],dtype=np.float32)
        bad=ref.copy();bad[0,0]=np.nan
        for got,labels in ((bad,np.array([0],dtype=np.int64)),
                (ref.astype(float),np.array([0],dtype=np.int64)),
                (ref,np.array([3],dtype=np.int64))):
            with self.assertRaises(ValueError):
                compare_logits(ref,got,labels,GATES)

    def test_exact_npy_retention_and_atomic_json(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            array=np.arange(12,dtype=np.float32).reshape(3,4)
            record=save_array(root/"out.npy",array)
            self.assertEqual(identity(root/"out.npy"),{k:record[k] for k in ("bytes","sha256")})
            self.assertTrue(np.array_equal(np.load(root/"out.npy",allow_pickle=False),array))
            with self.assertRaises(FileExistsError):
                save_array(root/"out.npy",array)
            atomic_json(root/"progress.json",{"completed":False})
            atomic_json(root/"progress.json",{"completed":True})
            self.assertEqual((root/"progress.json").read_text().strip(),'{\n  "completed": true\n}')
            self.assertFalse((root/"progress.json.tmp").exists())


if __name__=="__main__":
    unittest.main()
