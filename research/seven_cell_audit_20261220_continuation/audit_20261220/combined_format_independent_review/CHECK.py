"""Read-only final formatting review. No formatter, compiler, tests, Git commands, or source writes."""
from pathlib import Path
from collections import Counter
import hashlib,io,json,re,difflib,zipfile,time
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-combined-replay")
WORK=BASE/"fresh_run1";F=BASE/"finalization";OUT=Path(__file__).resolve().parent
SEEN={};START=time.perf_counter()
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def raw(p):
 p=Path(p);b=p.read_bytes();h=sha(b)
 if p in SEEN:assert SEEN[p]==h,str(p)
 else:SEEN[p]=h
 return b
def read(p):return json.loads(raw(p))
refs=read(OUT/"REFERENCE_INPUTS.json")
def leaves(body,visibility):
 tokens=re.findall(r"::|[A-Za-z_][A-Za-z_0-9]*|[{},*]",body)
 assert "".join(tokens)==re.sub(r"\s+","",body),body
 i=0;result=[]
 def tree(prefix):
  nonlocal i
  path=list(prefix)
  if tokens[i]=="::":
   assert not path
   path=[""];i+=1
  if tokens[i]=="{":
   i+=1
   while tokens[i]!="}":
    tree(tuple(path))
    if tokens[i]==",":i+=1
    else:assert tokens[i]=="}"
   i+=1;return
  while True:
   tok=tokens[i];assert re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*|\*",tok),tok
   path.append(tok);i+=1
   if i<len(tokens) and tokens[i]=="::":
    i+=1
    if tokens[i]=="{":
     tree(tuple(path));return
    continue
   break
  alias=None
  if i<len(tokens) and tokens[i]=="as":
   i+=1;alias=tokens[i];i+=1
  if path[-1]=="self" and len(path)>1:path.pop()
  result.append((visibility,"::".join(path),alias))
 tree(())
 assert i==len(tokens),(tokens,i)
 return result
def import_regions(text):
 items=[]
 for m in re.finditer(r"(?m)^(?P<visibility>pub(?:\([^()\n]*\))?\s+)?use\s+",text):
  # Leave attributed use declarations untouched. They are byte-compared as body.
  prior=text[:m.start()].rstrip().split("\n")[-1] if m.start() else ""
  if prior.lstrip().startswith("#["):continue
  end=text.index(";",m.end())+1
  visibility=re.sub(r"\s+","",m.group("visibility") or "private")
  expanded=leaves(text[m.end():end-1],visibility)
  if items and text[items[-1]["end"]:m.start()].strip()=="":
   items[-1]["end"]=end;items[-1]["bindings"].extend(expanded)
  else:items.append({"start":m.start(),"end":end,"bindings":expanded})
 residue=[];cursor=0
 for item in items:
  residue.append(text[cursor:item["start"]]);cursor=item["end"]
 residue.append(text[cursor:])
 return "".join(residue),[Counter(v["bindings"]) for v in items]
fmt=read(F/"FMT_RESULT.json");final_manifest=read(F/"FINAL_SOURCE_MANIFEST.json")
manifest=read(BASE/"REPLAY_MANIFEST.json");entries=manifest["files"]
assert len(entries)==len(final_manifest["files"])==473 and set(entries)==set(final_manifest["files"])
for name,pin in refs["metadata_sha256"].items():assert sha(raw(F/name))==pin,name
assert fmt["command"]==["just","fmt"] and fmt["exit_code"]==0
assert fmt["unexpected_source_changes"]==fmt["historical_context_changes"]==[]
assert fmt["final_source_identical_to_tested"] is False and fmt["tests_rerun_after_fix_or_fmt"] is False
assert final_manifest["same_bytes_as_tested"] is False and final_manifest["tests_rerun_after_fmt"] is False
scope=set(read(F/"FORMAT_SCOPE.json")["paths"])
assert len(scope)==42 and scope==set(fmt["active_rust_files"])
assert not raw(F/"FMT.stdout.txt") and not raw(F/"FMT.stderr.txt")
delivery=read(BASE/"tested_delivery_v1/DELIVERY.json")
source_zip=raw(BASE/"combined_sources.zip");tested_zip=raw(BASE/"tested_delivery_v1/combined_tested_evidence.zip")
assert sha(source_zip)==refs["tested_source_zip_sha256"]==delivery["source_zip"]["sha256"]==final_manifest["tested_source_zip_sha256"]
assert len(source_zip)==delivery["source_zip"]["bytes"] and blob(source_zip)==delivery["source_zip"]["git_blob"]
assert sha(tested_zip)==refs["tested_evidence_zip_sha256"]==delivery["sha256"] and len(tested_zip)==delivery["bytes"] and blob(tested_zip)==delivery["git_blob"]
assert delivery["finalization_included"] is False and delivery["fix_or_fmt_calls"]==0
before={}
with zipfile.ZipFile(io.BytesIO(source_zip)) as z:
 assert len(z.namelist())==474
 for name,item in entries.items():
  b=z.read(name);assert len(b)==item["bytes"] and sha(b)==item["sha256"],name
  before[name]=b
