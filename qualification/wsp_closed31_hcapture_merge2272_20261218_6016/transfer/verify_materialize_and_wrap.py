"""Verify immutable chunk transfer and preserve the original43-member archive."""
from pathlib import Path
import base64,hashlib,io,json,os,resource,time,zipfile
START=time.monotonic();CPU=time.process_time()
ROOT=Path(__file__).resolve().parent
P=json.loads((ROOT/"archive_transfer/MATERIALIZATION_PROTOCOL.json").read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def write(path,b):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
chunks={};ledger=[];failures=[]
for path in sorted((ROOT/"archive_transfer").glob("response_*.json")):
 raw=path.read_bytes();r=json.loads(raw)
 record={"response_file":path.name,"raw_local_response_bytes":len(raw),"raw_local_response_sha256":sha(raw)}
 if r.get("isError") or "js_rejection" in r:
  record["status"]="FAILED_PRESERVED";record["original_response"]=r;failures.append(record)
 else:
  c=r.get("structuredContent") or json.loads(next(x["text"] for x in r["content"] if x["type"]=="text"))
  b=base64.b64decode(c["data_base64"],validate=True)
  assert c["version"]==P["version"] and c["size"]==P["archive"]["bytes"]
  assert c["next_offset"]==c["offset"]+len(b) and sha(b)==c["chunk_sha256"]
  assert len(b)==min(65536,c["size"]-c["offset"]) and c["offset"]%65536==0
  i=c["offset"]//65536
  if i in chunks:assert chunks[i]==b
  chunks[i]=b
  record.update(status="COMPLETE_CHUNK_VERIFIED",metadata={k:v for k,v in c.items() if k!="data_base64"},
   payload_storage="Exact original archive segment at offset/length; raw MCP success remains in local transfer directory.")
 ledger.append(record)
assert sorted(chunks)==list(range(17))
blob=b"".join(chunks[i] for i in range(17))
assert (len(blob),sha(blob))==(P["archive"]["bytes"],P["archive"]["sha256"])
original=ROOT/Path(P["archive"]["archive_path"]).name
write(original,blob)
with zipfile.ZipFile(io.BytesIO(blob)) as z:
 names=z.namelist();entries=z.infolist()
 assert len(names)==len(set(names))==43
 assert all(not x.is_dir() and not Path(x.filename).is_absolute() and ".." not in Path(x.filename).parts and x.file_size<=2097152 for x in entries)
 assert sum(x.file_size for x in entries)<=8388608
 rawm=z.read("ALL_EVIDENCE_MANIFEST.json");assert sha(rawm)==P["archive"]["manifest_sha256"]
 manifest=json.loads(rawm);pins=manifest["files"]
 assert len(pins)==42 and set(names)=={x["path"] for x in pins}|{"ALL_EVIDENCE_MANIFEST.json"}
 for pin in pins:
  b=z.read(pin["path"]);assert (len(b),sha(b))==(pin["bytes"],pin["sha256"]),pin["path"]
 assert sha(z.read("output/RESULT.json"))==P["expected_result_sha256"]
 out=ROOT/"verified_originals";out.mkdir(exist_ok=False)
 for name in names:write(out/name,z.read(name))
transfer={"schema":"hepta.closed31-fixed-version-transfer-ledger.v1","read_calls":len(ledger),
 "successful_chunk_responses":len(ledger)-len(failures),"failed_reads":len(failures),"distinct_verified_chunks":17,
 "fixed_version":P["version"],"all_chunk_ranges_and_hashes_checked":True,"read_failures_are_not_science_retries":True,
 "entries":ledger}
write(ROOT/"archive_transfer/TRANSFER_LEDGER.json",canon(transfer))
summary={"status":"COMPLETE_FULL_ARCHIVE_TRANSFER_AND_42_CONTENT_PINS_VERIFIED",
 "original_archive":str(original),"bytes":len(blob),"sha256":sha(blob),"manifest_sha256":sha(rawm),
 "zip_members":43,"verified_manifest_contents":42,"distinct_verified_chunks":17,
 "read_calls":len(ledger),"failed_reads":len(failures),"new_Actor":0,"new_solver":0,"new_DP":0,
 "CPU_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START,
 "maxrss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 "combined2272_local_path":str(out/"output/COMBINED2272_PROTECTED_INPUTS.private.npz")}
write(ROOT/"archive_transfer/VERIFICATION.json",canon(summary))
wrapper=ROOT/"Hepta_Forced_WAIT31_HCapture_Merge2272_Complete_Verified_Evidence_20261218.private.zip"
members=[original,Path(__file__),ROOT/"archive_transfer/MATERIALIZATION_PROTOCOL.json",ROOT/"archive_transfer/TRANSFER_LEDGER.json",
 ROOT/"archive_transfer/VERIFICATION.json",ROOT/"TOOL_EXECUTION_AND_FAILURE_RECEIPTS.json",ROOT/"UNIQUE_SCIENTIFIC_REQUEST.json",
 ROOT/"REQUEST_FROZEN_RECEIPT.json",ROOT/"EXECUTION_ACCEPTANCE.json",ROOT/"SOURCE_FULL_READBACK_VERIFICATION.json",
 ROOT/"ARCHIVE_PROTOCOL.json",ROOT/"ARCHIVE_SOURCE.py",ROOT/"DELIVERY_REQUEST.private.json"]
wpins=[]
with zipfile.ZipFile(wrapper,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for path in members:
  b=path.read_bytes();rel=str(path.relative_to(ROOT));z.writestr(rel,b)
  wpins.append({"path":rel,"bytes":len(b),"sha256":sha(b)})
 z.writestr("WRAPPER_MANIFEST.json",canon({"files":wpins,"inner_original_archive_identity_unchanged":True}))
with zipfile.ZipFile(wrapper) as z:
 for pin in wpins:
  b=z.read(pin["path"]);assert (len(b),sha(b))==(pin["bytes"],pin["sha256"])
b=wrapper.read_bytes()
receipt={"path":str(wrapper),"bytes":len(b),"sha256":sha(b),"wrapper_verified_contents":len(wpins),
 "source_original_bytes_unchanged":True,"Library_save_attempts":0,"new_Actor":0,"new_solver":0,"new_DP":0}
write(ROOT/"WRAPPER_READY.json",canon(receipt))
print(json.dumps({"transfer":summary,"wrapper":receipt},sort_keys=True))

