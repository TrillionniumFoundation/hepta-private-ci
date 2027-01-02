#!/usr/bin/env python3
"""HOST-only actual-JAR lifecycle and preservation qualification. No Android I/O."""
import argparse,hashlib,json,pathlib,subprocess,time,zipfile
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229")
P=R/"ctrip021-candidate-r1"
PARENT=R/"combined020-r1/build-r1/combined-app.jar"
PARENT_SHA="e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731"
JOURNAL=R/"controller568766020-r1/controller/source/sessions/ctrip020-a1/entry-1798692006727846607-capture/after-capture-general-01.json"
START=R/"ctrip020-a1-root-originals-r1/GENERAL-PERMISSION-START.json"
JSON_JAR=R/"app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar"
EX=["--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED","--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 p=pathlib.Path(p);b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":sha(b)}
def save(p,o):
 with pathlib.Path(p).open("x")as f:json.dump(o,f,indent=2,ensure_ascii=False);f.write("\n")
 return ref(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--jar",required=True);ap.add_argument("--jar-sha256",required=True);ap.add_argument("--out",required=True);a=ap.parse_args()
 out=pathlib.Path(a.out);out.mkdir();jar=pathlib.Path(a.jar);assert ref(jar)["sha256"]==a.jar_sha256
 assert ref(PARENT)["sha256"]==PARENT_SHA
 assert ref(JOURNAL)["sha256"]=="083c32597f5104788f7742dff72c52c303353dd3e9044cf4935f76e8dc96ccf6"
 assert ref(START)["sha256"]=="c10fd551a4790d70788c21b607aecb5846a612e9cfdb8e8ab7ceb36be6158996"
 conf=R/"app-candidate013/inputs-r1.json";assert ref(conf)["sha256"]=="a535161caed55d7414bb5c82b0d7e30664e3047087a0e363e4f6ce06f2d9092c"
 cfg=json.loads(conf.read_bytes());java=cfg["pins"]["java"];jc=cfg["pins"]["javac"];deps=[cfg["pins"]["android_jar"]]+cfg["dependencies"]
 for x in [java,jc]+deps:assert ref(x["path"])["sha256"]==x["sha256"]
 tests=sorted((P/"tests-r1").rglob("*.java"));tools=[P/"tools-r4/BuildInitialReadyPorts.java",P/"tools-r3/VerifyInitialReadyPreservation.java"]
 inputs={"actual_final_jar":ref(jar),"parent":ref(PARENT),"compiler":jc,"java":java,"dependencies":deps,
  "aosp_json":ref(JSON_JAR),"historical_journal":ref(JOURNAL),"historical_permission_start":ref(START),
  "test_sources":[ref(x)for x in tests],"tools":[ref(x)for x in tools],"runner":ref(pathlib.Path(__file__))}
 save(out/"INPUTS.json",inputs);calls=[];groups={}
 def run(name,argv,timeout=120):
  argref=save(out/(name+".ARGV.json"),argv);began=time.monotonic();p=subprocess.run(argv,capture_output=True,timeout=timeout)
  for n,b in [("stdout",p.stdout),("stderr",p.stderr)]:
   with (out/(name+"."+n)).open("xb")as f:f.write(b)
  record={"name":name,"argv":argref,"exit_code":p.returncode,"seconds":time.monotonic()-began,
   "stdout":ref(out/(name+".stdout")),"stderr":ref(out/(name+".stderr"))};calls.append(record);save(out/(name+".RESULT.json"),record)
  if p.returncode:raise RuntimeError(name+" failed: "+p.stderr.decode(errors="replace")[-8000:]+p.stdout.decode(errors="replace")[-2000:])
  return p.stdout.decode()
 result={"schema":"hepta021.initial-ready-actual-jar-qualification.v1","pass":False,"actual_final_jar":ref(jar),"parent":ref(PARENT),
  "inputs":ref(out/"INPUTS.json"),"groups":groups,"actual_host_calls":calls,"phone_operations":0,"phone_timing_verified":False,
  "historical_failed_task_rewritten":False,"production_currentness_or_input_guards_modified_for_tests":False,
  "host_fixture_ports_are_production":False}
 try:
  tc=out/"toolclasses";tc.mkdir();runtime=":".join([str(JSON_JAR),str(jar)]+[d["path"]for d in deps])
  run("tools-javac",[jc["path"],"-encoding","UTF-8",*EX,"-cp",runtime,"-d",str(tc),*[str(x)for x in tools]])
  raw=run("preservation",[java["path"],*EX,"-cp",str(tc)+":"+runtime,"VerifyInitialReadyPreservation",str(PARENT),str(jar)])
  groups["preservation"]=json.loads(raw);assert groups["preservation"]["pass"] is True
  ports=out/"fixture-original-classes"
  run("build-host-ports",[java["path"],*EX,"-cp",str(tc)+":"+runtime,"BuildInitialReadyPorts",str(jar),str(ports)])
  classes=out/"testclasses";classes.mkdir()
  compilecp=":".join([str(JSON_JAR),str(ports),str(jar)]+[d["path"]for d in deps])
  run("tests-javac",[jc["path"],"--release","8","-proc:none","-implicit:none","-sourcepath","","-encoding","UTF-8","-cp",compilecp,"-d",str(classes),*[str(x)for x in tests]])
  testcp=":".join([str(classes),str(ports),str(JSON_JAR),str(jar)]+[d["path"]for d in deps])
  for name,cls in [("app-lifecycle","org.trillionnium.hepta.local.InitialReadyHandoffRegression"),("broker-lifecycle","org.trillionnium.hepta.background.ReadyConfirmationRegression")]:
   raw=run(name,[java["path"],"-cp",testcp,cls,str(JOURNAL),str(START)]);groups[name]=json.loads(raw);assert groups[name]["pass"] is True
  result["pass"]=True;result["counts"]={k:v["checks"]for k,v in groups.items()}
  result["qualification_scope"]="Actual candidate scheduling helpers and patched Work custody wrappers; original Android currentness/I/O are explicit HOST ports. Independent full-bytecode inverse verifies untouched production guards."
 except Exception as e:result["error"]=repr(e)
 saved=save(out/"RESULT.json",result);print(json.dumps({"result":saved,"pass":result["pass"],"counts":result.get("counts"),"error":result.get("error")}))
 if not result["pass"]:raise SystemExit(1)
if __name__=="__main__":main()
