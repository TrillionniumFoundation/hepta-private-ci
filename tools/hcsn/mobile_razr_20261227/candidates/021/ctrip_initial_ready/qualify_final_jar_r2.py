#!/usr/bin/env python3
"""Compose the two actual-JAR qualification reports without changing assertions."""
import argparse,hashlib,json,pathlib,subprocess,time
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229");P=R/"ctrip021-candidate-r1"
def ref(p):
 p=pathlib.Path(p);b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def save(p,v):
 with pathlib.Path(p).open("x")as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write("\n")
 return ref(p)
def main():
 a=argparse.ArgumentParser();a.add_argument("--jar",required=True);a.add_argument("--jar-sha256",required=True);a.add_argument("--out",required=True);v=a.parse_args()
 out=pathlib.Path(v.out);out.mkdir();actual=ref(v.jar);assert actual["sha256"]==v.jar_sha256
 groups={};calls=[]
 for n,s in [("initial-ready","qualify_initial_ready_r2.py"),("identity-diagnostic","qualify_identity_diagnostic_r1.py")]:
  argv=["/usr/bin/python3","-I","-B",str(P/s),"--jar",v.jar,"--jar-sha256",v.jar_sha256,"--out",str(out/n)]
  p=subprocess.run(argv,capture_output=True,timeout=480)
  for suffix,b in [("stdout",p.stdout),("stderr",p.stderr)]:
   with(out/(n+"."+suffix)).open("xb")as f:f.write(b)
  calls.append({"name":n,"exit_code":p.returncode,"runner":ref(P/s),"stdout":ref(out/(n+".stdout")),"stderr":ref(out/(n+".stderr"))})
  report=out/n/"RESULT.json"
  if report.exists():
   result=json.loads(report.read_bytes());assert result["actual_final_jar"]==actual;groups[n]={"pass":result["pass"],"report":ref(report),"counts":result.get("counts")}
  else:groups[n]={"pass":False,"missing_report":str(report)}
 ok=all(x["exit_code"]==0 for x in calls)and all(x["pass"]is True for x in groups.values())
 result={"schema":"hepta021.ctrip-component-final-jar-qualification.v1","pass":ok,"actual_final_jar":actual,"groups":groups,"calls":calls,
  "phone_operations":0,"phone021_timing_verified":False,"old020_business_success_claimed":False,"original020_checker_phase_known":False,"new_census_retries":0}
 rr=save(out/"RESULT.json",result);print(json.dumps({"result":rr,"pass":ok,"groups":groups}))
 if not ok:raise SystemExit(1)
if __name__=="__main__":main()
