"""Owned process group, bounded timeout escalation, actual wait4 child usage."""
import os, resource, signal, time, traceback
from durability import sync_directory
def launch(argv,env,cwd,limits,stdout_path,stderr_path):
 start=time.monotonic();pid=None;status=None;usage=None;reaped=False;timed_out=False
 term_sent=False;kill_sent=False;error=None;signal_events=[]
 def signal_owned(sig):
  nonlocal term_sent,kill_sent
  if pid is None or reaped:return
  try:os.killpg(pid,sig);signal_events.append({"signal":sig,"target":"owned_group","sent":True})
  except ProcessLookupError:
   try:os.kill(pid,sig);signal_events.append({"signal":sig,"target":"owned_child","sent":True})
   except ProcessLookupError:signal_events.append({"signal":sig,"target":"owned_child","sent":False})
  if sig==signal.SIGTERM:term_sent=True
  if sig==signal.SIGKILL:kill_sent=True
 def poll_until(deadline):
  nonlocal status,usage,reaped
  while time.monotonic()<deadline:
   got,st,ru=os.wait4(pid,os.WNOHANG)
   if got==pid:status,usage,reaped=st,ru,True;return
   time.sleep(min(0.05,max(0,deadline-time.monotonic())))
  got,st,ru=os.wait4(pid,os.WNOHANG)
  if got==pid:status,usage,reaped=st,ru,True
 try:
  with open(stdout_path,"xb") as out,open(stderr_path,"xb") as err:
   os.fsync(out.fileno());os.fsync(err.fileno());sync_directory(os.path.dirname(stdout_path))
   pid=os.fork()
   if pid==0:
    try:
     os.setsid();os.dup2(out.fileno(),1);os.dup2(err.fileno(),2);os.chdir(cwd)
     os.sched_setaffinity(0,set(limits["CPU_affinity"]));os.setpriority(os.PRIO_PROCESS,0,15)
     resource.setrlimit(resource.RLIMIT_CPU,tuple(limits["CPU_soft_hard_seconds"]))
     for k,v in ((resource.RLIMIT_AS,limits["address_space_bytes"]),(resource.RLIMIT_FSIZE,limits["file_bytes"]),
                 (resource.RLIMIT_NOFILE,64),(resource.RLIMIT_CORE,0)):resource.setrlimit(k,(v,v))
     os.execve(argv[0],argv,env)
    except BaseException:
     os.write(2,traceback.format_exc().encode());os._exit(126)
   poll_until(start+limits["parent_wall_timeout_seconds"])
   if not reaped:
    timed_out=True;signal_owned(signal.SIGTERM);poll_until(time.monotonic()+limits["TERM_grace_seconds"])
   if not reaped:
    signal_owned(signal.SIGKILL);poll_until(time.monotonic()+limits["KILL_reap_seconds"])
 except BaseException as e:
  error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
 finally:
  if pid is not None and pid!=0 and not reaped and not kill_sent:
   signal_owned(signal.SIGKILL)
   try:poll_until(time.monotonic()+limits["KILL_reap_seconds"])
   except BaseException as e:error={"earlier":error,"final_reap_error":repr(e)}
 return {"pid":pid,"reaped":reaped,"timed_out":timed_out,"term_sent":term_sent,"kill_sent":kill_sent,
  "signal_events":signal_events,"wait_status":status,
  "exit_code":os.waitstatus_to_exitcode(status) if reaped else None,"error":error,
  "child_user_CPU_seconds":usage.ru_utime if usage else None,
  "child_system_CPU_seconds":usage.ru_stime if usage else None,
  "child_CPU_seconds":usage.ru_utime+usage.ru_stime if usage else None,
  "child_max_RSS_kib":usage.ru_maxrss if usage else None,
  "wall_seconds":time.monotonic()-start,"parent_wall_timeout_excludes_escalation_and_reap":True,
  "automatic_retry":False}
