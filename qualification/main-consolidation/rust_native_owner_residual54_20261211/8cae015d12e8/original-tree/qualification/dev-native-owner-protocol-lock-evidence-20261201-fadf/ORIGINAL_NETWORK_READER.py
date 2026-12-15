"""Read the fixed original lock artifact; never execute source from its ZIP."""
import hashlib,io,json,os,stat,sys,tempfile,urllib.parse,urllib.request,zipfile
from pathlib import Path,PurePosixPath
def require(value,message):
 if not value:raise ValueError(message)
def identity(raw):
 return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
def parse(raw):
 def pairs(rows):
  d={}
  for k,v in rows:
   require(k not in d,"duplicate JSON key");d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def js(value):return(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def save(path,raw):
 with path.open("xb") as f:f.write(raw)
data=parse(sys.stdin.read());meta=data["git"]
require(meta["source_commit"]=="eae8ee4a27bdfeafd2bec3c7417c35c46e44e033" and meta["source_tree"]=="ab3cca8165c29cd89e82ccb7ed00c3935ed8814a" and meta["product_source"]=="66f5a6f035308c2538fd99fe583629ce8c97aaba" and meta["git_tree_entries"]==12744 and meta["truncated"] is False and len(meta["files"])==256,"exact source metadata")
root=Path(tempfile.mkdtemp(prefix="hepta-owner-d-protocol-lock-readback-fadf-")).resolve();os.chmod(root,0o700)
save(root/"SOURCE_GIT_INPUT.json",js(meta));save(root/"reader.py",data["reader"].encode());save(root/"FULL_JOB.log",data["full_log"].encode())
try:
 require(urllib.parse.urlsplit(data["url"]).scheme=="https","HTTPS only")
 with urllib.request.urlopen(data["url"],timeout=60) as response:
  require(urllib.parse.urlsplit(response.url).scheme=="https","HTTPS redirect only")
  raw=response.read(829134)
 require(len(raw)==829133 and hashlib.sha256(raw).hexdigest()=="c2b74317221c9debc7a650305a9ec3293283808cd8b0c1b394c20de35b7e2418","fixed original ZIP")
 save(root/"ORIGINAL.zip",raw)
 archive=zipfile.ZipFile(io.BytesIO(raw));infos=archive.infolist()
 require(len(infos)<=1024 and sum(x.file_size for x in infos)<=32*1024*1024,"archive bound")
 files={};names=set()
 for item in infos:
  path=PurePosixPath(item.filename)
  require(item.filename not in names and not path.is_absolute() and ".." not in path.parts and "\\" not in item.filename and not item.flag_bits&1 and not stat.S_ISLNK(item.external_attr>>16),"unique safe path")
  names.add(item.filename)
  if item.is_dir():continue
  require(path.as_posix()==item.filename,"canonical path");files[item.filename]=archive.read(item)
 manifest=parse(files["MANIFEST.json"])
 require(set(manifest)==set(files)-{"MANIFEST.json"},"complete manifest")
 for name,pin in manifest.items():
  require(type(pin["bytes"]) is int and len(files[name])==pin["bytes"] and hashlib.sha256(files[name]).hexdigest()==pin["sha256"],"manifest identity "+name)
 source=parse(files["SOURCE.json"])
 require(source["commit"]==meta["source_commit"] and source["tree"]==meta["source_tree"] and source["product"]==meta["product_source"] and set(source["files"])==set(meta["files"]),"source header and scope")
 require({p[len("SOURCE_BEFORE/"):] for p in files if p.startswith("SOURCE_BEFORE/")}==set(meta["files"]),"retained source denominator")
 compared=[]
 for name,pin in sorted(meta["files"].items()):
  actual=identity(files["SOURCE_BEFORE/"+name])
  require(actual["git_blob"]==pin["git_blob"] and actual["bytes"]==pin["bytes"] and pin["mode"] in ["100644","100755"] and actual["sha256"]==source["files"][name]["sha256"] and actual["bytes"]==source["files"][name]["bytes"],"actual raw Git source "+name)
  compared.append(dict(path=name,mode=pin["mode"],**actual))
 execution=parse(files["EXECUTION.json"]);commands=execution["commands"]
 expected=["just-version","bazel-version","source-fmt","bazel-lock-update","bazel-lock-check","protocol-library-query","composed-test-query","worker-binary-query","diff-check"]
 require([x["name"] for x in commands]==expected and all(x["exit_code"]==0 for x in commands),"all nine actual commands")
 require(execution["status"]=="completed" and execution["original_error"] is None and execution["preservation_errors"]==[] and execution["native_tests_run"] is False and execution["model_evaluation_run"] is False,"execution boundary")
 for command in commands:
  name=command["name"];intent=parse(files["logs/"+name+".intent.json"]);done=parse(files["logs/"+name+".json"])
  require(done==command and intent["name"]==name and intent["argv"]==command["argv"],"actual command intent and result")
 require(commands[2]["argv"]==["just","fmt","--check","--base","5cb7302ff404aa8df0421d9109ffd6f11b8b4f64"] and commands[3]["argv"]==["just","bazel-lock-update"] and commands[4]["argv"]==["just","bazel-lock-check"],"original command identities")
 labels={"protocol-library-query":"//codex-rs/hepta-agent-protocol:hepta-agent-protocol","composed-test-query":"//codex-rs/hepta-agentd:hepta-agentd-native_worker_dev_owner-test","worker-binary-query":"//codex-rs/hepta-infer-worker-host:hepta-infer-worker"}
 for name,label in labels.items():
  require(label in files["logs/"+name+".log"].decode().splitlines(),"actual queried target "+name)
 original=files["SOURCE_BEFORE/MODULE.bazel.lock"];generated=files["MODULE.bazel.lock"]
 require(identity(original)["git_blob"]==meta["files"]["MODULE.bazel.lock"]["git_blob"],"original lock Git identity")
 changed=original!=generated
 status=files["SOURCE_STATUS.txt"].decode();diff=files["SOURCE_DIFF.patch"].decode()
 if not changed:require(not status and not diff,"unchanged lock with clean full source")
 else:require(all(line[3:]=="MODULE.bazel.lock" for line in status.splitlines()) and bool(diff),"only generated module lock changed")
 save(root/"GENERATED_MODULE.bazel.lock",generated)
 report=dict(status="passed",run=46717477827,job=142893433558,artifact=15526330963,original_zip=identity(raw),archive_members=len(infos),manifest_files=len(manifest),source_commit=meta["source_commit"],source_tree=meta["source_tree"],product_source=meta["product_source"],selected_raw_git_sources=len(compared),source_files=compared,execution=execution,original_lock=identity(original),generated_lock=identity(generated),generated_lock_changed=changed,source_status=status,source_diff=diff,all_actual_query_labels=labels,full_product_format_passed=True,native_package_tests=False,privileged_owner_execution=False,model_execution=False,archive_code_execution=False,cost_scope=execution["cost_scope"])
 save(root/"READBACK.json",js(report))
 print(json.dumps(dict(output=str(root),readback=identity((root/"READBACK.json").read_bytes()),original_zip=identity(raw),source_git_input=identity((root/"SOURCE_GIT_INPUT.json").read_bytes()),members=len(infos),manifest_files=len(manifest),sources=len(compared),generated_lock=identity(generated),generated_lock_changed=changed,commands=9,reader_exit=0)),flush=True)
except BaseException as error:
 failure=dict(type=type(error).__name__,http_code=getattr(error,"code",None))
 if isinstance(error,(ValueError,KeyError)):failure["message"]=str(error)
 save(root/"FAILURE.json",js(failure));print(json.dumps(dict(output=str(root),failure=failure,reader_exit=1)),flush=True);raise
