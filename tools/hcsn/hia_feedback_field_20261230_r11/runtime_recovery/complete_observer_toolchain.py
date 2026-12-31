"""Complete fixed source preparation using the official pinned nextest archive."""
import hashlib,io,json,os,resource,signal,subprocess,tarfile,time
from pathlib import Path
BASE=Path.home()/"work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
SOURCE_SHA="eaf45dd8dc21f0277a4a38c2da1924c83618e25c95926003e2767ad4a808eb9e"
ARCHIVE_SHA="38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311"
def identity(path):
 b=path.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest())
def main():
 began=time.monotonic();deadline=began+270
 raw=(BASE/"RAW6_PREPARATION.json").read_bytes()
 if hashlib.sha256(raw).hexdigest()!=SOURCE_SHA:raise ValueError("Original fixed preparation")
 old=json.loads(raw)
 if old["accepted"] or len(old["failures"])!=1 or old["failures"][0]["type"]!="TimeoutError":
  raise ValueError("Exact preceding tool-download failure")
 if any(x.get("reaped") is not True for x in old["steps"]):raise ValueError("Owned prior children")
 if [x["name"] for x in old["steps"]][-2:]!=["format","format_check"]:raise ValueError("Completed formatting gates")
 root=BASE/"toolchain_completion_v1";root.mkdir(exist_ok=False)
 r=dict(schema="hepta.hcsn.observer.source-completion.v1",accepted=False,runtime_ref=old["runtime_ref"],
  prior_source_job="1a2ccec21a7-13a23-50bb",prior_source_receipt_sha256=SOURCE_SHA,prior_source_accepted=False,
  prior_source_failures=old["failures"],files=old["files"],formatted=old["formatted"],
  steps=[],failures=[],source_reformat_calls=0,compile_calls=0,test_calls=0,scientific_calls=0,
  original_hia_replays=0,deployments=0,limits=dict(wall_seconds=270,external_seconds=300,memory_max_bytes=536870912,cpu_quota_percent=100),
  repository_path="raw6_snapshot",nextest_path="toolchain_completion_v1/bin/cargo-nextest")
 def save():
  p=root/"COMPLETE.tmp";p.write_text(json.dumps(r,indent=2)+"\n");os.replace(p,root/"COMPLETE.json")
 def source_check():
  values={}
  for row in old["files"]:
   p=row["path"];actual=identity(BASE/"raw6_snapshot"/p)
   if p in old["formatted"]:
    if actual!=old["formatted"][p]:raise ValueError("Formatted source changed: "+p)
   elif actual["git_blob"]!=row["git_blob"]:raise ValueError("Source changed: "+p)
   values[p]=actual
  for p,expected in old["formatted"].items():
   actual=identity(BASE/"raw6_snapshot"/p)
   if actual!=expected:raise ValueError("Added source changed: "+p)
   values[p]=actual
  return dict(files=len(values),sha256=hashlib.sha256(json.dumps(values,sort_keys=True,separators=(",",":")).encode()).hexdigest())
 def stop(signum,frame):raise TimeoutError("Source completion supervisor signal")
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 def command(name,args,seconds):
  row=dict(name=name,args=args,popen_attempted=False,popen_returned=False,reaped=None,cleanup_errors=[]);r["steps"].append(row);save()
  child=None;error=None;started=time.monotonic()
  try:
   with (root/(name+".stdout")).open("xb") as out,(root/(name+".stderr")).open("xb") as err:
    row["popen_attempted"]=True;save()
    child=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
    row.update(popen_returned=True,pid=child.pid);save()
    row["returncode"]=child.wait(timeout=min(seconds,max(0.01,deadline-time.monotonic())))
  except BaseException as exc:
   error=exc;row["error"]=dict(type=type(exc).__name__,message=str(exc))
  finally:
   if child is not None:
    if child.poll() is None:
     for signum in (signal.SIGTERM,signal.SIGKILL):
      try:os.killpg(child.pid,signum)
      except ProcessLookupError:pass
      except BaseException as exc:row["cleanup_errors"].append(str(exc))
      try:child.wait(timeout=3)
      except BaseException as exc:row["cleanup_errors"].append(str(exc))
      if child.returncode is not None:break
    row.update(reaped=child.returncode is not None,actual_exit_code=child.returncode)
   row["elapsed_seconds"]=time.monotonic()-started
   for stream in ("stdout","stderr"):
    p=root/(name+"."+stream)
    if p.is_file():row[stream]=identity(p)
   save()
  if error is not None:raise error
  if row.get("returncode")!=0 or row["reaped"] is not True or row["cleanup_errors"]:raise RuntimeError(name+" failed")
  return (root/(name+".stdout")).read_bytes()
 save()
 try:
  r["source_before"]=source_check();save()
  archive=root/"nextest.tar.gz"
  url="https://github.com/nextest-rs/nextest/releases/download/cargo-nextest-0.9.137/cargo-nextest-0.9.137-x86_64-unknown-linux-gnu.tar.gz"
  command("download",["/usr/bin/curl","--http1.1","--fail","--location","--silent","--show-error","--proto","=https","--connect-timeout","15","--max-time","240","--max-filesize","11729134","--output",str(archive),"--write-out","%{http_code} %{size_download}\n",url],245)
  r["archive"]=identity(archive);save()
  if r["archive"]["bytes"]!=11729134 or r["archive"]["sha256"]!=ARCHIVE_SHA:raise ValueError("Official archive identity")
  with tarfile.open(archive,mode="r:gz") as tf:
   members=[m for m in tf.getmembers() if m.isfile() and m.name.rsplit("/",1)[-1]=="cargo-nextest"]
   if len(members)!=1 or members[0].size>67108864:raise ValueError("Unique bounded binary")
   data=tf.extractfile(members[0]).read()
  directory=root/"bin";directory.mkdir();binary=directory/"cargo-nextest";binary.write_bytes(data);binary.chmod(0o700)
  r["nextest_binary"]=identity(binary);save()
  version=command("nextest_version",[str(binary),"--version"],15).decode()
  if not version.startswith("cargo-nextest 0.9.137"):raise ValueError("Exact tool version")
  r["source_after"]=source_check()
  if r["source_before"]!=r["source_after"]:raise ValueError("Source identity changed")
  if time.monotonic()>=deadline:raise TimeoutError("Completion fixed wall budget")
  r["accepted"]=True
 except BaseException as exc:r["failures"].append(dict(type=type(exc).__name__,message=str(exc)))
 finally:
  archive=root/"nextest.tar.gz"
  if archive.is_file():r["retained_archive"]=identity(archive)
  r["elapsed_seconds"]=time.monotonic()-began;save()
  summary={k:v for k,v in r.items() if k not in ("files",)}
  summary["complete_receipt"]=identity(root/"COMPLETE.json")
  (root/"SUMMARY.json").write_text(json.dumps(summary,indent=2)+"\n");print(json.dumps(summary),flush=True)
 return 0 if r["accepted"] else 1
if __name__=="__main__":raise SystemExit(main())
