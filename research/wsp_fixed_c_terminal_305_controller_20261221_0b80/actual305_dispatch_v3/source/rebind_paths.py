"""Rebind private input paths for the same sealed packages. No provider or science."""
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import time

ROOT = Path("/home/qian-qi/wsp0b80-fixedc305-official-dispatch-v3-20261221")
ORIGINAL = ROOT / "original/construct"
DEST = ROOT / "construct"
SOURCE = ROOT / "source"
EXPECTED_INDEX = "aacf0440e6e95f2ac4d2f745961dafa286942dc3f6cbc76f2be4955eb66092a3"
EXPECTED_SOURCE = "27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add"
EXPECTED_PROTOCOL = "20d0de340d857ee01605ce7120170cf9cc5e812897520d03121707b506b8ac03"
CPU, WALL = time.process_time(), time.monotonic()
assert Path(__file__).resolve().parent == ROOT
assert ROOT.stat().st_uid == os.getuid() and stat.S_IMODE(ROOT.stat().st_mode) == 0o700

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def read(path, cap=4 << 20):
    assert not path.is_symlink()
    s=path.stat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= cap
    raw=path.read_bytes()
    assert len(raw) == s.st_size
    return raw

def create(path, raw):
    assert path.parent.stat().st_uid == os.getuid()
    assert not stat.S_IMODE(path.parent.stat().st_mode) & 0o077
    fd=os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    assert read(path) == raw
    return pin(raw)

source_raw=read(SOURCE/"SOURCE_MANIFEST_FROZEN.json")
assert pin(source_raw)["sha256"] == EXPECTED_SOURCE
assert pin(read(SOURCE/"PROTOCOL_FROZEN.json"))["sha256"] == EXPECTED_PROTOCOL
source=json.loads(source_raw)
for row in source["files"]:
    assert pin(read(SOURCE/row["name"])) == {k:row[k] for k in ("bytes","sha256")}
original_raw=read(ORIGINAL/"PREPARED_INDEX.json")
assert pin(original_raw)["sha256"] == EXPECTED_INDEX
index=json.loads(original_raw)
assert index["phase"] == "construct" and index["event"] == "fixed-c-terminal-305-v2"
assert len(index["batches"]) == 20 and index["exact_case_count"] == 305
assert index["account"] == "sunfo" and not index["allocation_or_dispatch_performed"]
assert index["global_seal"] is None
DEST.mkdir(mode=0o700,exist_ok=False)
for name,key in (("CODE.zip","code_zip"),("stage_entry.py","entry")):
    raw=read(ORIGINAL/name)
    assert pin(raw) == source[key] and raw == read(SOURCE/name)
    create(DEST/name,raw)
records, all_cases, unchanged, total = [], [], [], len(read(DEST/"CODE.zip"))+len(read(DEST/"stage_entry.py"))
for n, old in enumerate(index["batches"]):
    assert time.monotonic()-WALL < 30
    assert old["batch_index"] == n and old["request_id"] == f"wsp0b80-fixedc-305-v2-c{n:02}"
    assert old["dispatch_attempts"] == 0 and old["account_binding_verified"] is False
    before=ORIGINAL/f"construct_{n:02}";after=DEST/f"construct_{n:02}"
    after.mkdir(mode=0o700)
    for name in ("BATCH.json","PAYLOAD.zip"):
        raw=read(before/name);create(after/name,raw)
        total += len(raw)
        unchanged.append({"batch_index":n,"name":name,**pin(raw)})
    old_decl_raw=read(before/"PRIVATE_INPUT_MANIFEST.json")
    assert pin(old_decl_raw) == old["declaration"]
    declaration=json.loads(old_decl_raw)
    assert declaration["owning_task"] == old["request_id"]
    for row in declaration["files"]:
        path=DEST/"CODE.zip" if row["name"] == "CODE.zip" else after/row["name"]
        raw=read(path)
        assert pin(raw) == {k:row[k] for k in ("bytes","sha256")}
        assert path.stat().st_uid == os.getuid() and stat.S_IMODE(path.stat().st_mode) == 0o600
        row["path"]=str(path)
    assert [{k:r[k] for k in ("name","bytes","sha256")} for r in declaration["files"]] == old["private_inventory"]
    assert declaration["total_bytes"] == sum(r["bytes"] for r in declaration["files"]) <= 8 << 20
    new_decl=canonical(declaration)
    create(after/"PRIVATE_INPUT_MANIFEST.json",new_decl);total += len(new_decl)
    row=copy.deepcopy(old)
    row["batch_path"]=str(after/"BATCH.json")
    row["declaration_path"]=str(after/"PRIVATE_INPUT_MANIFEST.json")
    row["declaration"]=pin(new_decl)
    row["plan_argv"][0]="/home/qian-qi/.local/bin/hepta-compute"
    row["plan_argv"][row["plan_argv"].index("--source")+1]=str(DEST/"stage_entry.py")
    row["plan_argv"][row["plan_argv"].index("--private-input-manifest")+1]=row["declaration_path"]
    records.append(row);all_cases.extend(row["cases"])
assert all_cases == list(range(305))
bound=copy.deepcopy(index);bound["batches"]=records
bound["metadata_path_rebinding"]={
    "schema":"fixed-c305-opaque-path-rebinding-v1",
    "original_prepared_index":pin(original_raw),
    "original_index_path":str(ORIGINAL/"PREPARED_INDEX.json"),
    "remote_construct_path":str(DEST),
    "original_top_level_preparation_counts_and_timing_are_historical":True,
    "all_scientific_bytes_unchanged":True,"official_contract_to_be_reverified_by_plan":True,
    "provider_plan_or_execute_calls":0,"scientific_object_decodes":0,
    "account_binding_verified":False,"cpu_seconds_before_write":time.process_time()-CPU,
    "wall_seconds_before_write":time.monotonic()-WALL}
bound_raw=canonical(bound);create(DEST/"PREPARED_INDEX.json",bound_raw)
receipt={"schema":"fixed-c305-opaque-path-rebinding-receipt-v1",
    "original_prepared_index":pin(original_raw),"rebound_prepared_index":pin(bound_raw),
    "source_manifest":pin(source_raw),"remote_root":str(ROOT),"case_count":305,
    "batch_count":20,"unchanged_objects":unchanged,"source_and_payload_bytes_unchanged":True,
    "allowed_changes":["absolute declaration paths","declaration byte pins",
                       "batch path","plan argv executable/source/manifest paths",
                       "explicit rebinding provenance"],
    "new_private_file_owner_uid":os.getuid(),"new_private_file_mode":"0600",
    "physical_construct_bytes":total+len(bound_raw),
    "provider_plan_or_execute_calls":0,"Actor":0,"LP":0,"DP":0,"new_worlds":0,
    "old_unknown_untouched":True,
    "cpu_seconds_before_receipt":time.process_time()-CPU,
    "wall_seconds_before_receipt":time.monotonic()-WALL}
receipt_raw=canonical(receipt);create(ROOT/"REBIND_RECEIPT.json",receipt_raw)
print(json.dumps({"rebound_index":pin(bound_raw),"receipt":pin(receipt_raw),
                  "remote_root":str(ROOT),"scientific_calls":0}))

