"""Bounded Linux control only; zero models, worlds, entropy or scientific driver."""
from pathlib import Path
import ctypes,hashlib,json,os,signal,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1]
CHILD=r"""
import importlib.util,json,os,sys,time
spec=importlib.util.spec_from_file_location("pinned_guard",sys.argv[2])
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
receipt=g.install(int(sys.argv[1]));print(json.dumps(receipt),flush=True)
time.sleep(30)
raise RuntimeError("guard failed to terminate child")
"""
PARENT=r"""
import json,os,subprocess,sys
child=subprocess.Popen([sys.executable,"-c",sys.argv[2],str(os.getpid()),sys.argv[1]],
    stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
line=child.stdout.readline()
if not line:
    error=child.stderr.read();child.wait()
    raise RuntimeError("child initialization failed: "+error)
receipt=json.loads(line)
if receipt["pid"]!=child.pid or receipt["parent_pid"]!=os.getpid():
    child.kill();child.wait();raise RuntimeError("child identity")
print(json.dumps(receipt),flush=True);os._exit(0)
"""
def main():
    if sys.platform!="linux":raise ValueError("Linux required")
    output=ROOT/"GUARD_QUALIFICATION.json"
    if output.exists():raise ValueError("create-only software qualification")
    start=time.monotonic();libc=ctypes.CDLL(None,use_errno=True);prctl=libc.prctl
    prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];prctl.restype=ctypes.c_int
    prior=ctypes.c_int(0)
    if prctl(37,ctypes.addressof(prior),0,0,0)!=0:raise OSError(ctypes.get_errno(),"get subreaper")
    if prctl(36,1,0,0,0)!=0:raise OSError(ctypes.get_errno(),"local qualification subreaper")
    child_pid=None;parent=None;wait_status=None;error=None;receipt=None
    try:
        guard=ROOT/"source/parent_death_guard.py"
        parent=subprocess.Popen([sys.executable,"-c",PARENT,str(guard),CHILD],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        stdout,stderr=parent.communicate(timeout=5)
        if parent.returncode!=0:raise RuntimeError("fixture parent: "+stderr)
        receipt=json.loads(stdout);child_pid=receipt["pid"]
        if receipt["pdeathsig"]!=int(signal.SIGKILL):raise RuntimeError("installed signal")
        deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            got,status=os.waitpid(child_pid,os.WNOHANG)
            if got==child_pid:wait_status=status;break
            time.sleep(.01)
        if wait_status is None:raise RuntimeError("parent death did not settle within2s")
        if not os.WIFSIGNALED(wait_status) or os.WTERMSIG(wait_status)!=signal.SIGKILL:
            raise RuntimeError("child did not terminate by SIGKILL")
    except BaseException as e:error=type(e).__name__+": "+str(e)
    finally:
        if parent is not None and parent.poll() is None:
            parent.kill();parent.communicate(timeout=2)
        if child_pid is not None and wait_status is None:
            try:
                got,status=os.waitpid(child_pid,os.WNOHANG)
                if got==0:
                    os.kill(child_pid,signal.SIGKILL);os.waitpid(child_pid,0)
            except ChildProcessError:pass
        if prctl(36,prior.value,0,0,0)!=0 and error is None:error="failed to restore local subreaper flag"
    result={"schema":"parent-death-data-free-control-v1","passed":error is None,
        "error":error,"installed_receipt":receipt,"wait_status":wait_status,
        "child_signal":None if wait_status is None or not os.WIFSIGNALED(wait_status) else os.WTERMSIG(wait_status),
        "source_sha256":hashlib.sha256((ROOT/"source/parent_death_guard.py").read_bytes()).hexdigest(),
        "qualifier_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_executable":sys.executable,"wall_seconds":time.monotonic()-start,
        "scientific_driver_exec":0,"Actor":0,"DP":0,"training":0,"worlds":0,"entropy":0,
        "scope":"One real Linux fixture: detached child with installed signal dies when original fixture parent exits. Not a general process-tree or malicious-host proof."}
    with output.open("xb") as f:
        f.write((json.dumps(result,sort_keys=True,indent=2)+"\n").encode());f.flush();os.fsync(f.fileno())
    fd=os.open(ROOT,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps(result),flush=True)
    if error is not None:raise RuntimeError(error)
if __name__=="__main__":main()
