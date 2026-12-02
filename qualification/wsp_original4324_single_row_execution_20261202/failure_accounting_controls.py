"""Failure accounting controls only; no model/backend/private input."""
from pathlib import Path
import hashlib
import json
import tempfile
import time
import execution_io as runio

CPU0=time.process_time()
WALL0=time.monotonic()

class ControlledBudget:
    cleanup_unresolved=False
    cpu_limit=1
    wall_limit=1
    actual_cpu=0.5
    actual_wall=0.5
    def cpu(self):return self.actual_cpu
    def wall(self):return self.actual_wall

results=[]
original_runtime=runio.runtime_changes
runio.runtime_changes=lambda protocol:[]
try:
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)
        missing=root/"missing"
        records={str(missing):{"sha256":hashlib.sha256(b"bound").hexdigest(),"bytes":5}}
        source,runtime,inputs,gate=runio.final_checks(root,root,{}, {},records,ControlledBudget())
        assert not source and not runtime and len(inputs)==1 and "error" in inputs[0]
        assert gate["passed"]
        results.append("missing input is recorded without aborting final result construction")
        over=ControlledBudget();over.actual_cpu=1.0001
        source,runtime,inputs,gate=runio.final_checks(root,root,{}, {},{},over)
        assert not gate["passed"] and gate["cpu_seconds"]>gate["cpu_limit_seconds"]
        results.append("final sampled CPU excess fails resource gate")
        over=ControlledBudget();over.actual_wall=1.0001
        assert not runio.final_checks(root,root,{}, {},{},over)[3]["passed"]
        results.append("final sampled wall excess fails resource gate")
        over=ControlledBudget();over.cleanup_unresolved=True
        assert not runio.final_checks(root,root,{}, {},{},over)[3]["passed"]
        results.append("unresolved owned process group fails resource gate")
finally:
    runio.runtime_changes=original_runtime

print(json.dumps({"status":"FAILURE_ACCOUNTING_CONTROLS_PASS","controls":results,
    "model_backend_calls":0,"private_input_reads":0,"runtime_identity_mocked_for_this_leaf_control":True,
    "runtime_environment_qualification_claimed":False,
    "cpu_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
    "timing_scope":"leaf controls after imports; no performance comparison"},indent=2))

