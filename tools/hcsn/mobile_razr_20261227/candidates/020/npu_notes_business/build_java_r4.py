import hashlib,json,pathlib,stat,subprocess,sys,time,traceback,zipfile
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229")
C=R/"npu020-business-candidate-r1"
S=C/"source-snapshot-r4"
B=C/"build-r4"
P=R/"flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar"
def digest(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
def require(p,s,n=None):
 assert p.is_file() and not p.is_symlink(),str(p)
 assert (n is None or p.stat().st_size==n) and digest(p)==s,str(p)
def ref(p):
 return dict(path=str(p),bytes=p.stat().st_size,sha256=digest(p))
def save(p,obj):
 with p.open("x") as f:json.dump(obj,f,indent=2,sort_keys=True);f.write("\n")
Z=R/"npu020-business-candidate-r1-source-snapshot-r4.zip"
require(Z,"cce20be6b9bc124dd0a57602598052490e4e1b496677dc9d52d3b5ef8265e1ed",71321)
require(P,"1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65",8127611)
input_report=R/"flight019-prepare-budget-candidate-r1/build-r1/RESULT.json"
require(input_report,"cc7a73df8a3e8fa4cf2711efba2a94edc739829107b993cb8b72cf18515f0914")
shared=json.loads(input_report.read_text())["shared_inputs"]
for item in shared:require(pathlib.Path(item["path"]),item["sha256"],item["bytes"])
with zipfile.ZipFile(Z) as z:
 m=json.loads(z.read("SNAPSHOT.json"));assert m["source_count"]==12 and m["qualified"] is False
 assert set(z.namelist())==set(m["files"])|{"SNAPSHOT.json"}
 for name,sha in m["files"].items():
  assert ".." not in pathlib.PurePosixPath(name).parts and not name.startswith("/")
  assert hashlib.sha256(z.read(name)).hexdigest()==sha
 if S.exists():
  for name,sha in m["files"].items():require(S/name,sha)
 else:
  S.mkdir(parents=True)
  for name in z.namelist():
   f=S/name;f.parent.mkdir(parents=True,exist_ok=True)
   with f.open("xb") as out:out.write(z.read(name))
assert not B.exists()
B.mkdir();classes=B/"classes";classes.mkdir()
sources=sorted((S/"source/src").rglob("*.java"));assert len(sources)==12
deps=R/"app-candidate013/deps/compiler"
android=deps/"android.jar"
javac=R/"app-candidate013/toolchain/jdk/bin/javac"
prod=[deps/n for n in ["kotlin-stdlib-2.1.0.jar","annotations-23.0.0.jar","onnxruntime-android-1.21.1.jar","compile-only-window-infos.jar","ocr-dex-derived-host-only.jar","opencv-dex-derived-host-only.jar"]]
argv=[str(javac),"--release","8","-encoding","UTF-8","-implicit:none","-sourcepath","","-cp",":".join(map(str,[android,P]+prod)),"-d",str(classes)]+list(map(str,sources))
save(B/"javac.ARGV.json",argv)
result=dict(schema="hepta020.actual-java-candidate-build.v1",passed=False,parent_jar=ref(P),source_archive=ref(Z),shared_inputs=shared,source_count=12,phone_operations=0,native_operations=0,signed=False,installed=False,qualification_complete=False)
try:
 began=time.monotonic()
 cp=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
 (B/"javac.stdout").write_bytes(cp.stdout);(B/"javac.stderr").write_bytes(cp.stderr)
 result["javac"]=dict(returncode=cp.returncode,seconds=time.monotonic()-began,argv=ref(B/"javac.ARGV.json"),stdout=ref(B/"javac.stdout"),stderr=ref(B/"javac.stderr"))
 assert cp.returncode==0,cp.stderr.decode("utf-8","replace")
 families=[str(f.relative_to(S/"source/src"))[:-5] for f in sources]
 def allowed(n):return any(n==f+".class" or n.startswith(f+"$") and n.endswith(".class") for f in families)
 compiled={str(f.relative_to(classes)):f.read_bytes() for f in classes.rglob("*.class")}
 assert compiled and all(allowed(n) for n in compiled),sorted(compiled)
 with zipfile.ZipFile(P) as z:
  parent={i.filename:z.read(i) for i in z.infolist() if not i.is_dir()}
  assert len(parent)==len([i for i in z.infolist() if not i.is_dir()])
 old_family={n for n in parent if allowed(n)}
 assert old_family<=set(compiled),sorted(old_family-set(compiled))
 main_name="org/trillionnium/hepta/local/MainActivity.class"
 main_before=B/"MainActivity.before.class";main_after=B/"MainActivity.after.class"
 main_before.write_bytes(parent[main_name])
 tc=B/"host-tool-classes";tc.mkdir();tool_commands=[]
 exports=["--add-exports","java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED","--add-exports","java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
 def tool_run(label,argv):
  argv=list(map(str,argv));save(B/(label+".ARGV.json"),argv)
  p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
  (B/(label+".stdout")).write_bytes(p.stdout);(B/(label+".stderr")).write_bytes(p.stderr)
  tool_commands.append(dict(label=label,returncode=p.returncode,stdout=ref(B/(label+".stdout")),stderr=ref(B/(label+".stderr"))))
  assert p.returncode==0,p.stderr.decode("utf-8","replace")
  return p
 tool_run("ui-patch-javac",[javac,*exports,"-encoding","UTF-8","-d",tc,S/"tools/VerifyNpuBusinessBytecode.java",S/"tools/PatchNpuBackendPicker.java"])
 patched=tool_run("ui-exact-patch",[javac.with_name("java"),*exports,"-Xverify:all","-cp",tc,"PatchNpuBackendPicker",main_before,digest(main_before),main_after])
 ui=json.loads(patched.stdout.decode().strip().splitlines()[-1]);assert ui["passed"] and ui["changed_methods"]==2 and ui["before_sha256"]==digest(main_before) and ui["after_sha256"]==digest(main_after)
 compiled[main_name]=main_after.read_bytes()
 result["main_activity_exact_transform"]=dict(before=ref(main_before),after=ref(main_after),proof=ui,tool_sources=[ref(S/"tools/VerifyNpuBusinessBytecode.java"),ref(S/"tools/PatchNpuBackendPicker.java")],commands=tool_commands,source_recompiled=False)
 combined=dict(parent);combined.update(compiled)
 target=B/"compiled-app.jar"
 with zipfile.ZipFile(target,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name,data in sorted(combined.items()):
   info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o644<<16
   z.writestr(info,data)
 with zipfile.ZipFile(target) as z:
  assert set(z.namelist())==set(combined)
  for name,data in combined.items():assert z.read(name)==data
 changed={n:dict(before=hashlib.sha256(parent[n]).hexdigest() if n in parent else None,after=hashlib.sha256(data).hexdigest()) for n,data in compiled.items() if n not in parent or parent[n]!=data}
 assert all(allowed(n) or n==main_name for n in changed)
 result.update(passed=True,compiled_jar=ref(target),compiled_class_count=len(compiled),changed_classes=changed,all_other_jar_entries_identical=True,changed_families=families,source_refs=[ref(f) for f in sources])
except Exception as error:
 result["error"]=str(error);result["traceback"]=traceback.format_exc()
finally:
 save(B/"RESULT.json",result)
 print(json.dumps({"passed":result["passed"],"result":ref(B/"RESULT.json"),"compiled_jar":result.get("compiled_jar"),"error":result.get("error")},sort_keys=True))
sys.exit(0 if result["passed"] else 1)
