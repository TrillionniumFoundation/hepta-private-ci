"""Run one exact just-test command and preserve bounded original byte streams."""
import argparse,json,os,selectors,signal,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from retention import LOG_CAP,META_CAP,exact,pin,read,reserved_json,write_all,resource_state
from completion_supervisor import FirstError
START=time.monotonic()
END=START+240
class ChildDeadline(BaseException):pass
def deadline(signum=None,frame=None):
 if signum is not None or time.monotonic()>=END:raise ChildDeadline("COMPILE_AND_EIGHT_TESTS_240_SECONDS")
ap=argparse.ArgumentParser();ap.add_argument("--run",required=True);ap.add_argument("--run-sha256",required=True);a=ap.parse_args()
raw=read(a.run,META_CAP)
if pin(raw)["sha256"]!=a.run_sha256:raise ValueError("RUN_PIN")
run=json.loads(raw)
if run["schema"]!="hepta.anytime8.finite-run.v1":raise ValueError("RUN_SCHEMA")
root=Path(run["actual_root"])
failure=FirstError();proc=None;fds={};selector=selectors.DefaultSelector()
counts={"stdout":0,"stderr":0};seen={"stdout":0,"stderr":0}
receipt={"schema":"hepta.anytime8.child-receipt.v1","passed":False,
         "command_spawn_attempts":0,"process_created":None,"pid":None,
         "returncode":None,"streams_truncated":False,"scope":"ONLY_FROZEN_EIGHT"}
signal.signal(signal.SIGALRM,deadline)
signal.setitimer(signal.ITIMER_REAL,max(0.001,END-time.monotonic()))
try:
 for label in counts:
  path=root/(label+".log")
  fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW)
  fds[label]=fd
  if os.fstat(fd).st_size!=LOG_CAP:raise ValueError("LOG_RESERVATION")
 before=resource_state()
 if before["rlimit_as"]!=[16*1024**3,16*1024**3]:raise ValueError("AS_LIMIT")
 for name,value in run["environment"].items():os.environ[name]=value
 os.chdir(run["repo"])
 deadline();receipt["command_spawn_attempts"]=1
 proc=subprocess.Popen(run["test_argv"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                       stdin=subprocess.DEVNULL,close_fds=True)
 receipt.update({"process_created":True,"pid":proc.pid})
 for label,stream in (("stdout",proc.stdout),("stderr",proc.stderr)):
  os.set_blocking(stream.fileno(),False);selector.register(stream,selectors.EVENT_READ,label)
 while selector.get_map():
  deadline()
  for key,_ in selector.select(min(0.1,max(0.001,END-time.monotonic()))):
   chunk=os.read(key.fileobj.fileno(),65536)
   if not chunk:
    selector.unregister(key.fileobj);key.fileobj.close();continue
   label=key.data;seen[label]+=len(chunk)
   remaining=LOG_CAP-counts[label]
   if remaining:
    part=chunk[:remaining];write_all(fds[label],part,counts[label]);counts[label]+=len(part)
   if len(chunk)>remaining:
    receipt["streams_truncated"]=True;raise ValueError("FOUR_MIB_STREAM_CAP")
 receipt["returncode"]=proc.wait(timeout=max(0.001,END-time.monotonic()))
 deadline()
 if receipt["returncode"]!=0:raise RuntimeError("JUST_TEST_NONZERO")
 receipt["passed"]=True
except BaseException as error:failure.remember("command",error)
finally:
 if proc is not None and proc.poll() is None:
  try:
   proc.terminate()
   try:proc.wait(timeout=3)
   except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=3)
  except BaseException as error:failure.remember("leader_cleanup",error)
 if proc is not None:receipt["returncode"]=proc.returncode
 for key in list(selector.get_map().values()):
  try:selector.unregister(key.fileobj);key.fileobj.close()
  except BaseException as error:failure.remember("pipe_close",error)
 try:selector.close()
 except BaseException as error:failure.remember("selector_close",error)
 for label,fd in fds.items():
  try:os.ftruncate(fd,counts[label]);os.fsync(fd)
  except BaseException as error:failure.remember("stream_finalize:"+label,error)
  finally:
   try:os.close(fd)
   except BaseException as error:failure.remember("stream_close:"+label,error)
try:receipt["resource_after"]=resource_state()
except BaseException as error:failure.remember("resource_after",error)
signal.setitimer(signal.ITIMER_REAL,0)
try:deadline()
except BaseException as error:failure.remember("final_deadline",error)
receipt.update({"passed":failure.primary is None and receipt["passed"],
                "streams":{n:{"stored_bytes":counts[n],"seen_bytes":seen[n]} for n in counts},
                "elapsed_seconds":time.monotonic()-START,"primary_error":failure.record()})
try:
 receipt_pin=reserved_json(root/"CHILD_RECEIPT_V1.json",receipt)
except BaseException as error:failure.remember("child_receipt",error)
finally:signal.setitimer(signal.ITIMER_REAL,0)
if failure.primary is not None:raise failure.primary.with_traceback(failure.tb)
deadline()
print(json.dumps({"child_passed":True,"receipt":receipt_pin,"returncode":receipt["returncode"],
                  "stdout_bytes":counts["stdout"],"stderr_bytes":counts["stderr"]}),flush=True)
deadline()
