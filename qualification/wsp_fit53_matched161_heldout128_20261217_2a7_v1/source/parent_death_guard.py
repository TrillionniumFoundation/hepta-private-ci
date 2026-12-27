"""Linux guard for the one scientific PID; no arbitrary executable argument."""
from pathlib import Path
import ctypes,errno,json,os,signal,stat,sys
ROOT=Path(__file__).resolve().parents[1]
def need(ok,label):
    if not ok:raise RuntimeError(label)
def install(expected_parent):
    need(sys.platform=="linux" and expected_parent>1,"Linux and explicit original parent required")
    need(os.getppid()==expected_parent,"original parent already changed")
    libc=ctypes.CDLL(None,use_errno=True);prctl=libc.prctl
    prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong];prctl.restype=ctypes.c_int
    if prctl(1,int(signal.SIGKILL),0,0,0)!=0:raise OSError(ctypes.get_errno(),"PR_SET_PDEATHSIG")
    # If the original parent died before prctl, Linux may have reparented us.
    if os.getppid()!=expected_parent:os.kill(os.getpid(),signal.SIGKILL)
    actual=ctypes.c_int(0)
    if prctl(2,ctypes.addressof(actual),0,0,0)!=0:raise OSError(ctypes.get_errno(),"PR_GET_PDEATHSIG")
    need(actual.value==int(signal.SIGKILL),"installed signal readback")
    need(os.getppid()==expected_parent,"parent changed after readback")
    return {"parent_pid":expected_parent,"pid":os.getpid(),"pdeathsig":actual.value,"scope":"this scientific PID, not arbitrary descendants"}
def main():
    need(len(sys.argv)==6 and sys.argv[2]=="--output" and sys.argv[4]=="--expected-protocol-sha256","fixed driver arguments")
    parent=int(sys.argv[1]);pin=sys.argv[5]
    need(len(pin)==64 and all(c in "0123456789abcdef" for c in pin),"protocol digest")
    need(Path(sys.argv[3]).resolve()==ROOT/"run","fixed science output")
    exe=Path(sys.executable).resolve(strict=True);mode=exe.stat().st_mode
    need(not mode&(stat.S_ISUID|stat.S_ISGID),"exec may not change credentials")
    try:
        caps=os.getxattr(exe,"security.capability")
    except OSError as e:
        if e.errno not in (errno.ENODATA,errno.ENOTSUP):raise
        caps=b""
    need(not caps,"no file-capability exec transition")
    receipt=install(parent)
    raw=(json.dumps(receipt,sort_keys=True)+"\n").encode()
    with (ROOT/"PARENT_DEATH_GUARD.private.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(ROOT,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    need(os.getppid()==parent,"parent remains original before exec")
    # Keep the original venv executable spelling; resolving argv0 would change Python environment discovery.
    os.execv(sys.executable,[sys.executable,str(ROOT/"source/run_fresh128.py"),*sys.argv[2:]])
if __name__=="__main__":main()
