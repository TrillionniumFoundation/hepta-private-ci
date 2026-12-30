"""Bound one unchanged scientific stage and preserve its receipt."""
import hashlib,json,os,pathlib,resource,subprocess,sys,time
q=json.load(sys.stdin)
root=pathlib.Path(q["receipt_root"]);root.mkdir(parents=True,exist_ok=True)
receipt=root/(q["stage"]+"_OPERATOR_RECEIPT.json")
assert not receipt.exists()
assert hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()==q["operator_sha256"]
record={"schema":"hepta.head_margin.operator_stage.v1","stage":q["stage"],"timeout_seconds":120,"identity":q["identity"],"returncode":None,"timed_out":False}
def save():receipt.write_text(json.dumps(record,indent=2)+"\n")
save()
bootstrap="import sys,runpy;sys.path.insert(0,"+repr(q["dependencies"])+");sys.path.insert(0,"+repr(q["source_root"])+");entry=sys.argv.pop(1);sys.argv[0]=entry;runpy.run_path(entry,run_name='__main__')"
t=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
stdout=root/(q["stage"]+".stdout.log");stderr=root/(q["stage"]+".stderr.log")
try:
 with stdout.open("xb") as out,stderr.open("xb") as err:
  p=subprocess.run([sys.executable,"-I","-B","-c",bootstrap,q["entry"]]+q["args"],stdin=subprocess.DEVNULL,stdout=out,stderr=err,cwd=q["source_root"],timeout=120,check=False)
  record["returncode"]=p.returncode
except subprocess.TimeoutExpired:record["timed_out"]=True
except BaseException as error:record["error"]={"type":type(error).__name__,"message":str(error)}
finally:
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 record["cost"]={"wall_seconds_including_import":time.perf_counter()-t,"cpu_user_seconds":after.ru_utime-before.ru_utime,"cpu_system_seconds":after.ru_stime-before.ru_stime,"peak_rss_kib":after.ru_maxrss}
 record["logs"]=[{"name":p.name,"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in (stdout,stderr) if p.is_file()]
 record["thread_environment"]={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}
 save();receipt.chmod(0o600)
 print(json.dumps({"stage":q["stage"],"returncode":record["returncode"],"timed_out":record["timed_out"],"cost":record["cost"],"receipt_sha256":hashlib.sha256(receipt.read_bytes()).hexdigest(),"child_stdout":stdout.read_text() if stdout.exists() else ""}),flush=True)
raise SystemExit(0 if record["returncode"]==0 and not record["timed_out"] else 1)
