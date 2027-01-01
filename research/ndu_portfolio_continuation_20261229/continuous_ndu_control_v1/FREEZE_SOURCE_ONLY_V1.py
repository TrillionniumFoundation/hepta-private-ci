"""Freeze a mathematical text and its exact source evidence; no formula evaluation."""
import hashlib
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def encode(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def put(name,raw):
    path=ROOT/name
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    assert path.read_bytes()==raw
    return dict(relative_path=name,**identity(raw))
def jput(name,value):
    return put(name,encode(value))
assert not (ROOT/"SOURCE_FREEZE_V1.json").exists()
p=json.loads((ROOT/"AUTHOR_INPUT_V1.json").read_bytes())
assert str(ROOT)==p["root"]
expected_local=[
    (4264,"919c23cb1107304da3ebabf25b68305f4d67be7a38d8daab92eaa8aa1dbd5361"),
    (5299,"f34dde7f4948d45f9e0dfc3c930c4f964f773a0651836470bcbe9644741a1966"),
    (8134,"c7b8831782ee2242838534574c13d2d93ad4e2ef0576c1a419fb95813cf7097b"),
    (4897,"cf0fb7d1a17e85809af5fb2a200a4eb8ae630f06e874104ca2bf6fc54e53610f")]
pins=[];frozen=[];local_before={}
for i,(path,wanted) in enumerate(zip(p["local_basis"],expected_local),1):
    raw=Path(path).read_bytes();pin=identity(raw)
    assert pin==dict(bytes=wanted[0],sha256=wanted[1])
    local_before[path]=pin
    saved=put("basis/P"+str(i).zfill(2)+"_"+Path(path).name,raw)
    pins.append(dict(id="P"+str(i).zfill(2),original_path=path,local_copy=saved,
        origin="live local frozen source read before and after authoring",**pin))
    frozen.append(dict(saved,role="unchanged_source_basis"))
for i,item in enumerate(p["cached_basis"],len(pins)+1):
    raw=item["text"].encode()
    assert item["eof"] is True and identity(raw)=={k:item[k] for k in ("bytes","sha256")}
    saved=put("basis/P"+str(i).zfill(2)+"_"+Path(item["original_path"]).name,raw)
    pins.append(dict(id="P"+str(i).zfill(2),original_path=item["original_path"],local_copy=saved,
        origin="previous complete tool-read text; cached byte identity checked locally",
        fresh_remote_readback_performed=False,**identity(raw)))
    frozen.append(dict(saved,role="unchanged_cached_basis"))
assert len(pins)==12
source_pins=jput("SOURCE_PINS_V1.json",{
    "schema":"hepta.continuous-ndu-source-pins.v1","pins":pins,
    "literature":p["references"],"literature_identity_source":"ROOT previously verified publication records",
    "literature_full_text_reread_in_this_authoring":False,
    "new_network_or_remote_operations":0,"old_source_modified":False})
paper=ROOT/"CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md"
text=paper.read_text();lines=len(text.splitlines())
assert lines<400 and "SOURCE_ONLY" in text
assert len(p["self_check"]["checks"])==30
assert json.loads((ROOT/"SELF_CHECK_V1.json").read_bytes())==p["self_check"]
for name,role in [
    ("CONTINUOUS_NDU_CONTROL_THEOREM_V1_ZH.md","new_math_paper"),
    ("SELF_CHECK_V1.json","author_paper_checks"),
    ("REVIEW_PROTOCOL_V1_ZH.md","independent_review_protocol"),
    ("SOURCE_PINS_V1.json","source_identity_map"),
    ("FREEZE_SOURCE_ONLY_V1.py","metadata_only_authoring")]:
    frozen.append(dict(relative_path=name,**identity((ROOT/name).read_bytes()),role=role))
frozen.sort(key=lambda x:x["relative_path"])
for path,pin in local_before.items():assert identity(Path(path).read_bytes())==pin
fp=jput("SOURCE_FREEZE_V1.json",{
    "schema":"hepta.continuous-ndu-control-source-freeze.v1","status":"SOURCE_ONLY",
    "files":frozen,"candidate_imports":0,"numeric_evaluations":0,
    "model_calls":0,"native_calls":0,"training_updates":0})
cp=jput("SOURCE_CANDIDATE_V1.json",{
    "schema":"hepta.continuous-ndu-control-candidate.v1",
    "status":"SOURCE_ONLY_AWAITING_INDEPENDENT_MATH_REVIEW",
    "paper":dict(relative_path=paper.name,**identity(paper.read_bytes())),
    "paper_lines":lines,"source_freeze":fp,"source_pins":source_pins,
    "files":len(frozen),"basis_files":12,"author_paper_checks":30,
    "finite_state_global_theorems":True,"general_state_claim":"local consistency only",
    "risk_family":"unscaled-sqrt-variance","beta_nonnegative_explicit":True,
    "legacy_delta1_and_eight_plus_setup_clock_unchanged":True,
    "no_runtime_controller_or_numerical_qualification_written":True,
    "scientific_execution_performed":False,"independent_peer_pending":True})
for row in frozen:
    assert identity((ROOT/row["relative_path"]).read_bytes())=={k:row[k] for k in ("bytes","sha256")}
rp=jput("SOURCE_READBACK_V1.json",{
    "schema":"hepta.continuous-ndu-source-readback.v1","passed_source_bytes":True,
    "paper_lines":lines,"source_freeze":fp,"candidate":cp,
    "files":frozen,"local_basis_before_after_equal":True,"cached_basis_hashes_equal":True,
    "fresh_remote_readback_performed":False,"new_network_calls":0,
    "candidate_imports":0,"numeric_evaluations":0,"model_calls":0,
    "actual_execution_or_calibration_claim":False})
print(json.dumps({"root":str(ROOT),"paper":identity(paper.read_bytes()),"paper_lines":lines,
    "freeze":fp,"candidate":cp,"pins":source_pins,"readback":rp},ensure_ascii=False))
