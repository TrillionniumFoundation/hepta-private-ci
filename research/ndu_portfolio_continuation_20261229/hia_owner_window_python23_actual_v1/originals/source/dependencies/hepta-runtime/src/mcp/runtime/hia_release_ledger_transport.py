# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Fixed private SSH transport. No business job or owner is allocated here."""
import hashlib,json,os,selectors,signal,stat,subprocess,sys,time
MAX_CONFIG=65536
MAX_HELPER=1048576
MAX_OUTPUT=65536
def _canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def _pairs(items):
    out={}
    for key,value in items:
        if key in out:raise ValueError("duplicate private transport field")
        out[key]=value
    return out
def _loads(raw):
    return json.loads(raw,object_pairs_hook=_pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite private transport number")))
def _stamp(st):
    return (st.st_dev,st.st_ino,st.st_mode,st.st_nlink,st.st_uid,st.st_gid,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def _capture(path,pin,limit,deadline):
    if not isinstance(path,str) or not path.startswith("/") or path=="/" or "\0" in path or any(p in ("",".","..") for p in path.split("/")[1:]):
        raise ValueError("noncanonical fixed helper locator")
    if not isinstance(pin,str) or len(pin)!=64 or any(c not in "0123456789abcdef" for c in pin):
        raise ValueError("complete fixed helper pin required")
    parent=os.open("/",os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
    fd=None
    try:
        parts=path.split("/")[1:]
        for part in parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=parent)
            os.close(parent);parent=child
        fd=os.open(parts[-1],os.O_RDONLY|os.O_NONBLOCK|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=parent)
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_uid not in (0,os.geteuid()) or before.st_mode&0o022 or not 0<before.st_size<=limit:
            raise ValueError("fixed helper input is not a bounded ordinary pinned file")
        data=b""
        while len(data)<before.st_size:
            if time.monotonic()>=deadline:raise TimeoutError("original private helper deadline expired during capture")
            chunk=os.read(fd,min(65536,before.st_size-len(data)))
            if not chunk:raise ValueError("truncated fixed helper input")
            data+=chunk
        if os.read(fd,1) or _stamp(before)!=_stamp(os.fstat(fd)) or hashlib.sha256(data).hexdigest()!=pin:
            raise ValueError("fixed helper bytes changed or do not match")
        after=os.stat(parts[-1],dir_fd=parent,follow_symlinks=False)
        if _stamp(before)!=_stamp(after):raise ValueError("fixed helper locator changed during capture")
        return data
    finally:
        if fd is not None:os.close(fd)
        os.close(parent)

# This child is always a separate isolated interpreter. Its entry is executed
# from captured bytes, not reopened by Python after a pathname-only hash check.
_CHILD=r'''
import json,sys
r=json.load(sys.stdin)
sys.argv=[r["path"],"--config",r["config_path"],"--config-sha256",r["config_sha256"]]
import io
sys.stdin=io.TextIOWrapper(io.BytesIO(r["request"].encode("utf-8")),encoding="utf-8")
namespace={"__name__":"__main__","__file__":r["path"],"__package__":None}
exec(compile(r["source"],r["path"],"exec",dont_inherit=True,optimize=0),namespace)
'''
def _original_request(r):
    request=_loads(r["request_json"])
    expected={"schema","operation","subject_sha256","lease_sha256","body_sha256","job_sha256"}
    operation={"invoke_bound":"bind_first_owner","observe_original":"observe"}.get(r["operation"])
    if operation is None or not isinstance(request,dict) or set(request)!=expected or request["schema"]!="hepta.hia.installed-release-ledger-helper-request.v1" or request["operation"]!=operation:
        raise ValueError("fixed transport and original-owner operation differ")
    if _canonical(request)!=r["request_json"].encode("utf-8"):raise ValueError("noncanonical original owner request")
    return request

def _bounded_exchange(child,payload,deadline):
    """Move exact request/result bytes without collecting an unbounded pipe.

    Keep the original leader unreaped until both output EOFs are observed.
    If an inherited pipe outlives that leader, the caller can still retire its
    original process group before reaping it. Cleanup uses the same deadline.
    """
    io_deadline=deadline-0.25
    output={"stdout":bytearray(),"stderr":bytearray()}
    offset=0
    try:
        with selectors.DefaultSelector() as selected:
            for name in ("stdin","stdout","stderr"):
                stream=getattr(child,name)
                os.set_blocking(stream.fileno(),False)
                selected.register(stream,selectors.EVENT_WRITE if name=="stdin" else selectors.EVENT_READ,name)
            while selected.get_map():
                remaining=io_deadline-time.monotonic()
                if remaining<=0:raise TimeoutError("original private helper pipe deadline expired")
                for key,_ in selected.select(remaining):
                    if time.monotonic()>=io_deadline:
                        raise TimeoutError("original private helper pipe deadline expired")
                    stream,name=key.fileobj,key.data
                    if name=="stdin":
                        try:
                            count=os.write(stream.fileno(),payload[offset:offset+65536])
                        except BlockingIOError:
                            continue
                        except BrokenPipeError as exc:
                            raise ValueError("original private helper input was not completely delivered") from exc
                        if count<=0:raise ValueError("original private helper input made no progress")
                        offset+=count
                        if offset==len(payload):
                            selected.unregister(stream)
                            stream.close()
                    else:
                        retained=output[name]
                        try:
                            chunk=os.read(stream.fileno(),min(65536,MAX_OUTPUT-len(retained)+1))
                        except BlockingIOError:
                            continue
                        if not chunk:
                            selected.unregister(stream)
                            stream.close()
                        elif len(retained)+len(chunk)>MAX_OUTPUT:
                            raise ValueError("bounded private helper "+name+" response exceeded")
                        else:
                            retained.extend(chunk)
        remaining=io_deadline-time.monotonic()
        if remaining<=0:raise TimeoutError("original private helper exit deadline expired")
        child.wait(timeout=remaining)
        if time.monotonic()>=io_deadline:
            raise TimeoutError("original private helper exit deadline expired")
        return bytes(output["stdout"]),bytes(output["stderr"])
    finally:
        for stream in (child.stdin,child.stdout,child.stderr):
            try:stream.close()
            except OSError:pass

def _retire_original_helper(child,deadline):
    # Do not poll first: an exited, unreaped leader still reserves the PGID
    # of any original descendants that hold an inherited output pipe open.
    if child is None or child.returncode is not None:return
    try:os.killpg(child.pid,signal.SIGKILL)
    except OSError:pass
    remaining=deadline-time.monotonic()
    if remaining>0:
        try:child.wait(timeout=remaining)
        except (OSError,subprocess.TimeoutExpired):pass
    # Failed or unobserved cleanup never produces a transport result, grants
    # launch authority, or extends the original owner's operation budget.

def run(r):
    started=time.monotonic()
    if not isinstance(r,dict) or r.get("operation") not in ("capture_config","invoke_bound","observe_original"):
        raise ValueError("unsupported fixed helper transport operation")
    if r["operation"]=="capture_config":
        if set(r)!={"operation","path","sha256"}:raise ValueError("closed config capture required")
        raw=_capture(r["path"],r["sha256"],MAX_CONFIG,started+15.0)
        return {"config_json":raw.decode("utf-8")}
    fields={"operation","config_path","config_sha256","config_json","helper_path","helper_sha256","request_json","timeout_seconds"}
    if set(r)!=fields or type(r["timeout_seconds"]) not in (int,float) or not 0<r["timeout_seconds"]<=15:
        raise ValueError("closed original fixed helper invocation required")
    deadline=started+float(r["timeout_seconds"])
    config_raw=_capture(r["config_path"],r["config_sha256"],MAX_CONFIG,deadline)
    if config_raw!=r["config_json"].encode("utf-8"):raise ValueError("captured original helper configuration differs")
    config=_loads(config_raw)
    if config.get("helper")!={"path":r["helper_path"],"sha256":r["helper_sha256"]}:
        raise ValueError("helper capture is not the original operator selection")
    source=_capture(r["helper_path"],r["helper_sha256"],MAX_HELPER,deadline)
    _original_request(r)
    if time.monotonic()>=deadline:raise TimeoutError("original private helper deadline expired before spawn")
    payload=_canonical({"path":r["helper_path"],"source":source.decode("utf-8"),
        "config_path":r["config_path"],"config_sha256":r["config_sha256"],"request":r["request_json"]})
    child=None
    try:
        # Reserve cleanup inside the same deadline. The reservation can only
        # shorten the native helper's fixed 15 seconds; it never extends it.
        remaining=deadline-time.monotonic()
        if remaining<=0.25:raise TimeoutError("original private helper has no remaining cleanup budget")
        child=subprocess.Popen(["/usr/bin/python3","-I","-S","-B","-c",_CHILD],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0,start_new_session=True)
        out,err=_bounded_exchange(child,payload,deadline)
        if time.monotonic()>=deadline:raise TimeoutError("original private helper deadline expired after output")
        if len(out)>MAX_OUTPUT or len(err)>MAX_OUTPUT:raise ValueError("bounded private helper response exceeded")
        if child.returncode!=0:
            raise RuntimeError("fixed private helper refused original owner: "+err[:4096].decode("utf-8",errors="replace"))
        result=_loads(out)
        if _canonical(result)!=out:raise ValueError("private helper result is not its canonical original bytes")
        return {"result_json":out.decode("utf-8"),"elapsed_seconds":time.monotonic()-started,
            "child_exit_code":child.returncode,"child_reaped":True,"deadline_seconds":float(r["timeout_seconds"]),
            "worker_process_started":False,"process_launch_authorized":False}
    finally:
        _retire_original_helper(child,deadline)
def main():
    raw=sys.stdin.buffer.read(131073)
    if not raw or len(raw)>131072:raise ValueError("bounded private transport input required")
    value=run(_loads(raw))
    sys.stdout.buffer.write(_canonical(value))
if __name__=="__main__":main()

