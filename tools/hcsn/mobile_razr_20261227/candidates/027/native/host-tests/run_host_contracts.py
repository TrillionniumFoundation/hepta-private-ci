#!/usr/bin/env python3
"""Linux HOST contracts only: real gcc/JNI/threads/clocks, synthetic backend, no SDK/phone."""
import argparse,hashlib,json,os,platform,shutil,signal,subprocess,tempfile,time
from pathlib import Path
PINS={
"htpa_bridge.c":"ed3db9d870190103b41ceec246607a588e5c3599b169671215f1ed28d77c15da",
"htpa_bridge.h":"a2761cb70883c78439f28179d9b1d5857087bc60ec4d9adf6a7fa278e597e7c3",
"htpa_scope.c":"edd2babfdab481f1678060ba7018e6f2dd6db464fb58c8f9b2300c48f6ecebfd",
"htpa_scope.h":"6247bcb6351b45682c6b85eaf9a5cf2f9961046f0c5df02dd33362327afb53f8",
"htpa_backend.h":"5d81310a85b910b01a3d2d41654e0947e7e28c01fa6ceb43e1ee9bc9992466d4",
"htpa_backend_qnn.c":"db0da5215f6be9325565da728ce474132b94d6185b6eac0ba715360fbe0f16db"}
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def need(x,m):
 if not x:raise RuntimeError(m)
def identity(p):
 b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":sha(b),"git_blob_sha":blob(b)}
