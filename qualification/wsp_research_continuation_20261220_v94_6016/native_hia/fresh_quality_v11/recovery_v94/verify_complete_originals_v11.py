"""After-only exact recovery check. No compiler, model, DP, owner or parameter calls."""
import base64,hashlib,json,os,resource,sys,time,zipfile
from pathlib import Path
ZIP={"bytes":9707443,"sha256":"30f7cf2db4fb6c8f12c33210412b6410de744d49c7686da38b66b52707ceb5ac"}
INDEX={"bytes":89897,"sha256":"b4f496bedf14586c7a6e30a35175269d9c3d773113e997ea17f04d3b799fec84"}
RESULT={"bytes":70249,"sha256":"51da33214cf1bc8717291fd04c50e63c018dcae1f762a744e2aedd8e5da6f090"}
PARENT={"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"}
CENTER={"bytes":1176,"sha256":"1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d"}
def need(ok,why):
 if not ok:raise RuntimeError(why)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def wire(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()
def main():
 need(len(sys.argv)==3,"fixed transfer directory and new output")
 resource.setrlimit(resource.RLIMIT_CPU,(10,11))
 resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 start=time.monotonic(); transfer=Path(sys.argv[1]);output=Path(sys.argv[2]);output.mkdir(mode=0o700)
 archive=transfer/"RETAINED_WHOLE_LIFECYCLE_EVIDENCE_V1.private.zip"
 index_raw=(transfer/"RETAINED_EVIDENCE_INDEX_V1.json").read_bytes()
 need(pin(index_raw)==INDEX,"fixed independent index")
 index=json.loads(index_raw);data=archive.read_bytes();need(pin(data)==ZIP,"fixed complete ZIP")
 receipts=sorted((transfer/"archive_rpc_receipts").glob("*.json"))
 need([int(p.stem) for p in receipts]==list(range(149)),"complete149ranges")
 for p in receipts:
  r=json.loads(p.read_bytes());offset=r["payload_byte_offset"];chunk=data[offset:offset+r["payload_bytes"]]
  need(hashlib.sha256(chunk).hexdigest()==r["payload_sha256"],"retained range SHA")
  text=r["original_content_prefix"]+base64.b64encode(chunk).decode()+r["original_content_suffix"]
  need(hashlib.sha256(text.encode()).hexdigest()==r["original_content_text_sha256"],"complete original content")
  rpc=r["tool_object_without_content_text"];rpc["content"][r["content_index"]]["text"]=text
  need(hashlib.sha256(wire(rpc)).hexdigest()==r["canonical_tool_object_sha256"],"lossless originalRPC")
  need(time.monotonic()-start<25,"bounded original-byte audit")
 records=index["records"];members={r["path"]:r for r in records}
 need(len(records)==len(members)==502 and index["original_bytes"]==20672678,"all original records")
 with zipfile.ZipFile(archive) as z:
  need(len(z.infolist())==503 and set(z.namelist())==set(members)|{"EXPORT_MANIFEST.json"},"complete503members")
  total=0
  for name,r in members.items():
   h=hashlib.sha256();size=0
   need(z.getinfo(name).file_size==r["bytes"],"member size")
   with z.open(name) as f:
    while block:=f.read(65536):h.update(block);size+=len(block)
   need(size==r["bytes"] and h.hexdigest()==r["sha256"],"member CRC+SHA")
   total+=size
  manifest=json.loads(z.read("EXPORT_MANIFEST.json"))
  need(manifest["records"]==records and total==20672678,"independent and embedded inventories")
  result_raw=z.read("RESULT.json");need(pin(result_raw)==RESULT,"original scientific RESULT")
  result=json.loads(result_raw)
  need(result["completed"] and result["acceptance_passed"] and result["both_full_parents_restored"]
   and result["true_negative_quality_failure_observed"] and result["lease_release_confirmed"],"saved original completion")
  endpoint_checks=[]
  for endpoint,qualified in [("guard_rn32_v92",True),("naive_rn32_v91",False)]:
   prefix="endpoints/"+endpoint+"/"
   q=json.loads(z.read(prefix+"QUALITY_RESULT.json"));inv=json.loads(z.read(prefix+"INVERSE_RESULT.json"))
   need(q["status"]=="quality_complete" and q["producer_termination_confirmed"]
    and q["quality_qualified"] is qualified,"original fresh complete quality record")
   need(inv["complete_parent_restored"] and inv["generation_unchanged"]
    and inv["active_parent_unchanged"] and not inv["production_applied"],"saved original inverse")
   parent=z.read(prefix+"RESTORED.json.gz");center=z.read(prefix+"RESTORED_Q147.f64le")
   need(pin(parent)==PARENT and pin(center)==CENTER,"actual full restored original bytes")
   if not qualified:need(inv["reason"]=="QUALITY_FAILED_AUTOMATIC_INVERSE","actual automatic inverse reason")
   endpoint_checks.append({"endpoint":endpoint,"saved_quality_qualified":qualified,
    "full_restored_parent":pin(parent),"restored_Q147":pin(center),"inverse_reason":inv["reason"]})
 need(time.monotonic()-start<25,"final byte-only audit budget")
 result={"schema":"hepta.wsp.v11.complete-byte-recovery-audit.v1","completed":True,
  "archive":ZIP,"independent_index":INDEX,"original_science_result":RESULT,
  "original_file_count":502,"ZIP_members_including_export_manifest":503,"original_bytes":20672678,
  "fixed_version_ranges":149,"all149original_RPC_objects_losslessly_reconstructed":True,
  "all502original_SHA_and_CRC_verified":True,"endpoints":endpoint_checks,
  "quality_outcomes_only_read_from_originals_not_freshly_evaluated":True,
  "new_HIA_VM_native_Actor_PMF_solver_parameter_calls":0,
  "audit_source":pin(Path(__file__).read_bytes()),"elapsed_seconds":time.monotonic()-start}
 with (output/"RESULT.json").open("xb") as f:f.write(wire(result));f.flush();os.fsync(f.fileno())
 print(json.dumps({k:result[k] for k in ["completed","original_file_count","fixed_version_ranges","elapsed_seconds",
  "all502original_SHA_and_CRC_verified","new_HIA_VM_native_Actor_PMF_solver_parameter_calls"]}))
if __name__=="__main__":main()