after={};changed=[];diffs=[];observations=[]
declared={x["path"]:x for x in fmt["changed"]}
for name,item in entries.items():
 b=raw(WORK/name);after[name]=b;f=final_manifest["files"][name]
 assert len(b)==f["bytes"] and sha(b)==f["sha256"] and (WORK/name).stat().st_mode&0o777==f["mode"],name
 if b==before[name]:continue
 changed.append(name);assert name in scope and name in declared
 x=declared[name]
 assert sha(before[name])==x["before_sha256"] and len(before[name])==x["before_bytes"]
 assert sha(b)==x["sha256"] and len(b)==x["bytes"] and blob(b)==x["git_blob"]
 assert raw(F/"final_sources"/name)==b,name
 old=before[name].decode();new=b.decode()
 delta=list(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),fromfile="tested/"+name,tofile="final/"+name))
 added=sum(v.startswith("+") and not v.startswith("+++") for v in delta)
 removed=sum(v.startswith("-") and not v.startswith("---") for v in delta)
 assert (added,removed)==(x["added_lines"],x["removed_lines"]),name
 diffs+=delta
 old_rest,old_regions=import_regions(old);new_rest,new_regions=import_regions(new)
 assert old_rest==new_rest,("non_import_content_changed",name)
 assert old_regions==new_regions,("import_binding_or_region_changed",name)
 observations.append({"path":name,"before_sha256":sha(before[name]),"before_git_blob":blob(before[name]),"sha256":sha(b),"git_blob":blob(b),"before_bytes":len(before[name]),"bytes":len(b),"added_lines":added,"removed_lines":removed,"import_regions":len(old_regions),"expanded_bindings":sum(sum(c.values()) for c in old_regions),"non_import_content_sha256":sha(old_rest.encode()),"import_bindings_equal":True,"non_import_content_byte_equal":True})
assert len(changed)==len(declared)==29 and set(changed)==set(declared)
assert "".join(diffs).encode()==raw(F/"FMT_DIFF.patch")
assert sum(x["added_lines"] for x in observations)==203 and sum(x["removed_lines"] for x in observations)==104
assert {str(p.relative_to(F/"final_sources")) for p in (F/"final_sources").rglob("*") if p.is_file()}==set(changed)
context=read(F/"FORMAT_CONTEXT_INPUTS.json")
assert context["files_verified"]==14 and len(context["files"])==14
for e in context["files"]:
 b=raw(WORK/e["path"])
 assert len(b)==e["bytes"] and sha(b)==e["sha256"] and blob(b)==e["git_blob_sha1"],e["path"]
assert blob(raw(WORK/".github/format-frozen-artifacts.json"))=="632a7a565ea2e00f3fed63b3ac5494620d96bd1e"==fmt["original_formatter_policy_git_blob"]
assert blob(raw(WORK/"scripts/format.py"))=="bc173bb53fb2e58cf330be747635add9ec95e0a6"==fmt["original_formatter_git_blob"]
assert len(scope-set(changed))==13 and len(entries)-len(changed)==444
assert sha(raw(BASE/"REPLAY_MANIFEST.json"))==refs["tested_source_manifest_sha256"]
unchanged=all(sha(p.read_bytes())==v for p,v in SEEN.items());assert unchanged
result={"schema":"hepta.final-format.independent-review.v1","status":"PASS_IMPORT_ONLY_FORMAT_DELTA",
"method":"Manual review of every exact diff hunk, then retained-source byte comparison and bounded use-tree normalization; no formatter, compiler, tests, Git command, ref update, or author source write.",
"source_files":473,"active_rust_scope":42,"changed_files":29,"unchanged_source_files":444,"unchanged_active_files":13,
"added_lines":203,"removed_lines":104,"all_changes_are_use_or_pub_use_split_and_ordering":True,
"all_changed_non_import_content_byte_equal":True,"all_changed_import_bindings_equal":True,
"historical_context_files_unchanged":14,"final_sources_same_bytes_as_tested":False,"tests_rerun_after_fix_or_fmt":False,
"original_formatter_git_blob":fmt["original_formatter_git_blob"],"original_formatter_policy_git_blob":fmt["original_formatter_policy_git_blob"],
"format_job":refs["format_job"],"format_result_sha256":sha(raw(F/"FMT_RESULT.json")),"format_diff_sha256":sha(raw(F/"FMT_DIFF.patch")),
"final_source_manifest_sha256":sha(raw(F/"FINAL_SOURCE_MANIFEST.json")),"tested_source_manifest_sha256":sha(raw(BASE/"REPLAY_MANIFEST.json")),
"tested_source_zip":{"sha256":sha(source_zip),"bytes":len(source_zip),"git_blob":blob(source_zip)},
"tested_evidence_zip":{"sha256":sha(tested_zip),"bytes":len(tested_zip),"git_blob":blob(tested_zip),"finalization_included":False},
"changed_sources":observations,
"scope_qualifications":["The bounded import parser accepts only the observed path/group/self/alias/glob grammar; it is not a general Rust parser or a new compiler qualification.",
"Attributed imports are retained in the exact byte-compared residue; visibility, aliases, self imports and import regions remain bound.",
"The complete original tested evidence ZIP remains byte-identical and excludes finalization; this review does not relabel formatted sources as tested.",
"No function body, branch, constant, wire field, permission ordering, storage ordering or test behavior changed in the reviewed delta."],
"read_files":len(SEEN),"all_read_inputs_unchanged":unchanged,"review_seconds":time.perf_counter()-START,
"check_py_sha256":sha(Path(__file__).read_bytes()),"reference_inputs_sha256":sha((OUT/"REFERENCE_INPUTS.json").read_bytes())}
b=(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode();p=OUT/"REVIEW_RESULT.json";p.open("xb").write(b)
print(json.dumps({"status":result["status"],"result_sha256":sha(b),"changed_files":29,"source_files":473,"historical_context_files_unchanged":14,"read_files":len(SEEN),"new_tests":0,"new_formatter_calls":0}))
