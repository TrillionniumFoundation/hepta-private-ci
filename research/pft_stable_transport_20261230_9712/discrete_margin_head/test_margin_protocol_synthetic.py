"""Synthetic construction/identity/seal checks; no captured inputs or Torch."""
import hashlib
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
import numpy as np
import run_head_margin as runner

class MarginProtocolTests(unittest.TestCase):
    def check_case(self, zero_b):
        source=Path(__file__).resolve().parent
        sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory(prefix="margin_synthetic_") as folder:
            root=Path(folder)
            h=np.zeros((6,7,768),dtype=np.float64)
            for k in range(7):h[:,k,k]=1.
            data={"captured_h3":h,"h1":np.zeros_like(h),"base_w1":np.zeros((768,768)),
                  "head":np.zeros(768),"base_w3":np.zeros(768),"base_b3":np.zeros(1),
                  "a3":np.zeros((1,768)),"b3":np.array([[0. if zero_b else 1.]]),
                  "captured_logits":np.zeros((6,7)),"target_slots":np.zeros(6,dtype=np.int64)}
            inputs=root/"SYNTHETIC_INPUTS.npz";np.savez_compressed(inputs,**data)
            manifest={"arrays":{k:{"shape":list(v.shape),"dtype":str(v.dtype),"sha256":runner.binding.array_sha(v)} for k,v in data.items()}}
            im=root/"SYNTHETIC_INPUT_MANIFEST.json";runner.binding.save(im,manifest)
            protocol=json.loads((source/"MARGIN_HEAD_PROTOCOL.json").read_text())
            protocol.update(study_id="SYNTHETIC_ONLY",input_sha256=sha(inputs),input_manifest_sha256=sha(im))
            pp=root/"SYNTHETIC_PROTOCOL.json";runner.binding.save(pp,protocol)
            names=("run_head_margin.py","margin_head_core.py","one_row_construct.py")
            sm=root/"SYNTHETIC_SOURCE_MANIFEST.json"
            runner.binding.save(sm,{"files":[{"path":name,"bytes":(source/name).stat().st_size,"sha256":sha(source/name)} for name in names]})
            args=SimpleNamespace(inputs=inputs,input_manifest=im,protocol=pp,protocol_sha256=sha(pp),
                                 source_manifest=sm,source_manifest_sha256=sha(sm),source_root=source,out=root/"outputs")
            bound,_,loaded=runner.identities(args)
            runner.construct(args,bound,loaded,time.perf_counter())
            result=json.loads((args.out/"HEAD_MARGIN_CONSTRUCTION_RESULTS.json").read_text())
            self.assertTrue(result["complete"])
            seal=json.loads((args.out/"HEAD_MARGIN_CONSTRUCTION_SEAL.json").read_text())
            for record in seal["files"]:self.assertEqual(sha(args.out/record["path"]),record["sha256"])
            self.assertEqual(result["status"],"construction_failed" if zero_b else "constructed")
            if not zero_b:
                self.assertTrue(result["exact_stored"]["all_exact_margins_ge_accept"])
                self.assertEqual(result["constraint_count"],36)
                self.assertEqual(result["solver"]["solver_invocations"],1)
            with self.assertRaises(ValueError):runner.construct(args,bound,loaded,time.perf_counter())
            inputs.write_bytes(inputs.read_bytes()+b"tamper")
            with self.assertRaises(ValueError):runner.identities(args)
    def test_success_seals_all_outputs_and_rejects_tamper(self):self.check_case(False)
    def test_invalid_fixed_b_preserves_structured_failure(self):self.check_case(True)

    def test_nonfinite_metrics_preserve_serializable_failure(self):
        for value in (float("nan"),float("inf"),float("-inf")):
            logits=np.array([[value,0.]])
            result={"baseline_all_bitwise_equal":False,
                    "baseline_finite":False,
                    "baseline_metrics":runner.summary_logits(logits,np.array([0]))}
            with tempfile.TemporaryDirectory(prefix="margin_failed_metrics_") as folder:
                path=Path(folder)/"RESULT.json"
                runner.binding.save(path,result)
                restored=json.loads(path.read_text())
                self.assertIsNone(restored["baseline_metrics"])
                self.assertFalse(restored["baseline_finite"])

if __name__=="__main__":unittest.main()

