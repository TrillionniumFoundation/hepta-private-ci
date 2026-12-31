#!/usr/bin/env python3
"""Actual final-JAR diagnostics qualification. Explicit synthetic proc fixtures."""
import argparse,hashlib,json,pathlib,subprocess,time
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229");P=R/"ctrip021-candidate-r1";BASE=R/"combined020-r1/build-r1/combined-app.jar"
JSON_JAR=R/"app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar"
EX=["--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED","--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
def ref(p):
 p=pathlib.Path(p);b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def save(p,v):
 with pathlib.Path(p).open("x")as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write("\n")
 return ref(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--jar",required=True);ap.add_argument("--jar-sha256",required=True);ap.add_argument("--out",required=True);a=ap.parse_args()
 out=pathlib.Path(a.out);out.mkdir();jar=pathlib.Path(a.jar);assert ref(jar)["sha256"]==a.jar_sha256
 assert ref(BASE)["sha256"]=="e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731"
 i=R/"app-candidate013/inputs-r1.json";assert ref(i)["sha256"]=="a535161caed55d7414bb5c82b0d7e30664e3047087a0e363e4f6ce06f2d9092c"
 cfg=json.loads(i.read_bytes());java=cfg["pins"]["java"];jc=cfg["pins"]["javac"];deps=[cfg["pins"]["android_jar"]]+cfg["dependencies"]
 for d in [java,jc]+deps:assert ref(d["path"])["sha256"]==d["sha256"]
 tools=[P/"tools-r3/VerifyInitialReadyPreservation.java",P/"diagnostic-tools-r1/PatchRecoveryIdentityDiagnostic.java",P/"diagnostic-tools-r1/VerifyRecoveryIdentityDiagnostic.java"]
 test=P/"diagnostic-tests-r1/org/trillionnium/hepta/background/RecoveryIdentityDiagnosticRegression.java"
 originals={}
 for name,expected in {"completed-broker-origin.json":"d7b1660f4dbc629f9ef118e14a18f5add48f7f4ff174cc9312d46d9366056480","checker-output.txt":"238ebeb38383637a8f435eee198d3035bf0a70759033e03189eed73fa670baa6","RESULT.json":"3ab2fbe15d4d42497c61b294ab6605704e85d4827a6d27f2c56ffe4502b0e499"}.items():
  path=R/"ctrip020-a1-auto-recovery-originals-r1"/name;originals[name]=ref(path);assert originals[name]["sha256"]==expected
 old=json.loads((R/"ctrip020-a1-auto-recovery-originals-r1/checker-output.txt").read_bytes())
 assert old["error"]=="RECOVERY_PROC_IDENTITY_CHANGED" and old["cleanup_known"]is False and "process_census_diagnostic"not in old
 save(out/"INPUTS.json",{"actual_final_jar":ref(jar),"base":ref(BASE),"compiler":jc,"java":java,"dependencies":deps,"aosp_json":ref(JSON_JAR),"test":ref(test),"tools":[ref(x)for x in tools],"real020_originals":originals,"runner":ref(__file__)})
 calls=[];groups={}
 def run(name,argv):
  ar=save(out/(name+".ARGV.json"),argv);started=time.monotonic();v=subprocess.run(argv,capture_output=True,timeout=120)
  for n,b in [("stdout",v.stdout),("stderr",v.stderr)]:
   with(out/(name+"."+n)).open("xb")as f:f.write(b)
  row={"name":name,"argv":ar,"exit_code":v.returncode,"seconds":time.monotonic()-started,"stdout":ref(out/(name+".stdout")),"stderr":ref(out/(name+".stderr"))};calls.append(row);save(out/(name+".RESULT.json"),row)
  if v.returncode:raise RuntimeError(name+": "+v.stderr.decode(errors="replace")[-8000:]+v.stdout.decode(errors="replace")[-1000:])
  return v.stdout.decode()
 result={"schema":"hepta021.identity-diagnostic-actual-jar-qualification.v1","pass":False,"actual_final_jar":ref(jar),"base":ref(BASE),"inputs":ref(out/"INPUTS.json"),"groups":groups,"calls":calls,
  "phone_operations":0,"new_retries":0,"real020_specific_conflict_phase_known":False,"original020_failure_rewritten":False}
 try:
  cp=":".join([str(JSON_JAR),str(jar)]+[d["path"]for d in deps]);tc=out/"toolclasses";tc.mkdir()
  run("tools-javac",[jc["path"],"-encoding","UTF-8",*EX,"-cp",cp,"-d",str(tc),*[str(x)for x in tools]])
  groups["guard-preservation"]=json.loads(run("guard-preservation",[java["path"],*EX,"-cp",str(tc)+":"+cp,"VerifyRecoveryIdentityDiagnostic",str(BASE),str(jar)]))
  assert groups["guard-preservation"]["pass"]is True
  cc=out/"testclasses";cc.mkdir()
  run("tests-javac",[jc["path"],"--release","8","-proc:none","-implicit:none","-sourcepath","","-encoding","UTF-8","-cp",cp,"-d",str(cc),str(test)])
  groups["actual-census"]=json.loads(run("actual-census",[java["path"],"-cp",str(cc)+":"+cp,"org.trillionnium.hepta.background.RecoveryIdentityDiagnosticRegression"]))
  assert groups["actual-census"]["pass"]is True
  result["pass"]=True;result["counts"]={n:r["checks"]for n,r in groups.items()}
 except Exception as e:result["error"]=repr(e)
 p=save(out/"RESULT.json",result);print(json.dumps({"result":p,"pass":result["pass"],"counts":result.get("counts"),"error":result.get("error")}))
 if not result["pass"]:raise SystemExit(1)
if __name__=="__main__":main()
