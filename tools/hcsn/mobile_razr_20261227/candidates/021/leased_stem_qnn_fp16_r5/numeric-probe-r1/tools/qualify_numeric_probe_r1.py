#!/usr/bin/env python3
import argparse,hashlib,json,os,pathlib,subprocess,time,traceback
D=pathlib.Path("/tmp/hepta-leased-qnn-precision-r5-e20-20261231-r1");P=D/"numeric-probe-r1";R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229")
def pin(p):
 b=pathlib.Path(p).read_bytes();return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
def main():
 a=argparse.ArgumentParser();a.add_argument("--build",type=pathlib.Path,required=True);a.add_argument("--out",type=pathlib.Path,required=True);v=a.parse_args();O=v.out
 assert O.parent==P;O.mkdir(exist_ok=False)
 r={"schema":"hepta.leased-qnn.numeric-probe-qualification.v1","passed":False,"phone_operations":0,"real_qnn_runtime_calls":0,"commands":[],"checks":[]}
 def run(name,argv,expected=0):
  argv=list(map(str,argv));put(O/(name+".ARGV.json"),(json.dumps(argv,indent=2)+"\n").encode())
  q=subprocess.run(argv,capture_output=True,timeout=120);put(O/(name+".stdout"),q.stdout);put(O/(name+".stderr"),q.stderr);r["commands"].append({"name":name,"returncode":q.returncode})
  assert q.returncode==expected,name+": "+q.stderr.decode(errors="replace")
  return q
 def check(name,value):assert value,name;r["checks"].append(name)
 try:
  build=json.loads((v.build/"RESULT.json").read_text());assert build["passed"];r["build"]=pin(v.build/"RESULT.json")
  for item in build["inputs"]:assert pin(item["path"])==item,item
  host=pathlib.Path(build["host"]["path"]);assert pin(host)==build["host"]
  test=P/"tests-r1/host_probe_contract.c";r["test_source"]=pin(test);exe=O/"host-probe-contract"
  inc=R/"npu-notes-r1/qairt-2.37-subset/include/QNN";lib=D/"build-r1/libhepta_leased_qnn_host.so"
  run("test-compile",["/usr/bin/cc","-std=c11","-O2","-Wall","-Wextra","-Werror","-Wno-misleading-indentation","-ffp-contract=off","-fno-fast-math","-I"+str(inc),"-I"+str(D/"source-r5"),"-I"+str(P/"source-r2"),test,P/"source-r2/probe_integrity.c",P/"source-r2/probe_reference.c",P/"source-r2/probe_runtime.c",lib,"-Wl,-rpath,"+str(lib.parent),"-pthread","-lm","-ldl","-o",exe])
  fixture=R/"hcsn-renewal-phone-port-r1/reference-r1/sequences-f64.bin";side=P/"reference-r1/phone-reference-f64.bin";work=O/"owned-test-files";work.mkdir()
  q=run("contract",[exe,fixture,side,work]);r["contract"]=json.loads(q.stdout);assert r["contract"]["passed"]
  for size in [0,1,55,56,63,64,65,127,128,129,4096,65536,1000000]:
   p=work/("sha-"+str(size));b=bytes((i*37+13)%256 for i in range(size));put(p,b);q=run("sha-"+str(size),[exe,"--sha",p]);check("SHA256 functional interoperability length "+str(size),q.stdout.decode().strip()==hashlib.sha256(b).hexdigest())
  nd=work/"empty-native";dd=work/"empty-dsp";nd.mkdir(mode=0o700);dd.mkdir(mode=0o700)
  default={"--profile":"FP32_IO_FP16_MATH","--native-dir":str(nd),"--dsp-dir":str(dd),"--fixture":str(fixture),"--phone-reference":str(side),"--deadline-boottime-ns":str(time.clock_gettime_ns(time.CLOCK_BOOTTIME)+30000000000),"--nonce":"0123456789abcdef0123456789abcdef","--self-sha256":pin(host)["sha256"]}
  cases=[
   ("unsupported-fp32",{"--profile":"FP32"},65,False),
   ("unsupported-legacy16",{"--profile":"16"},65,False),
   ("expired-original-deadline",{"--deadline-boottime-ns":"1"},64,False),
   ("unbounded-new-deadline",{"--deadline-boottime-ns":str(time.clock_gettime_ns(time.CLOCK_BOOTTIME)+601000000000)},64,False),
   ("invalid-nonce",{"--nonce":"abc"},64,False),
   ("invalid-sha-syntax",{"--self-sha256":"abc"},64,False),
   ("wrong-self-sha",{"--self-sha256":"a"*64},2,True),
   ("missing-reference",{"--fixture":str(work/"missing")},2,True),
   ("missing-sdk",{},2,True),
   ("missing-sdk-fp16-io",{"--profile":"FP16_IO_FP16_MATH"},2,True)]
  for name,change,expected,creates in cases:
   cfg=dict(default);cfg.update(change);out=O/("cli-"+name);cfg["--output-dir"]=str(out)
   q=run(name,[host,*[x for item in cfg.items() for x in item]],expected);check(name+" create-only output",out.exists()==creates)
   if creates:
    result=json.loads((out/"RESULT.json").read_text());check(name+" no successful computation",not result["passed"] and result["events_completed"]==0 and result["hardware_execute_receipts"]==0)
    check(name+" clean pre-bank failure",result["cleanup_known"] is True and result["business_state_committed"] is False and result["cpu_dense_fallback"] is False)
    if "missing-sdk" in name:check(name+" exact SDK pin required",result["loader_failure_stage"]=="sdk_artifact_identity")
  existing=O/"already-exists";existing.mkdir();cfg=dict(default);cfg["--output-dir"]=str(existing);argv=[host,*[x for item in cfg.items() for x in item]]
  run("existing-output",argv,73);check("existing output untouched",not list(existing.iterdir()))
  run("duplicate-key",[host,*argv[1:-2],"--nonce","0123456789abcdef0123456789abcdef"],64)
  run("extra-key",[*argv,"--extra","x"],64)
  check("source identity after tests",all(pin(item["path"])==item for item in build["inputs"]))
  r.update(passed=True,host_only=True,hardware_numerical_admission=False,python_checks=len(r["checks"]),source_scope="Actual probe source, actual immutable reference parser; explicit HOST receipt/free-handle fixtures; compiled Android ABI only",not_executed=["Android dynamic loader","QNN runtime","HTP graph finalization/execution","phone/App/HIA business"])
 except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
 ref=put(O/"RESULT.json",(json.dumps(r,indent=2)+"\n").encode());print(json.dumps({"result":ref,"passed":r["passed"],"error":r.get("error")}));return 0 if r["passed"] else 1
if __name__=="__main__":raise SystemExit(main())
