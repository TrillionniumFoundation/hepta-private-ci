"""New orchestration tests use fake byte artifacts/workers, never model/solver data."""
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"source"
sys.path.insert(0,str(SOURCE))
import durable
import build_head_protocol as builder
import exact_domain


def encoded(obj):return (json.dumps(obj,sort_keys=True)+"\n").encode()


class ProcessContract(unittest.TestCase):
    root=ROOT/"qualification/wrapper_fixtures_v1"
    @classmethod
    def setUpClass(cls):cls.root.mkdir()

    def fixture(self,name,mode):
        folder=self.root/name;folder.mkdir();source=folder/"source";source.mkdir()
        for file in ("run_scientific_once.py","durable.py"):shutil.copy2(SOURCE/file,source/file)
        (source/"solve_shared.py").write_text("import time\ntime.sleep(10)\n")
        pins={p.name:durable.pin(p.read_bytes()) for p in source.glob("*.py")}
        protocol=dict(stage="shared147_solver",review_complete=True,automatic_retry=False,
            scientific_key="functional-fake-worker-"+name,maximum_solver_calls=1,maximum_candidates=1,
            source_pins=pins,output=str(folder/"output"),
            resource=dict(cpu_seconds=2,wall_seconds=.05 if mode=="timeout" else 5,
                          memory_bytes=256<<20,max_artifact_bytes=8<<20))
        path=folder/"PROTOCOL.json";path.write_bytes(encoded(protocol))
        bootstrap="import sys\nfrom pathlib import Path\nsys.path.insert(0,"+repr(str(source))+ ")\nimport run_scientific_once as runner\n"
        if mode=="launch_error":bootstrap+="def fail(*a,**k): raise OSError('injected launch failure')\nrunner.subprocess.Popen=fail\n"
        if mode=="launch_receipt_error":
            bootstrap+="original=runner.durable.save\ndef fail(path,value):\n if path.name=='CHILD_LAUNCH.json': raise OSError('injected receipt failure')\n return original(path,value)\nrunner.durable.save=fail\n"
        bootstrap+="runner.main(Path("+repr(str(path))+"))\n"
        script=folder/"FAULT_DRIVER.py";script.write_text(bootstrap)
        completed=subprocess.run([sys.executable,str(script)],capture_output=True,timeout=10)
        (folder/"TOOL_STDOUT.log").write_bytes(completed.stdout);(folder/"TOOL_STDERR.log").write_bytes(completed.stderr)
        self.assertNotEqual(completed.returncode,0)
        receipt=json.loads((folder/"output/PARENT_RECEIPT.json").read_bytes())
        for item in receipt["artifacts"]:
            self.assertEqual(durable.pin((folder/"output"/item["name"]).read_bytes()),{k:item[k] for k in ("bytes","sha256")})
        return receipt

    def test_optimized_interpreter_rejected_before_protocol_read(self):
        completed=subprocess.run([sys.executable,"-O",str(SOURCE/"run_scientific_once.py"),"nonexistent-functional-protocol"],capture_output=True,timeout=10)
        self.assertNotEqual(completed.returncode,0)
        self.assertIn(b"assertions enabled",completed.stderr)
        (self.root/"OPTIMIZED_REFUSAL.stderr").write_bytes(completed.stderr)

    def test_launch_exception_is_unknown_and_durable(self):
        r=self.fixture("launch_error","launch_error")
        self.assertEqual(r["child_state"],"launch_outcome_unknown")
        self.assertIsNone(r["exit_code"])
        self.assertEqual(r["uncertain_work_upper_bounds"]["solver_calls"],1)
        self.assertIn("unknown_partial",r["work_accounting"])

    def test_launch_receipt_exception_reaps_observed_child(self):
        r=self.fixture("receipt_error","launch_receipt_error")
        self.assertTrue(r["child_reaped"])
        self.assertEqual(r["failure"]["type"],"OSError")
        with self.assertRaises(ProcessLookupError):os.kill(r["pid"],0)

    def test_timeout_reaps_and_preserves_partial_accounting(self):
        r=self.fixture("timeout","timeout")
        self.assertTrue(r["timed_out"] and r["child_reaped"])
        self.assertIn("unknown_partial",r["work_accounting"])
        with self.assertRaises(ProcessLookupError):os.kill(r["pid"],0)

    def admitted_bytes(self):
        candidate=b"synthetic byte fixture, not a checkpoint"
        p=durable.pin(candidate)
        root=dict(review_complete=True,stage="shared147_solver",automatic_retry=False,maximum_solver_calls=1,maximum_candidates=1,
                  scientific_key="functional-only",source_pins={"fake.py":{"bytes":0,"sha256":"0"}},e6_model=durable.pin(b"fake-e6"),
                  conditional_readout=dict(stage="saved_head_validation",maximum_solver_calls=0,maximum_candidates=0,
                    staging_root="/functional-only/stage",output="/functional-only/stage/execution_v1",resource={"cpu_seconds":120}))
        root_raw=encoded(root)
        claim=dict(key="functional-only",protocol_sha256=durable.pin(root_raw)["sha256"],source_pins=root["source_pins"],
                   max_solver_calls=1,max_candidates=1,automatic_retry=False)
        result=dict(scientific_key="functional-only",scientific_completed=True,exit_code=0,status="READY_FOR_ORIGINAL_ENVIRONMENT_HEAD_CHECK",
                    original46686_pass=True,original_outer_box_pass=True,full_target_exact_pass=True,new_weight_candidates=1,candidate=p,
                    counts=dict(solver_calls_started=1,solver_calls_completed=1,candidate_checkpoints_created=1,candidate_parameter_vectors_completed=1),
                    completed_artifacts=[dict(name="QUARANTINED_CANDIDATE_MODEL.json.gz",**p)])
        raw=dict(solver_protocol=root_raw,solver_claim=encoded(claim),accepted_solver_result=encoded(result),candidate=candidate)
        parent=dict(key="functional-only",protocol_sha256=durable.pin(root_raw)["sha256"],no_retry_permitted=True,exit_code=0,
                    child_reaped=True,child_state="exited_and_reaped",timed_out=False,failure=None,cleanup_errors=[],result_present=True,
                    artifacts=[dict(name=name,**durable.pin(raw[role])) for role,name in
                      (("solver_claim","CLAIM.json"),("accepted_solver_result","RESULT_PUBLIC.json"),("candidate","QUARANTINED_CANDIDATE_MODEL.json.gz"))])
        raw["solver_parent_receipt"]=encoded(parent)
        return raw

    def test_builder_rejects_changed_root_budget_or_protocol_identity(self):
        raw=self.admitted_bytes();first=builder.derive(raw)
        self.assertEqual(first,builder.derive(raw))
        changed=copy.deepcopy(raw);root=json.loads(changed["solver_protocol"])
        root["conditional_readout"]["resource"]["cpu_seconds"]=121;changed["solver_protocol"]=encoded(root)
        with self.assertRaises(AssertionError):builder.derive(changed)

    def test_builder_rejects_timeout_and_second_completed_candidate(self):
        raw=self.admitted_bytes();parent=json.loads(raw["solver_parent_receipt"])
        parent["timed_out"]=True;raw["solver_parent_receipt"]=encoded(parent)
        with self.assertRaises(AssertionError):builder.derive(raw)
        raw=self.admitted_bytes();result=json.loads(raw["accepted_solver_result"])
        result["counts"]["candidate_parameter_vectors_completed"]=2;raw["accepted_solver_result"]=encoded(result)
        parent=json.loads(raw["solver_parent_receipt"])
        for item in parent["artifacts"]:
            if item["name"]=="RESULT_PUBLIC.json":item.update(durable.pin(raw["accepted_solver_result"]))
        raw["solver_parent_receipt"]=encoded(parent)
        with self.assertRaises(AssertionError):builder.derive(raw)

    def test_lowering_exposes_completed_prefix_before_callback_failure(self):
        bound=dict(lower_word=0x3f800000,upper_word=0x3f800000,inner_lower="1",inner_upper="1",original_lower="1",original_upper="1")
        seen=[]
        def progress(kind,index,row):
            seen.append((kind,index))
            if kind=="completed" and index==3:raise OSError("functional interruption")
        with self.assertRaises(OSError):exact_domain.lower_once([1.25]*147,dict(bounds=[bound]*147),progress)
        self.assertEqual(seen,[(kind,i) for i in range(4) for kind in ("started","completed")])


if __name__=="__main__":unittest.main(verbosity=2)
