"""Actual native fixture controls; never opens the public final pool."""
import hashlib,json,os,resource,shutil,signal,subprocess,sys,time
from pathlib import Path
ROOT=Path("/tmp/hepta-kernel-router-calibrated-d965")
BASE="97b111fb99570a0beacf8af9677d5db491fb956c"
ROOT.mkdir(exist_ok=False)
OUT=ROOT/"EXECUTION";OUT.mkdir()
SOURCE=ROOT/"source";TOOLS=ROOT/"tools";TOOLS.mkdir()
started=time.perf_counter();steps=[]
os.nice(10)
env=dict(os.environ)
env.update(CARGO_BUILD_JOBS="2",GIT_TERMINAL_PROMPT="0",PYTHONDONTWRITEBYTECODE="1")
env["PATH"]=str(TOOLS)+":/home/qq/.cargo/bin:"+env.get("PATH","/usr/bin:/bin")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(name,value):
 with (OUT/name).open("x") as f:json.dump(value,f,sort_keys=True,indent=2);f.write("\n")
def run(name,argv,cwd=None,expected=0,reason=None):
 tick=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
 with (OUT/(name+".log")).open("xb") as f:
  proc=subprocess.Popen(argv,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
  try:code=proc.wait(timeout=600)
  except subprocess.TimeoutExpired:
   os.killpg(proc.pid,signal.SIGKILL);proc.wait();code=-9
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 row=dict(name=name,argv=argv,cwd=str(cwd) if cwd else None,exit_code=code,expected_exit_code=expected,wall_seconds=time.perf_counter()-tick,child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
 steps.append(row);print(json.dumps(row),flush=True)
 if code!=expected:raise RuntimeError("command failed: "+name)
 if reason and reason not in (OUT/(name+".log")).read_text():raise ValueError("specific refusal missing: "+name)
 return row
try:
 save("PLAN.json",dict(schema="hepta.calibrated-router.native-controls.v1",base=BASE,original_source_file_sha256="d74481d740bb28f18fbcc029adbd31b975abb606eca0e8ff3dfd6716b7376a62",patch_sha256="16bcb4d0b7039196fb2d0cab154d6858c624a53050a467fdbec5ee4cd56d7ef6",fixture_only=True,public_data_read=False,final_source_read=False,new_fits_on_public_data=False,tests_after_fix_or_format=False,cargo_build_jobs=2,nice_increment=10,per_command_timeout_seconds=600,process_group_timeout=True))
 run("clone",["git","clone","--no-hardlinks","--no-checkout","/tmp/hepta-kernel-router-native-1f53-d965/source",str(SOURCE)])
 run("fetch",["git","fetch","--no-tags","--depth=4","https://github.com/TrillionniumFoundation/hepta-private-ci.git",BASE],SOURCE)
 run("checkout",["git","checkout","--detach",BASE],SOURCE)
 run("clean",["git","diff","--exit-code"],SOURCE)
 toolpins={}
 for name,pin in (("just","50cd9b4a47c26a2570a0cca1bf86a106290b1cd35b131630696f63b9fbd1400d"),("cargo-nextest","eae075c1f810a15aa3ffa31d774d2a9e3dbbbab3d0a1b8c3abad4f2cdb64c2b3")):
  original=Path("/tmp/hepta-kernel-router-native-1f53-d965/tools")/name
  raw=original.read_bytes()
  if sha(raw)!=pin:raise ValueError("official tool pin")
  target=TOOLS/name;target.write_bytes(raw);target.chmod(0o755)
  toolpins[name]=dict(bytes=len(raw),sha256=pin,source=str(original))
 save("TOOLS.json",toolpins)
 payload=Path("/tmp/hepta-calibrated-native-patch-d965.json").read_bytes()
 if sha(payload)!="16bcb4d0b7039196fb2d0cab154d6858c624a53050a467fdbec5ee4cd56d7ef6":raise ValueError("patch payload")
 files=json.loads(payload)
 if sha((SOURCE/"codex-rs/hepta-neuron/examples/digits_kernel_router.rs").read_bytes())!="d74481d740bb28f18fbcc029adbd31b975abb606eca0e8ff3dfd6716b7376a62":raise ValueError("base native source")
 for name,text in files.items():
  path=SOURCE/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
 save("SOURCE_BEFORE_TOOLS.json",{name:sha((SOURCE/name).read_bytes()) for name in files})
 run("stage-source",["git","add","--",*files],SOURCE)
 cwd=SOURCE/"codex-rs"
 run("example-controls",["just","test","--locked","-p","codex-hepta-neuron","--example","digits_kernel_router","--retries","0"],cwd)
 run("crate-tests",["just","test","--locked","-p","codex-hepta-neuron","--retries","0"],cwd)
 run("release-build",["cargo","build","--locked","--release","-p","codex-hepta-neuron","--example","digits_kernel_router"],cwd)
 binary=cwd/"target/release/examples/digits_kernel_router"
 save("BINARY_BEFORE_TOOLS.json",dict(bytes=binary.stat().st_size,sha256=sha(binary.read_bytes())))
 for name,mode,threshold,reason in (("old-command-nongrid","predict","-544627","route outside frozen protocol"),("new-command-out-of-range","predict_calibrated","16777217","route outside calibrated protocol")):
  destination=OUT/name
  argv=[str(binary),mode,"missing-data","missing-parent","missing-child","missing-router","missing-encoder","full",threshold,"intact",str(destination)]
  run(name,argv,SOURCE,expected=1,reason=reason)
  if (destination/"RESULT.json").exists():raise ValueError("rejected command published result")
 run("scoped-fix",["just","fix","-p","codex-hepta-neuron"],cwd)
 run("final-format",["just","fmt","--base",BASE],cwd)
 run("diff-check",["git","diff","--check"],SOURCE)
 after=OUT/"SOURCE_AFTER_TOOLS";after.mkdir()
 for name in files:
  (after/Path(name).name).write_bytes((SOURCE/name).read_bytes())
 save("SOURCE_AFTER_TOOLS.json",{name:sha((SOURCE/name).read_bytes()) for name in files})
 with (OUT/"FINAL_DIFF.patch").open("xb") as f:
  subprocess.run(["git","diff","HEAD","--",*files],cwd=SOURCE,env=env,stdout=f,check=True)
 status="passed";error=None
except BaseException as e:
 status="failed";error=type(e).__name__+": "+str(e)
save("EXECUTION.json",dict(schema="hepta.calibrated-router.native-controls-execution.v1",status=status,error=error,commands=steps,wall_seconds=time.perf_counter()-started,final_source_read=False,public_data_read=False,fixture_only=True,tests_after_fix_or_format=False))
print(json.dumps(dict(status=status,error=error,root=str(ROOT),wall_seconds=time.perf_counter()-started)),flush=True)
if error:sys.exit(1)
