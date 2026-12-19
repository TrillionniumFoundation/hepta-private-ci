import pathlib,json,hashlib,re,xml.etree.ElementTree as ET
root=pathlib.Path("/tmp/hepta_ndu_20261217")
def identity(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def apply_one(original,block,reverse=False):
 lines=block.splitlines(True); source=original.splitlines(True); result=[]; cursor=0; i=0; nh=0
 while i<len(lines):
  match=re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@",lines[i])
  if not match: i+=1; continue
  old_start,old_count,new_start,new_count=match.groups(); i+=1; before=[]; after=[]
  while i<len(lines) and not lines[i].startswith("@@ "):
   s=lines[i]
   if s.startswith(" "): before.append(s[1:]); after.append(s[1:])
   elif s.startswith("-"): before.append(s[1:])
   elif s.startswith("+"): after.append(s[1:])
   else: raise ValueError("unexpected patch line")
   i+=1
  assert len(before)==int(old_count or 1) and len(after)==int(new_count or 1)
  start=int(new_start if reverse else old_start)-1
  if reverse: before,after=after,before
  assert start>=cursor and source[start:start+len(before)]==before
  result.extend(source[cursor:start]); result.extend(after); cursor=start+len(before); nh+=1
 result.extend(source[cursor:]); return "".join(result),nh
all_reports=[]
for name in ["ndu_conditional_graph_50494218687","ndu_worker_postprocess_50491930517"]:
 base=root/(name+"_originals"); gate=base/"gate"; receipt=json.loads((gate/"execution_receipt.json").read_bytes())
 manifest=json.loads((gate/"artifact_manifest.json").read_bytes())
 for path,pin in manifest["files"].items(): assert identity((gate/path).read_bytes())==pin
 patch=(gate/"stages/final/source.patch").read_text()
 blocks=re.split(r"(?=^diff --git )",patch,flags=re.M)[1:]; checked=[]
 for block in blocks:
  path=block.splitlines()[0].split(" b/",1)[1]
  before=(gate/"source"/path).read_bytes(); after=(gate/"stages/final/files"/path).read_bytes()
  assert identity(before)==receipt["snapshots"]["final"]["files"][path]["before"]
  assert identity(after)==receipt["snapshots"]["final"]["files"][path]["after"]
  forward,hunks=apply_one(before.decode(),block); reverse,rh=apply_one(after.decode(),block,True)
  assert forward.encode()==after and reverse.encode()==before and hunks==rh
  checked.append({"path":path,"hunks":hunks,"before":identity(before),"after":identity(after)})
 assert set(x["path"] for x in checked)==set(receipt["snapshots"]["final"]["tracked_changed"])
 junit=None
 if (gate/"junit.xml").exists():
  tree=ET.fromstring((gate/"junit.xml").read_bytes()); cases=list(tree.iter("testcase"))
  assert len(cases)==165 and not any(t.tag in ("failure","error","skipped") for c in cases for t in c)
  required=receipt["junit"]["required_tests"]
  for leaf in required: assert sum(c.attrib.get("name")==leaf or c.attrib.get("name","").endswith("::"+leaf) for c in cases)==1
  junit={"tests":len(cases),"required":len(required),"failures":0,"errors":0,"skipped":0}
 summary={"name":name,"source_commit":receipt["source_commit"],"event_sha":receipt["engineering_event_sha"],"manifest_files_verified":len(manifest["files"]),"patch_forward_reverse":checked,"junit":junit,"phase_exits":{k:v["exit_code"] for k,v in receipt["phases"].items()},"phase_seconds":{k:v["elapsed_seconds"] for k,v in receipt["phases"].items()},"gate_passed":receipt["gate_passed"],"postprocessed_content_tested":receipt["postprocessed_content_tested"],"original_tests_combined_with_new_source":False,"archive_code_executed_by_this_verifier":False}
 all_reports.append(summary)
out=root/"TWO_CI_ROOT_RECEPTION_REVIEW.json"; out.write_text(json.dumps(all_reports,indent=2)+"\n")
print(json.dumps(all_reports))
