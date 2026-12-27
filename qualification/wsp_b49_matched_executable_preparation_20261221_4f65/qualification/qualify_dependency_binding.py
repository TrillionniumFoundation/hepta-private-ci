"""Focused new dependency-guard tests; fake two-file closure, no numerical work."""
import ast
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"source"))
import matched_io as io
import run_once

raw=(ROOT/"qualification/DEPENDENCY_PROTOCOL_FROZEN.json").read_bytes();protocol=json.loads(raw)
io.need(io.pin(Path(__file__).read_bytes())==protocol["test_source"],"focused test identity")
for name,item in protocol["source_pins"].items():io.checked({"path":str(ROOT/"source"/name),**item})
out=ROOT/"qualification/dependency_execution_v1";out.mkdir()
io.save(out/"CLAIM.json",{"key":protocol["key"],"protocol_sha256":io.pin(raw)["sha256"]})
first=out/"fake_library.txt";first.write_bytes(b"synthetic immutable source\n")
item={"path":str(first),**io.file_pin(first)}
manifest=out/"FAKE_CLOSURE.json";io.save(manifest,{"files":[item],"files_count":1})
p={"dependency_pins":{"fake":item},"dependency_closure":{"path":str(manifest),**io.file_pin(manifest)}}
run_once.dependency_binding(p)
first.write_bytes(b"synthetic modified source\n")
try:run_once.dependency_binding(p)
except ValueError:refused=True
else:refused=False
io.need(refused,"modified dependency rejected before any scientific call")
prior=ast.parse((ROOT/"qualification/process_qualified_source/run_once.py").read_bytes())
current=ast.parse((ROOT/"source/run_once.py").read_bytes())
def body(tree,name):
    return ast.dump(next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==name),include_attributes=False)
io.need(body(prior,"run_stage")==body(current,"run_stage"),"seven process-fault-qualified stage function unchanged")
report={"key":protocol["key"],"status":"PASS","checks":["complete fake closure accepted","mutated fake dependency rejected",
        "run_stage AST identical to seven-scenario process qualification"],"real_dependency_reads":0,
        "real_input_reads":0,"solver_model_training_calls":0,"new_weight_candidates":0}
io.save(out/"RESULT.json",report);print(json.dumps(report,sort_keys=True))