def verify_log(p,fixture):
 rows=[json.loads(x) for x in p.read_text().splitlines()];seen=set();count=0;cases=set();summary=None
 for x in rows:
  need(x.get("fixture")==fixture,"explicit synthetic marker")
  if x.get("summary"):need(summary is None,"unique summary");summary=x;continue
  r=x["receipt"];count+=1;cases.add(x["case"])
  need(r["schema"]=="hepta.htp-dense-jni.receipt.v1","exact schema")
  for k in ["success","retired","cleanup_known","owner_thread","app_uid_verified","authority_granted","business_state_committed","cpu_dense_fallback","hardware_precision_observed","hardware_fp32_math_claimed","nested_profile_times_summed","raw_receipt_fresh","output_accepted"]:
   need(type(r[k]) is bool,"boolean "+k)
  for k in ["authority_granted","business_state_committed","cpu_dense_fallback","hardware_precision_observed","hardware_fp32_math_claimed","nested_profile_times_summed"]:need(r[k] is False,"no false authority/hardware claim")
  for k in ["session_id","call_sequence","code","output_elements","app_uid","owner_pid","owner_tid","caller_pid","caller_tid"]:need(type(r[k]) is int,"integer "+k)
  for clock in ["boottime","monotonic"]:need(0<r["started_"+clock+"_ns"]<=r["finished_"+clock+"_ns"],"actual clock order")
  for kind in ["task","open","event"]:need(r[kind+"_deadline_boottime_ns"]==r[kind+"_deadline_elapsed_ms"]*1000000,"original elapsed conversion")
  if r["session_id"]>0:
   key=(r["session_id"],r["call_sequence"]);need(key not in seen,"no receipt replay");seen.add(key)
   need(r["app_uid"]>=10000 and r["task_id"]=="H\u4efb\U0001f680","HOST UID/lossless UTF16")
  if not r["raw_receipt_fresh"]:need(r["raw_receipt"] is None,"no stale raw")
  if not r["success"]:need(r["output_elements"]==0 and not r["output_accepted"],"no failed output")
  if r["operation"]=="close" and r["success"]:
   need(r["cleanup_known"] and r["phase"]=="closed","actual closed receipt")
   for k in ["bank_closed","control_destroyed","runtime_closed","environment_released"]:need(r["cleanup"][k] is True,"resource cleanup "+k)
   need(r["cleanup"]["pending"] is False,"no pending cleanup")
 need(summary and summary["passed"] and summary["live_backends"]==0,"complete successful summary")
 need(summary["receipts"]==count and summary["host_uid"]>=10000,"summary binding")
 return {"receipts":count,"cases":sorted(cases),"summary":summary}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ["native-root","native-java","r4-source","parameters","output"]:p.add_argument("--"+name,type=Path,required=True)
 p.add_argument("--allow-sudo-test-child",action="store_true")
 p.add_argument("--asan-without-lsan-for-host-ptrace",action="store_true",help="Explicit ASan/UBSan only for ptraced HOST; leak detection remains NOT_QUALIFIED")
 p.add_argument("--synthetic-uid-for-host-tests",action="store_true",help="TEST ONLY link getuid/geteuid=10000; kernel credentials unchanged and no App admission qualification")
 p.add_argument("--javac-via-module",action="store_true",help="Explicit real jdk.compiler module entry; never a fake compiler launcher")
 p.add_argument("--host-jni-include",type=Path,help="Official pinned OpenJDK HOST headers; required only with explicit module mode")
 a=p.parse_args();base=a.native_root.resolve();src=base/"source";tests=base/"host-tests";r4=a.r4_source.resolve();params=a.parameters.resolve()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 report={"schema":"hepta.htp316.host-ci.v1","passed":False,"scope":"HOST synthetic contracts, not QNN/Android/device evidence","commands":[],"phone_operations":0,"qnn_backend_linked":False,"android_admission":False}
 work=Path(tempfile.mkdtemp(prefix="daf91a-razr-native-",dir="/tmp"));os.chmod(work,0o755)
 def run(label,argv,timeout=90,env_delta=None):
  command=[str(x) for x in argv]
  row={"label":label,"argv":command,"rc":None,"started_monotonic_ns":time.monotonic_ns(),"timeout_seconds":timeout}
  report["commands"].append(row)
  stdout_path=out/(label+".stdout");stderr_path=out/(label+".stderr")
  process=None
  command_env=None
  if env_delta is not None:
   command_env=dict(os.environ);command_env.update(env_delta);row["explicit_environment_changes"]=dict(env_delta)
  def terminate_owned_group():
   if process is None:return
   pgid=process.pid
   row["termination_scope"]="only this command's start_new_session process group"
   if 0<os.getuid()<10000 and a.allow_sudo_test_child and Path(command[0]).name=="sudo":
    kill=shutil.which("kill");need(kill,"actual kill utility required for owned privileged test group")
    cleanup=[command[0],"-n","--",kill,"-KILL","--","-"+str(pgid)]
    row["termination_argv"]=cleanup
    result=subprocess.run(cleanup,capture_output=True,timeout=10)
    row["termination_rc"]=result.returncode
    row["termination_stdout"]=result.stdout.decode("utf-8","replace")
    row["termination_stderr"]=result.stderr.decode("utf-8","replace")
   else:
    try:os.killpg(pgid,signal.SIGKILL);row["termination_signal_sent"]=True
    except ProcessLookupError:row["termination_group_already_absent"]=True
   row["rc"]=process.wait(timeout=10)
   row["command_reaped"]=True
   try:os.killpg(pgid,0);row["owned_process_group_absent_observed"]=False
   except ProcessLookupError:row["owned_process_group_absent_observed"]=True
   except PermissionError:row["owned_process_group_absent_observed"]=False
  try:
   with stdout_path.open("xb") as stdout,stderr_path.open("xb") as stderr:
    process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,cwd=out,start_new_session=True,env=command_env)
    row["pid"]=process.pid;row["pgid"]=os.getpgid(process.pid)
    need(row["pgid"]==process.pid,"owned new process group required")
    try:
     row["rc"]=process.wait(timeout=timeout);row["command_reaped"]=True
    except subprocess.TimeoutExpired:
     row["timed_out"]=True
     terminate_owned_group()
     raise RuntimeError("command timeout: "+label)
  except BaseException:
   if process is not None and process.poll() is None:
    try:terminate_owned_group()
    except Exception as cleanup_error:row["termination_error"]=type(cleanup_error).__name__+": "+str(cleanup_error)
   raise
  finally:
   row["finished_monotonic_ns"]=time.monotonic_ns()
   row["seconds"]=(row["finished_monotonic_ns"]-row["started_monotonic_ns"])/1000000000
   for key,path in [("stdout",stdout_path),("stderr",stderr_path)]:
    if path.exists():row[key+"_sha256"]=sha(path.read_bytes());row[key+"_bytes"]=path.stat().st_size
  need(row["rc"]==0,"command failed: "+label)
  return subprocess.CompletedProcess(command,row["rc"],stdout_path.read_bytes(),stderr_path.read_bytes())

 try:
  need(platform.system()=="Linux" and platform.machine() in ("x86_64","amd64"),"Linux x86_64 HOST only")
  report["inputs"]=[]
  for name,pin in PINS.items():
   item=identity(src/name);need(item["sha256"]==pin,"production source pin "+name);report["inputs"].append(item)
  model=identity(r4/"lsq_model.h");need(model["sha256"]=="a56223ef85d618f8a2f7def11547a2de14aad739370ce7bde4b95126c8c8cda7","original R4 model header")
  param=identity(params);need(param["bytes"]==910429 and param["sha256"]=="992716785fa42f8787f1024ead421831a74d609e99621ae72e51ca7bce7dfd6c","original fixed parameter payload")
  jni=base/"drafts/htpa_jni.draft.c";need(blob(jni.read_bytes())=="e90d889b2eb86af4c00cf3849eb9fb34733b98da","reviewed JNI source")
  report["inputs"] += [model,param,identity(jni),identity(a.native_java.resolve()),identity(Path(__file__).resolve())]
  report["inputs"] += [identity(tests/name) for name in ["fixture.h","synthetic_backend.c","contract_tests.c","owner_launcher.c","jni_fixture_access.c","HostJniContractTest.java"]]
  cc=shutil.which("gcc");need(cc,"gcc")
  java_path=shutil.which("java");need(java_path,"actual java")
  home=Path(os.environ.get("JAVA_HOME",str(Path(java_path).resolve().parent.parent))).resolve()
  java=home/"bin/java"
  if a.javac_via_module:
   need(a.host_jni_include is not None,"explicit official HOST JNI header directory required")
   jni_include=a.host_jni_include.resolve()
   official={"jni.h":(76018,"99e64ebbe749e6df284f852f11b3c73f6ea97baf15120428f40f887fe0616e61"),"linux/jni_md.h":(2208,"88cb5c33e306900dd35a78d5a439087123b8e91b0986bb5acb42cc9bd2fcc42e")}
   for name,pin in official.items():
    header=identity(jni_include/name);need((header["bytes"],header["sha256"])==pin,"official OpenJDK HOST JNI header "+name)
   javac=[java,"-m","jdk.compiler/com.sun.tools.javac.Main"]
   javap=[java,"-m","jdk.jdeps/com.sun.tools.javap.Main"]
  else:
   need(a.host_jni_include is None,"header override requires explicit module mode")
   jni_include=home/"include";javac=[home/"bin/javac"];javap=[home/"bin/javap"]
   need(javac[0].is_file() and javap[0].is_file(),"actual full JDK tools required")
  need((jni_include/"jni.h").is_file() and (jni_include/"linux/jni_md.h").is_file(),"real JDK JNI headers")
  report["toolchain"]={"mode":"real-modules-with-official-pinned-HOST-headers" if a.javac_via_module else "installed-full-JDK","home":str(home),"java":identity(java.resolve()),"javac_entry":[str(x) for x in javac],"javap_entry":[str(x) for x in javap],"android_ndk":False}
  report["jni_headers"]=[identity(jni_include/"jni.h"),identity(jni_include/"linux/jni_md.h")]
  run("gcc-version",[cc,"--version"]);run("java-version",[java,"-version"]);run("javac-version",javac+["-version"])
  classes=work/"classes";headers=work/"jni";classes.mkdir();headers.mkdir()
  run("javac",javac+["-encoding","UTF-8","-Xlint:all","-Werror","-h",headers,"-d",classes,a.native_java.resolve(),tests/"HostJniContractTest.java"])
  run("javap",javap+["-classpath",classes,"-s","org.trillionnium.hepta.hcsn.renewal.LeasedStemHtpNative"])
  report["generated_jni_headers"]=[identity(x) for x in sorted(headers.glob("*.h"))]
  original=(src/"htpa_backend_qnn.c").read_text()
  start="static int bits_equal(";end="int htpa_backend_allocate("
  need(original.count(start)==1 and original.count(end)==1,"unique actual weight verifier source slice")
  body=original[original.index(start):original.index(end)]
  extracted=work/"actual_weight_verifier.c"
  extracted.write_text('#include "htpa_backend.h"\n#include "lsq_model.h"\n#include <math.h>\n#include <string.h>\n'+body)
  report["weight_verifier_slice_sha256"]=sha(body.encode())
  include=["-I",str(src),"-I",str(r4),"-I",str(tests),"-I",str(headers),"-I",str(jni_include),"-I",str(jni_include/"linux")]
  strict=["-std=c11","-Wall","-Wextra","-Werror","-Wconversion","-Wshadow","-pedantic","-O2","-fPIC","-fno-fast-math","-ffp-contract=off"]
  run("production-jni-syntax",[cc]+strict+include+["-fsyntax-only",jni,src/"htpa_bridge.c",src/"htpa_scope.c"])
  common=[src/"htpa_bridge.c",src/"htpa_scope.c",tests/"synthetic_backend.c",extracted,params]
  flags=strict+["-Wno-misleading-indentation","-fvisibility=hidden"]+include
  if a.synthetic_uid_for_host_tests:
   need(not a.allow_sudo_test_child,"select synthetic UID or privileged child, never both")
   uid_fixture=tests/"host_uid_fixture.c";report["inputs"].append(identity(uid_fixture))
   common.append(uid_fixture);flags.append("-Wl,--wrap=getuid,--wrap=geteuid")
  run("compile-contract",[cc]+flags+[tests/"contract_tests.c"]+common+["-pthread","-lm","-o",work/"contract_tests"])
  run("compile-contract-asan",[cc]+flags+["-O1","-g","-fsanitize=address,undefined","-fno-omit-frame-pointer",tests/"contract_tests.c"]+common+["-pthread","-lm","-o",work/"contract_tests_asan"])
  library=work/"libhtpa_host_contract_fixture.so"
  run("link-host-jni-fixture",[cc]+flags+["-shared","-Wl,-z,defs","-Wl,-z,relro,-z,now","-Wl,-soname,libhtpa_host_contract_fixture.so",jni,tests/"jni_fixture_access.c"]+common+["-pthread","-lm","-o",library])
  run("compile-owner-launcher",[cc,"-std=c11","-Wall","-Wextra","-Werror",tests/"owner_launcher.c","-o",work/"owner_launcher"])
  nm=run("fixture-jni-exports",["nm","-D","--defined-only",library]).stdout.decode()
  exports=[line.split()[-1] for line in nm.splitlines() if "Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_" in line]
  need(len(exports)==6 and len(set(exports))==6,"exact six production JNI exports in HOST fixture")
  run("fixture-elf",["readelf","-h","-d",library])
  report["host_fixture_library"]=identity(library);report["jni_exports"]=sorted(exports)
  prefix=[]
  if 0<os.getuid()<10000 and not a.synthetic_uid_for_host_tests:
   need(a.allow_sudo_test_child,"explicit sudo test-child opt-in required; production UID check unchanged")
   sudo=shutil.which("sudo");need(sudo,"sudo required for actual test UID");prefix=[sudo,"-n","--"]
  report["actual_host_uid"]=os.getuid();report["actual_host_euid"]=os.geteuid()
  report["synthetic_uid_fixture"]=a.synthetic_uid_for_host_tests
  report["actual_kernel_uid_admission_qualified"]=False
  report["uid_scope"]=("Explicit TEST ONLY getuid/geteuid link fixture returns 10000; actual kernel credentials unchanged; no production source edit or Android App admission" if a.synthetic_uid_for_host_tests else "Reviewed launcher uses actual kernel HOST UID/GID >=10000 before exec; no production getuid replacement; not Android App admission")
  # Only this owned temporary tree is made readable/executable for the test UID.
  for owned in work.rglob("*"):
   os.chmod(owned,0o755 if owned.is_dir() or owned.suffix in ("",".so") else 0o644)
  launcher=[] if a.synthetic_uid_for_host_tests else prefix+[str(work/"owner_launcher")]
  run("native-contract",launcher+[str(work/"contract_tests")],45)
  report["native_contract"]=verify_log(out/"native-contract.stdout","HOST_SYNTHETIC_CONTRACT_NOT_HARDWARE")
  asan_label="native-contract-asan-no-lsan" if a.asan_without_lsan_for_host_ptrace else "native-contract-asan"
  asan_env={"ASAN_OPTIONS":"detect_leaks=0"} if a.asan_without_lsan_for_host_ptrace else None
  report["sanitizer_scope"]={"address_sanitizer":True,"undefined_behavior_sanitizer":True,"leak_detection_requested":not a.asan_without_lsan_for_host_ptrace,"leak_detection_qualified":False,"explicit_host_ptrace_variant":a.asan_without_lsan_for_host_ptrace}
  run(asan_label,launcher+[str(work/"contract_tests_asan")],45,env_delta=asan_env)
  report["asan_contract"]=verify_log(out/(asan_label+".stdout"),"HOST_SYNTHETIC_CONTRACT_NOT_HARDWARE")
  report["sanitizer_scope"]["leak_detection_qualified"]=not a.asan_without_lsan_for_host_ptrace
  run("jni-contract",launcher+[str(java),"-Xcheck:jni","-cp",str(classes),"org.trillionnium.hepta.hcsn.renewal.HostJniContractTest",str(library)],45)
  report["jni_contract"]=verify_log(out/"jni-contract.stdout","HOST_SYNTHETIC_JNI_NOT_HARDWARE")
  jni_err=(out/"jni-contract.stderr").read_text()
  need("WARNING in native method" not in jni_err and "FATAL ERROR in native method" not in jni_err,"checked JNI clean")
  for item in report["inputs"]:need(sha(Path(item["path"]).read_bytes())==item["sha256"],"input unchanged "+item["path"])
  report["inputs_unchanged"]=True;report["passed"]=True
 except Exception as exc:
  report["error"]=type(exc).__name__+": "+str(exc)
 finally:
  report["elapsed_scope"]="Timing is HOST harness execution only; no phone model or business deadline claim"
  (out/"RESULT.json").write_text(json.dumps(report,indent=2)+"\n")
  print(json.dumps(report,indent=2),flush=True)
  shutil.rmtree(work)
 return 0 if report["passed"] else 1
if __name__=="__main__":raise SystemExit(main())
