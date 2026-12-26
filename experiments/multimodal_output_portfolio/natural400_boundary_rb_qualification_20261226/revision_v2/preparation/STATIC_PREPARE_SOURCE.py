import ast,difflib,hashlib,json,sys,zipfile
from pathlib import Path
root=Path("/tmp/hepta_rb_retention_v2_29c21622cfa1_p2")
current,old=root/"candidate",root/"original_v1"
def ident(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
parsed=[]
for p in sorted(current.rglob("*.py")):
 s=p.read_text();ast.parse(s,filename=str(p));compile(s,str(p),"exec")
 parsed.append(str(p.relative_to(current)))
manifests={}
for sub,name in (("source","SOURCE_MANIFEST.json"),("execution","EXECUTOR_MANIFEST.json")):
 raw=(current/sub/name).read_bytes();v=json.loads(raw)
 if {p.name for p in (current/sub).iterdir()}!=set(v["files"])|{name}:raise ValueError("members")
 for member,wanted in v["files"].items():
  if ident((current/sub/member).read_bytes())!=wanted:raise ValueError(member+" identity")
 manifests[sub]=ident(raw)
before=json.loads((old/"source/PROTOCOL.json").read_bytes())
after=json.loads((current/"source/PROTOCOL.json").read_bytes())
for key in ("matrix","fixed_numerics","expected_counts","runtime"):
 if before[key]!=after[key]:raise ValueError("contract "+key)
unchanged=[]
for name in ("boundary_counterfactual.py","cdf_reference.py","rb_fixtures.py","backend_identity.py","MATHEMATICS_ZH.md","PCM_WORK_NOTE_ZH.md"):
 if (old/"source"/name).read_bytes()!=(current/"source"/name).read_bytes():raise ValueError(name)
 unchanged.append(name)
def no_probes(s):
 return "".join(line for line in s.splitlines(True) if ".store.check_time(" not in line and ".store.boundary(" not in line)
for name in ("qualify_cases.py","gaussian_boundary.py"):
 if no_probes((current/"source"/name).read_text())!=no_probes((old/"source"/name).read_text()):raise ValueError(name+" expressions")
s=no_probes((current/"source/exact_reference.py").read_text())
s=s.replace("        for position, (a, b) in enumerate(zip(values, target)):\n            if position % 1024 == 0:\n","        for a, b in zip(values, target):\n")
if s!=(old/"source/exact_reference.py").read_text():raise ValueError("reference expressions")
def limits(s):return s[s.index("def limits():"):s.index("\ndef main():")]
if limits((old/"execution/execute_once.py").read_text())!=limits((current/"execution/execute_once.py").read_text()):raise ValueError("limits")
names=sorted({str(p.relative_to(old)) for p in old.rglob("*") if p.is_file()}|{str(p.relative_to(current)) for p in current.rglob("*") if p.is_file()})
changed=[];diff=[]
for name in names:
 a=(old/name).read_text() if (old/name).is_file() else ""
 b=(current/name).read_text() if (current/name).is_file() else ""
 if a!=b:
  changed.append(name)
  diff.extend(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile="v1/"+name,tofile="v2/"+name))
patch="".join(diff).encode()
with (root/"MINIMAL_V1_TO_V2.patch").open("xb") as f:f.write(patch)
record={"schema":"hepta.rb.retention.static-preparation.v2","status":"AST_COMPILE_HASH_AND_TEXT_ONLY","python":sys.version,"python_files":parsed,"python_count":len(parsed),"manifests":manifests,"unchanged_scientific_or_backend_files":unchanged,"fixed_protocol_sections_equal":["matrix","fixed_numerics","expected_counts","runtime"],"qualifier_and_gaussian_equal_after_removing_only_time_boundary_probes":True,"full_sse_and_edit_equal_after_removing_probes_and_equivalent_enumerate_wrapper":True,"actual_limits_function_byte_identical":True,"changed_paths":changed,"diff":ident(patch),"original_failure_not_executed_or_reclassified":True,"candidate_imports":0,"io_qualification_calls":0,"scientific_matrix_calls":0,"models":0,"rng":0,"holdout_reads":0,"all_files":{str(p.relative_to(current)):ident(p.read_bytes()) for p in sorted(current.rglob("*")) if p.is_file()}}
raw=(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
with (root/"STATIC_PREPARATION.json").open("xb") as f:f.write(raw)
archive=root/"RB_Retention_V2_Source_Only.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(current.rglob("*")):
  if p.is_file():z.write(p,str(p.relative_to(current)))
 z.write(root/"STATIC_PREPARATION.json","preparation/STATIC_PREPARATION.json")
 z.write(root/"MINIMAL_V1_TO_V2.patch","preparation/MINIMAL_V1_TO_V2.patch")
with zipfile.ZipFile(archive) as z:
 if z.testzip() is not None:raise ValueError("CRC")
 for p in sorted(current.rglob("*")):
  if p.is_file() and z.read(str(p.relative_to(current)))!=p.read_bytes():raise ValueError("archive bytes")
print(json.dumps({"status":record["status"],"python_count":len(parsed),"manifests":manifests,"changed_paths":changed,"diff":ident(patch),"static_receipt":ident(raw),"archive":ident(archive.read_bytes()),"archive_path":str(archive),"candidate_imports":0,"io_calls":0,"scientific_calls":0},sort_keys=True))
