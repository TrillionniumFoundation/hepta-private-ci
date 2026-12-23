"""Read the two fixed original D compile failures without executing archive contents."""
import hashlib,io,json,os,stat,sys,tempfile,urllib.parse,urllib.request,zipfile
from pathlib import Path,PurePosixPath
def require(value,message):
 if not value:raise ValueError(message)
def identity(raw):
 return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
def parse(raw):
 def pairs(rows):
  result={}
  for key,value in rows:
   require(key not in result,"duplicate JSON key");result[key]=value
  return result
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda value:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def js(value):return(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def save(path,raw):
 with path.open("xb") as stream:stream.write(raw)
data=parse(sys.stdin.read())
meta=data["git"]
require(meta["source_commit"]=="8378004dc472a8c556829104a23696b08856920d" and meta["source_tree"]=="117f18b5693996cea58b0c71b1ce78a7b491af01" and meta["product_source"]=="5cb7302ff404aa8df0421d9109ffd6f11b8b4f64" and meta["git_tree_entries"]==12748 and meta["truncated"] is False and len(meta["files"])==541,"fixed exact Git source")
fixed=[(15521626541,142860912762,2261266,"1130d3c27327eda2cbe4da48f2476d22f0d5cf3c624698a456675b7902551b2f"),(15523178764,142860912931,2260928,"c0ffcdd2af895a7d9e14a2caa19139b4ddfe6b3cd103358bc60f3f6b90a68612")]
require([tuple(row[k] for k in ("id","job","bytes","sha256")) for row in data["artifacts"]]==fixed,"fixed original artifacts")
root=Path(tempfile.mkdtemp(prefix="hepta-owner-d-compile-failure-readback-fadf-")).resolve();os.chmod(root,0o700)
save(root/"SOURCE_GIT_INPUT.json",js(meta));save(root/"reader.py",data["reader"].encode())
results=[]
for row in data["artifacts"]:
 folder=root/str(row["id"]);folder.mkdir(mode=0o700)
 try:
  require(urllib.parse.urlsplit(row["url"]).scheme=="https","HTTPS only")
  with urllib.request.urlopen(row["url"],timeout=60) as response:
   require(urllib.parse.urlsplit(response.url).scheme=="https","HTTPS redirect only")
   raw=response.read(row["bytes"]+1)
  require(len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"],"original ZIP identity")
  save(folder/"ORIGINAL.zip",raw)
  archive=zipfile.ZipFile(io.BytesIO(raw));infos=archive.infolist()
  require(len(infos)<=2048 and sum(x.file_size for x in infos)<=64*1024*1024,"bounded archive")
  files={};names=set()
  for item in infos:
   path=PurePosixPath(item.filename)
   require(item.filename not in names and not path.is_absolute() and ".." not in path.parts and "\\" not in item.filename and not item.flag_bits&1 and not stat.S_ISLNK(item.external_attr>>16),"unique regular archive path")
   names.add(item.filename)
   if item.is_dir():continue
   require(path.as_posix()==item.filename,"canonical archive path")
   files[item.filename]=archive.read(item)
  prefix="dev-native-owner-worker-native/"
  outer={"dev-native-owner-tmp-controls.log","dev-native-owner-report-controls.log"}
  require(all(name.startswith(prefix) or name in outer for name in files),"archive outer scope")
  inner={name[len(prefix):]:value for name,value in files.items() if name.startswith(prefix)}
  manifest=parse(inner["MANIFEST.json"])
  require(set(manifest)==set(inner)-{"MANIFEST.json"},"complete inner manifest")
  for name,pin in manifest.items():
   require(type(pin["bytes"]) is int and len(inner[name])==pin["bytes"] and hashlib.sha256(inner[name]).hexdigest()==pin["sha256"],"manifest bytes "+name)
  source=parse(inner["SOURCE.json"])
  require(source["commit"]==meta["source_commit"] and source["tree"]==meta["source_tree"] and source["product_source"]==meta["product_source"] and set(source["files"])==set(meta["files"]),"source identity and denominator")
  retained={name[len("SOURCE_BEFORE/"):] for name in inner if name.startswith("SOURCE_BEFORE/")}
  require(retained==set(meta["files"]),"raw Git source set")
  compared=[]
  for name,pin in sorted(meta["files"].items()):
   actual=identity(inner["SOURCE_BEFORE/"+name])
   require(pin["mode"] in ["100644","100755"] and actual["git_blob"]==pin["git_blob"] and actual["bytes"]==pin["bytes"] and actual["sha256"]==source["files"][name],"raw Git bytes "+name)
   compared.append(dict(path=name,mode=pin["mode"],**actual))
  execution=parse(inner["EXECUTION.json"])
  commands=execution["commands"]
  require([x["name"] for x in commands]==["preflight-format","fixture-binaries"] and [x["exit_code"] for x in commands]==[0,101],"exact preflight then compile failure")
  compile_log=inner["logs/fixture-binaries.log"].decode()
  require("error[E0433]" in compile_log and "hepta-agent-protocol/src/lib.rs:746" in compile_log and "serde_json::Value" in compile_log,"actual missing production dependency")
  absent=["NEXTEST_INVENTORY.json","ORIGINAL.junit.xml","ORIGINAL_TEST_RESULT.json","QUALIFICATION.json","FIXTURE_BINARIES.json"]
  require(all(name not in inner for name in absent) and not any(name.startswith("EXPLICIT_PARENT_") for name in inner),"unreached native stages")
  tmp=parse(inner["TEMP_ROOT.json"])
  require(tmp["cleaned"] is True and tmp["root_exists"] is False and tmp["cleanup_error"] is None,"actual owned temporary cleanup")
  controls=parse(inner["REPORT_CONTROLS.log"])
  require(controls==dict(status="PASS",pure_controls=24,native_test_executions=0,owner_executions=0,model_executions=0,http_requests=0),"pure report controls")
  require(b"Ran 8 tests" in inner["TEMP_CONTROLS.log"] and inner["TEMP_CONTROLS.log"].rstrip().endswith(b"OK"),"owned temporary controls")
  report=dict(status="original compile failure verified",run=46708422809,job=row["job"],artifact=row["id"],original_zip=identity(raw),archive_members=len(infos),manifest_files=len(manifest),selected_raw_git_sources=len(compared),source_files=compared,source_commit=meta["source_commit"],source_tree=meta["source_tree"],product_source=meta["product_source"],execution=execution,temporary_root=tmp,report_controls=controls,original_preflight_passed=True,fixture_build_exit=101,native_tests_executed=False,explicit_parents_executed=False,scoped_fix_executed=False,final_format_executed=False,qualification_passed=False,absent_native_outputs=absent,files=sorted(inner),archive_code_execution=False,model_execution=False)
  save(folder/"READBACK.json",js(report))
  results.append(dict(artifact=row["id"],path=str(folder),original_zip=identity(raw),readback=identity((folder/"READBACK.json").read_bytes()),members=len(infos),manifest_files=len(manifest),sources=len(compared),status="verified compile failure"))
 except BaseException as error:
  failure=dict(type=type(error).__name__,http_code=getattr(error,"code",None))
  if isinstance(error,(ValueError,KeyError)):failure["message"]=str(error)
  save(folder/"FAILURE.json",js(failure))
  results.append(dict(artifact=row["id"],path=str(folder),status="reader failed",failure=failure))
failed=any(row["status"]!="verified compile failure" for row in results)
save(root/"EXECUTION.json",js(dict(results=results,reader_exit=1 if failed else 0,native_or_model_executions=0)))
print(json.dumps(dict(output=str(root),artifacts=results,reader_exit=1 if failed else 0)),flush=True)
raise SystemExit(1 if failed else 0)
