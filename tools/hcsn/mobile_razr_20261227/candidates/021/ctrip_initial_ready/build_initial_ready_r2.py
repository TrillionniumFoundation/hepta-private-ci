#!/usr/bin/env python3
import argparse,hashlib,json,pathlib,subprocess,zipfile,sys,time
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229")
P=R/"ctrip021-candidate-r1"
PARENT=R/"combined020-r1/build-r1/combined-app.jar"
PSHA="e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731"
EXPORTS=["--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
         "--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED",
         "--add-exports=java.base/jdk.internal.org.objectweb.asm.util=ALL-UNNAMED"]
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 b=pathlib.Path(p).read_bytes();return {"path":str(p),"bytes":len(b),"sha256":sha(b)}
def save(p,v):
 p=pathlib.Path(p)
 with p.open("x")as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write("\n")
 return ref(p)
def jar(p,entries):
 with zipfile.ZipFile(p,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9)as z:
  for n,b in sorted(entries.items()):
   q=zipfile.ZipInfo(n,(1980,1,1,0,0,0));q.compress_type=zipfile.ZIP_DEFLATED;q.external_attr=0o100644<<16;z.writestr(q,b)
def main():
 a=argparse.ArgumentParser();a.add_argument("--out",required=True);args=a.parse_args();out=pathlib.Path(args.out);out.mkdir()
 assert ref(PARENT)["sha256"]==PSHA
 i=R/"app-candidate013/inputs-r1.json";assert ref(i)["sha256"]=="a535161caed55d7414bb5c82b0d7e30664e3047087a0e363e4f6ce06f2d9092c"
 cfg=json.loads(i.read_bytes());jc=cfg["pins"]["javac"];java=cfg["pins"]["java"];deps=[cfg["pins"]["android_jar"]]+cfg["dependencies"]
 for d in [jc,java]+deps:assert ref(d["path"])["sha256"]==d["sha256"]
 sources=[P/"source-r2/src/org/trillionnium/hepta/local/GeneralAppInitialReadyHandoff.java",P/"source-r2/src/org/trillionnium/hepta/background/GeneralAppReadyConfirmation.java"]
 tool=P/"tools-r2/PatchInitialReadyHandoff.java"
 inputs={"parent":ref(PARENT),"compiler":jc,"java":java,"dependencies":deps,"sources":[ref(p)for p in sources],"transform":ref(tool),"phone_operations":0}
 save(out/"INPUTS.json",inputs)
 calls=[]
 def run(name,argv,timeout=120):
  ap=save(out/(name+".ARGV.json"),argv);start=time.monotonic();p=subprocess.run(argv,capture_output=True,timeout=timeout)
  for suffix,b in [("stdout",p.stdout),("stderr",p.stderr)]:
   with (out/(name+"."+suffix)).open("xb")as f:f.write(b)
  record={"name":name,"argv":ap,"exit_code":p.returncode,"seconds":time.monotonic()-start,
          "stdout":ref(out/(name+".stdout")),"stderr":ref(out/(name+".stderr"))}
  calls.append(record);save(out/(name+".RESULT.json"),record)
  if p.returncode:raise RuntimeError(name+" failed: "+p.stderr.decode(errors="replace")[-6000:]+p.stdout.decode(errors="replace")[-1000:])
  return p
 try:
  tc=out/"toolclasses";tc.mkdir();cp=":".join([str(PARENT)]+[d["path"]for d in deps])
  run("transform-javac",[jc["path"],"-encoding","UTF-8",*EXPORTS,"-cp",cp,"-d",str(tc),str(tool)])
  patched=out/"patched-classes"
  run("transform",[java["path"],*EXPORTS,"-cp",str(tc)+":"+cp,"PatchInitialReadyHandoff",str(PARENT),str(patched)])
  with zipfile.ZipFile(PARENT)as z:base={n:z.read(n)for n in z.namelist()}
  transformed={p.relative_to(patched).as_posix():p.read_bytes()for p in patched.rglob("*.class")}
  assert len(transformed)==4
  bridge=out/"bridge.jar";jar(bridge,{**base,**transformed})
  classes=out/"classes";classes.mkdir()
  run("production-javac",[jc["path"],"--release","8","-proc:none","-implicit:none","-sourcepath","","-encoding","UTF-8",
        "-cp",":".join([str(bridge)]+[d["path"]for d in deps]),"-d",str(classes),*[str(p)for p in sources]])
  compiled={p.relative_to(classes).as_posix():p.read_bytes()for p in classes.rglob("*.class")}
  assert len(compiled)==2 and not(set(compiled)&set(base))
  complete={**base,**transformed,**compiled};final=out/"candidate-app.jar";jar(final,complete)
  delta={n:{"before_sha256":sha(base[n]) if n in base else None,"after_sha256":sha(b),"bytes":len(b)}
         for n,b in complete.items()if base.get(n)!=b}
  assert len(delta)==6 and all(not n.endswith(".class")or n in transformed or n in compiled or base[n]==b for n,b in complete.items())
  result={"schema":"hepta021.initial-ready-candidate-build.v1","pass":True,"parent":ref(PARENT),"candidate":ref(final),
          "class_delta":delta,"unchanged_class_count":sum(n.endswith(".class")and base.get(n)==b for n,b in complete.items()),
          "parent_entry_count":len(base),"candidate_entry_count":len(complete),"input_manifest":ref(out/"INPUTS.json"),
          "actual_host_calls":calls,"behavior_qualified":False,"strict_abi_qualified":False,"phone_operations":0,
          "no_deadline_extension":True,"source_reconstruction":False}
  save(out/"RESULT.json",result);print(json.dumps({"result":ref(out/"RESULT.json"),"pass":True,"candidate":ref(final),"class_delta":delta}))
 except Exception as e:
  result={"schema":"hepta021.initial-ready-candidate-build.v1","pass":False,"error":repr(e),"parent":ref(PARENT),
          "input_manifest":ref(out/"INPUTS.json"),"actual_host_calls":calls,"phone_operations":0}
  save(out/"RESULT.json",result);print(json.dumps({"result":ref(out/"RESULT.json"),"pass":False,"error":repr(e)}));raise
if __name__=="__main__":main()
