#!/usr/bin/env python3
"""Create-only combined scheduling plus failure-diagnostic overlay; HOST only."""
import argparse,hashlib,json,pathlib,subprocess,zipfile,time
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229");P=R/"ctrip021-candidate-r1"
BASE=R/"combined020-r1/build-r1/combined-app.jar";BSHA="e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731"
PARENT=P/"build-initial-ready-r2/candidate-app.jar";PSHA="105b770ed7707433ec30d34232b8facd5243d5790375dd8a0a96134f2fa6d29b"
EX=["--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED","--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 p=pathlib.Path(p);b=p.read_bytes();return {"path":str(p),"bytes":len(b),"sha256":sha(b)}
def save(p,o):
 with pathlib.Path(p).open("x")as f:json.dump(o,f,ensure_ascii=False,indent=2);f.write("\n")
 return ref(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--out",required=True);a=ap.parse_args();out=pathlib.Path(a.out);out.mkdir()
 assert ref(BASE)["sha256"]==BSHA and ref(PARENT)["sha256"]==PSHA
 cfg=json.loads((R/"app-candidate013/inputs-r1.json").read_bytes());java=cfg["pins"]["java"];jc=cfg["pins"]["javac"];deps=[cfg["pins"]["android_jar"]]+cfg["dependencies"]
 for d in [java,jc]+deps:assert ref(d["path"])["sha256"]==d["sha256"]
 source=P/"diagnostic-source-r1/src/org/trillionnium/hepta/background/ProfileRecoveryIdentityConflict.java";tool=P/"diagnostic-tools-r1/PatchRecoveryIdentityDiagnostic.java"
 save(out/"INPUTS.json",{"base":ref(BASE),"parent":ref(PARENT),"compiler":jc,"java":java,"deps":deps,"source":ref(source),"transform":ref(tool),"phone_operations":0})
 calls=[]
 def run(name,argv):
  arg=save(out/(name+".ARGV.json"),argv);start=time.monotonic();p=subprocess.run(argv,capture_output=True,timeout=120)
  for n,b in [("stdout",p.stdout),("stderr",p.stderr)]:
   with (out/(name+"."+n)).open("xb")as f:f.write(b)
  row={"name":name,"argv":arg,"exit_code":p.returncode,"seconds":time.monotonic()-start,"stdout":ref(out/(name+".stdout")),"stderr":ref(out/(name+".stderr"))};calls.append(row);save(out/(name+".RESULT.json"),row)
  if p.returncode:raise RuntimeError(name+": "+p.stderr.decode(errors="replace")[-8000:]+p.stdout.decode(errors="replace")[-2000:])
 result={"schema":"hepta021.ready-handoff-and-identity-diagnostic-build.v1","pass":False,"base":ref(BASE),"parent":ref(PARENT),"input_manifest":ref(out/"INPUTS.json"),"calls":calls,"phone_operations":0,"behavior_qualified":False}
 try:
  cp=":".join([str(PARENT)]+[d["path"]for d in deps]);tc=out/"toolclasses";tc.mkdir()
  run("tool-javac",[jc["path"],"-encoding","UTF-8",*EX,"-cp",cp,"-d",str(tc),str(tool)])
  patched=out/"patched-classes";run("transform",[java["path"],*EX,"-cp",str(tc)+":"+cp,"PatchRecoveryIdentityDiagnostic",str(PARENT),str(patched)])
  cc=out/"classes";cc.mkdir();run("helper-javac",[jc["path"],"--release","8","-proc:none","-implicit:none","-sourcepath","","-encoding","UTF-8","-cp",cp,"-d",str(cc),str(source)])
  with zipfile.ZipFile(PARENT)as z:entries={n:z.read(n)for n in z.namelist()}
  with zipfile.ZipFile(BASE)as z:old={n:z.read(n)for n in z.namelist()}
  delta={p.relative_to(patched).as_posix():p.read_bytes()for p in patched.rglob("*.class")};new={p.relative_to(cc).as_posix():p.read_bytes()for p in cc.rglob("*.class")}
  assert len(delta)==2 and len(new)==1 and not(set(new)&set(entries));entries.update(delta);entries.update(new)
  final=out/"combined-app.jar"
  with zipfile.ZipFile(final,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9)as z:
   for n,b in sorted(entries.items()):
    e=zipfile.ZipInfo(n,(1980,1,1,0,0,0));e.compress_type=zipfile.ZIP_DEFLATED;e.external_attr=0o100644<<16;z.writestr(e,b)
  changed={n:{"before_sha256":sha(old[n])if n in old else None,"after_sha256":sha(b),"bytes":len(b)}for n,b in entries.items()if old.get(n)!=b}
  assert len(changed)==9 and set(old)<=set(entries)
  result.update({"pass":True,"actual_final_jar":ref(final),"class_delta":changed,"unchanged_class_count":sum(n.endswith(".class")and old.get(n)==b for n,b in entries.items())})
 except Exception as e:result["error"]=repr(e)
 p=save(out/"RESULT.json",result);print(json.dumps({"result":p,"pass":result["pass"],"actual_final_jar":result.get("actual_final_jar"),"error":result.get("error")}))
 if not result["pass"]:raise SystemExit(1)
if __name__=="__main__":main()
