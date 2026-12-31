#!/usr/bin/env python3
"""Recompile the exact final probe from durable source paths and demand identical binaries."""
import argparse,hashlib,json,os,pathlib,subprocess,traceback
ROOT=pathlib.Path(__file__).resolve().parents[1]
OLD="/tmp/hepta-leased-qnn-precision-r5-e20-20261231-r1"
OLD_PARAMETERS="/tmp/hepta-leased-qnn-20261231-r1/parameters-r1"
def pin(p):
 b=pathlib.Path(p).read_bytes();return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(p,b):
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--out",type=pathlib.Path,required=True);a=ap.parse_args();O=a.out;assert O.parent==ROOT;O.mkdir(mode=0o700,exist_ok=False)
 r={"schema":"hepta.leased-qnn.durable-rebuild.v1","passed":False,"phone_operations":0,"qnn_runtime_calls":0,"commands":[]}
 try:
  base=ROOT/"numeric-probe-r1/build-r2";expected=json.loads((base/"RESULT.json").read_text())
  for item in expected["inputs"]:
   source=item["path"]
   mapped=source.replace(OLD_PARAMETERS,str(ROOT/"parameters-r1")).replace(OLD,str(ROOT))
   actual=pin(mapped);assert actual["sha256"]==item["sha256"] and actual["bytes"]==item["bytes"],mapped
  for name,key,output in [("host","host","leased_qnn_numeric_probe_host"),("android","android","leased_qnn_numeric_probe")]:
   argv=json.loads((base/(name+".ARGV.json")).read_text());argv=[s.replace(OLD_PARAMETERS,str(ROOT/"parameters-r1")).replace(OLD,str(ROOT)) for s in argv]
   idx=argv.index("-o");argv[idx+1]=str(O/output);put(O/(name+".ARGV.json"),(json.dumps(argv,indent=2)+"\n").encode())
   env=dict(os.environ)
   if name=="android":
    t=pathlib.Path(argv[0]).parent.parent;env["LD_LIBRARY_PATH"]=str(t/"lib")+":"+str(t/"lib64");env["TMPDIR"]=str(O)
   q=subprocess.run(argv,capture_output=True,env=env,timeout=180);put(O/(name+".stdout"),q.stdout);put(O/(name+".stderr"),q.stderr);r["commands"].append({"name":name,"returncode":q.returncode});assert q.returncode==0,q.stderr.decode(errors="replace")
   actual=pin(O/output);assert actual["bytes"]==expected[key]["bytes"] and actual["sha256"]==expected[key]["sha256"];r[key]=actual
  r.update(passed=True,exact_final_probe_reproduced=True)
 except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
 ref=put(O/"RESULT.json",(json.dumps(r,indent=2)+"\n").encode());print(json.dumps({"result":ref,"passed":r["passed"],"error":r.get("error")}));return 0 if r["passed"] else 1
if __name__=="__main__":raise SystemExit(main())
