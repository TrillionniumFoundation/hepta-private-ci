#!/usr/bin/env python3
import argparse,hashlib,json,os,pathlib,struct,subprocess,traceback
D=pathlib.Path("/tmp/hepta-leased-qnn-precision-r5-e20-20261231-r1")
P=D/"numeric-probe-r1"
R=pathlib.Path("/home/qq/hepta-razr-final-e20-20261229")
T=R/"npu-toolchain-r2/android-toolchain/android-ndk-r26c/toolchains/llvm/prebuilt/linux-x86_64"
INC=R/"npu-notes-r1/qairt-2.37-subset/include/QNN"
def pin(p,sha=None):
 b=pathlib.Path(p).read_bytes();h=hashlib.sha256(b).hexdigest()
 if sha:assert h==sha,str(p)
 return {"path":str(p),"bytes":len(b),"sha256":h}
def put(p,b):
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--out",type=pathlib.Path,required=True);a=ap.parse_args();O=a.out
 assert O.parent==P;O.mkdir(exist_ok=False)
 r={"schema":"hepta.leased-qnn.numeric-probe-build.v1","passed":False,"phone_operations":0,"qnn_runtime_calls":0,"commands":[],"inputs":[]}
 def run(name,argv,env=None):
  argv=list(map(str,argv));put(O/(name+".ARGV.json"),(json.dumps(argv,indent=2)+"\n").encode())
  q=subprocess.run(argv,capture_output=True,env=env,timeout=180)
  put(O/(name+".stdout"),q.stdout);put(O/(name+".stderr"),q.stderr);r["commands"].append({"name":name,"returncode":q.returncode})
  if q.returncode:raise RuntimeError(name+": "+q.stderr.decode(errors="replace")[-8000:])
  return q
 try:
  r["r5_build"]=pin(D/"build-r1/RESULT.json","4d798b2892ea175668e1d224ac1b4bc8639a62e69da901e1d702aa6d39cc078e")
  base=json.loads((D/"build-r1/RESULT.json").read_text());assert base["passed"]
  for item in base["inputs"]:r["inputs"].append(pin(item["path"],item["sha256"]))
  for f in sorted((P/"source-r2").glob("*")):r["inputs"].append(pin(f))
  r["reference"]=pin(P/"reference-r1/RESULT.json")
  r["sdk_inventory"]=pin(P/"sdk-inventory-r1/RESULT.json","8c10186d3ff3464f50551f281abc42eeddf9bc78321bf3232a457f5120a36e94")
  for f in ["crtbegin_dynamic.o","crtend_android.o"]:r["inputs"].append(pin(T/"sysroot/usr/lib/aarch64-linux-android/31"/f))
  src=[P/"source-r2/probe_integrity.c",P/"source-r2/probe_runtime.c",P/"source-r2/probe_reference.c",P/"source-r2/leased_qnn_numeric_probe.c"]
  src += [D/"source-r5"/n for n in ["lsq_model.c","lsq_qnn_bank.c","lsq_precision.c","lsq_output_guard.c"]]
  src += [pathlib.Path("/tmp/hepta-leased-qnn-20261231-r1/parameters-r1/lsq_parameters.c")]
  common=["-std=c11","-O2","-Wall","-Wextra","-Werror","-Wno-misleading-indentation","-fno-short-enums","-ffp-contract=off","-fno-fast-math","-fPIE","-pie","-I"+str(INC),"-I"+str(D/"source-r5"),"-I"+str(P/"source-r2")]
  host=O/"leased_qnn_numeric_probe_host"
  run("host",["/usr/bin/cc",*common,*src,"-pthread","-lm","-ldl","-Wl,--no-undefined","-o",host])
  env=dict(os.environ);env["LD_LIBRARY_PATH"]=str(T/"lib")+":"+str(T/"lib64");env["TMPDIR"]=str(O)
  android=O/"leased_qnn_numeric_probe"
  run("android",[T/"bin/clang","--target=aarch64-linux-android31","--sysroot="+str(T/"sysroot"),*common,*src,"-lm","-ldl","-Wl,-z,max-page-size=16384","-Wl,-z,relro,-z,now","-Wl,--no-undefined","-o",android],env)
  b=android.read_bytes();assert b[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<HH",b,16)==(3,183)
  pos=struct.unpack_from("<Q",b,32)[0];size,count=struct.unpack_from("<HH",b,54)
  ph=[struct.unpack_from("<IIQQQQQQ",b,pos+i*size) for i in range(count)]
  loads=[x[7] for x in ph if x[0]==1];assert loads and min(loads)>=16384
  interp=[b[x[2]:x[2]+x[5]].rstrip(b"\0") for x in ph if x[0]==3];assert interp==[b"/system/bin/linker64"],interp
  q=run("android-symbols",["/usr/bin/readelf","--dyn-syms","-W",android])
  assert b"JNI_OnLoad" not in q.stdout
  r.update(passed=True,host=pin(host),android=pin(android),load_alignment=loads,interpreter="/system/bin/linker64",sdk_runtime_files_copied=0,actual_htp_executed=False,ordinary_app_admission=False)
 except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
 ref=put(O/"RESULT.json",(json.dumps(r,indent=2)+"\n").encode());print(json.dumps({"result":ref,"passed":r["passed"],"error":r.get("error")}))
 return 0 if r["passed"] else 1
if __name__=="__main__":raise SystemExit(main())
