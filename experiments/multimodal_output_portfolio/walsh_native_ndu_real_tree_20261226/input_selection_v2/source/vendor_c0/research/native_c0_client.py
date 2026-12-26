"""Bounded authority-free numeric transport, with no retry or silent fallback."""
import hashlib
import math
import os
from pathlib import Path
import resource
import selectors
import stat
import struct
import subprocess
import time

SCHEMA="ndu.native-c0.numeric.v1"
BASE_NATIVE_COMMIT="b066437990dae3b4950ac2711bcf3f7ac8f54d08"
MAX_LINE,MAX_COMMANDS,MAX_CONTEXTS=2048,4096,1024
STDERR_CAP,STDOUT_CAP=65536,MAX_LINE*MAX_COMMANDS
COMMAND_SECONDS,TOTAL_IO_SECONDS=5.0,60.0
NATIVE_CPU,NATIVE_AS=(20,25),128*1024*1024

def fword(x):
    if type(x) is not float or not math.isfinite(x):
        raise ValueError("Explicit finite Python F64 required")
    return struct.pack(">d",x).hex()

def unword(s):
    if type(s) is not str or len(s)!=16 or any(c not in "0123456789abcdef" for c in s):
        raise ValueError("Canonical F64 word required")
    x=struct.unpack(">d",bytes.fromhex(s))[0]
    if not math.isfinite(x):raise ValueError("Native nonfinite return")
    return x

def digest(s):
    if (type(s) is not str or len(s)!=64 or s=="0"*64
        or any(c not in "0123456789abcdef" for c in s)):
        raise ValueError("Nonzero SHA256 required")
    return s

def _limits():
    resource.setrlimit(resource.RLIMIT_CPU,NATIVE_CPU)
    resource.setrlimit(resource.RLIMIT_AS,(NATIVE_AS,NATIVE_AS))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def _stop_on_error(function):
    def wrapped(self,*args,**kwargs):
        try:return function(self,*args,**kwargs)
        except BaseException:
            self.failed=True
            self._finish(kill=True)
            raise
    return wrapped

class NativeClient:
    def __init__(self,binding,*,retain,before_compute):
        if not callable(retain) or not callable(before_compute):
            raise TypeError("Persistent retainer and outer deadline/admission required")
        if type(binding) is not dict or set(binding)!={"profile","base_native_commit",
                "binary_path","binary_sha256","build_source_manifest_sha256"}:
            raise ValueError("Complete native executable binding")
        if any(type(v) is not str for v in binding.values()):
            raise TypeError("Only complete plain-string native binding fields")
        if binding["profile"]!=SCHEMA or binding["base_native_commit"]!=BASE_NATIVE_COMMIT:
            raise ValueError("Frozen native ABI/base differs")
        digest(binding["binary_sha256"]);digest(binding["build_source_manifest_sha256"])
        path=Path(binding["binary_path"])
        if (not path.is_absolute() or path.is_symlink()
            or not stat.S_ISREG(path.stat().st_mode) or not os.access(path,os.X_OK)
            or path.stat().st_size>16*1024*1024):
            raise ValueError("Bounded explicit regular executable required")
        if hashlib.sha256(path.read_bytes()).hexdigest()!=binding["binary_sha256"]:
            raise ValueError("Native executable SHA differs")
        self.binding=dict(binding)
        self.retain,self.before_compute=retain,before_compute
        self.process=None;self.sequence=0
        self.failed=self.closed=False
        self.io_seconds=0.0;self.stdout_bytes=0
        self.stderr=bytearray();self.pending=bytearray();self.contexts={}
        retain({"operation":"native_worker_start","phase":"request",
            "binding":self.binding,"argv":(str(path),),"cpu_seconds":NATIVE_CPU,
            "address_space_bytes":NATIVE_AS,"command_seconds":COMMAND_SECONDS,
            "total_io_seconds":TOTAL_IO_SECONDS,"max_commands":MAX_COMMANDS,
            "max_contexts":MAX_CONTEXTS})
        before_compute()
        try:
            self.process=subprocess.Popen([str(path)],stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0,
                close_fds=True,preexec_fn=_limits)
            retain({"operation":"native_worker_start","phase":"returned",
                    "pid":self.process.pid,"binding":self.binding})
            for stream in (self.process.stdin,self.process.stdout,self.process.stderr):
                os.set_blocking(stream.fileno(),False)
            row=self._command("HELLO",SCHEMA)
            if len(row)!=10 or row[4]!=SCHEMA or row[6:9]!=["1000000","1024","4096"]:
                raise ValueError("Native HELLO differs")
            self.profile_digest=digest(row[5])
        except BaseException:
            self.failed=True
            self._finish(kill=True)
            raise

    def public_binding(self):
        return dict(self.binding,covariance_profile_digest=self.profile_digest)

    def _line(self,request):
        start=time.monotonic()
        limit=min(COMMAND_SECONDS,TOTAL_IO_SECONDS-self.io_seconds)
        if limit<=0:raise TimeoutError("Native accumulated I/O budget")
        deadline=start+limit;offset=0
        selector=selectors.DefaultSelector()
        for stream,event,name in ((self.process.stdin,selectors.EVENT_WRITE,"stdin"),
            (self.process.stdout,selectors.EVENT_READ,"stdout"),
            (self.process.stderr,selectors.EVENT_READ,"stderr")):
            selector.register(stream,event,name)
        try:
            while True:
                if offset==len(request) and b"\n" in self.pending:
                    end=self.pending.index(10)+1
                    returned=bytes(self.pending[:end]);del self.pending[:end]
                    return returned
                remaining=deadline-time.monotonic()
                if remaining<=0:raise TimeoutError("Native command timeout")
                ready=selector.select(remaining)
                if not ready:raise TimeoutError("Native command timeout")
                for key,_ in ready:
                    if key.data=="stdin":
                        n=os.write(key.fd,request[offset:])
                        if n<=0:raise OSError("Native stdin made no progress")
                        offset+=n
                        if offset==len(request):selector.unregister(key.fileobj)
                    else:
                        chunk=os.read(key.fd,4096)
                        if not chunk:
                            selector.unregister(key.fileobj)
                            if key.data=="stdout" and b"\n" not in self.pending:
                                raise EOFError("Native incomplete return")
                            continue
                        if key.data=="stderr":
                            self.stderr.extend(chunk)
                            self.retain({"operation":"native_stderr","phase":"returned",
                                "raw_hex":chunk.hex(),"total_bytes":len(self.stderr)})
                            if len(self.stderr)>STDERR_CAP:raise ValueError("Native stderr cap")
                        else:
                            self.stdout_bytes+=len(chunk);self.pending.extend(chunk)
                            if self.stdout_bytes>STDOUT_CAP or len(self.pending)>MAX_LINE:
                                raise ValueError("Native stdout frame/total cap")
        finally:
            self.io_seconds+=time.monotonic()-start;selector.close()
            self.last_io={"sequence":self.sequence,"stdin_written_bytes":offset,
                "stdout_pending_hex":bytes(self.pending).hex(),
                "stderr_bytes":len(self.stderr),"io_seconds":self.io_seconds}

    def _command(self,operation,*arguments):
        if self.failed or self.closed or self.process is None:
            raise RuntimeError("Native session unavailable")
        if self.sequence>=MAX_COMMANDS:raise ValueError("Native command cap")
        self.before_compute();self.sequence+=1
        raw="\t".join((operation,str(self.sequence),*arguments)).encode("ascii")
        request=raw+b"\n";request_digest=hashlib.sha256(raw).hexdigest()
        if len(request)>MAX_LINE:raise ValueError("Native request cap")
        try:
            self.retain({"operation":"native_numeric","phase":"request",
                "sequence":self.sequence,"command":operation,"raw_hex":request.hex(),
                "request_sha256":request_digest})
            returned=self._line(request)
            # A returned numerical value/error is durable before validation.
            self.retain({"operation":"native_numeric","phase":"returned",
                "sequence":self.sequence,"command":operation,"raw_hex":returned.hex(),
                "return_sha256":hashlib.sha256(returned).hexdigest(),"io_prefix":self.last_io})
            if not returned.endswith(b"\n") or b"\r" in returned or len(returned)>MAX_LINE:
                raise ValueError("Native bounded LF return required")
            row=returned[:-1].decode("ascii").split("\t")
            if row and row[0]=="ERR":
                raise ValueError("Native numerical refusal: "+returned.decode("ascii").strip())
            if (len(row)<5 or row[:4]!=["OK",str(self.sequence),operation,request_digest]
                    or row[-1]!="DENY_ALL"):
                raise ValueError("Native response identity/authority differs")
            return row
        except BaseException:
            self.failed=True
            try:
                self.retain({"operation":"native_failure_prefix","phase":"returned",
                    "sequence":self.sequence,"stdout_pending_hex":bytes(self.pending).hex(),
                    "stderr_hex":bytes(self.stderr).hex(),"automatic_retry":False})
            finally:self._finish(kill=True)
            raise

    @_stop_on_error
    def linearize(self,conditioning_digest,q,p,xm,xp,ym,yp):
        digest(conditioning_digest)
        if len(self.contexts)>=MAX_CONTEXTS:raise ValueError("Native context cap")
        inputs=tuple(fword(v) for v in (q,p,xm,xp,ym,yp))
        row=self._command("LINEARIZE",conditioning_digest,*inputs)
        if len(row)!=22 or row[4]!=str(self.sequence):
            raise ValueError("Native linearization schema")
        names=("mean_increment","mean_utility","covariance","cross_moment","z",
            "normalized_weight_minus","normalized_weight_plus","maximum_weight",
            "scaled_total_weight","normalization_residual","condition_estimate",
            "increment_eigenvalue_lower_estimate","maximum_relative_residual")
        result=dict(zip(names,(unword(x) for x in row[8:-1])))
        result.update(handle=self.sequence,request_digest=row[3],
            law_digest=digest(row[5]),estimate_digest=digest(row[6]),
            receipt_digest=digest(row[7]),conditioning_digest=conditioning_digest,
            input_words=inputs,authority="DENY_ALL",duration_micros=1000000,
            convention="Increment")
        self.contexts[self.sequence]=dict(result)
        return result

    @_stop_on_error
    def vjp(self,primal,mean_bar,z_bar):
        if type(primal) is not dict or primal!=self.contexts.get(primal.get("handle")):
            raise ValueError("Exact retained native primal required")
        row=self._command("VJP",str(primal["handle"]),primal["request_digest"],
                          fword(mean_bar),fword(z_bar))
        if (len(row)!=17 or row[4]!=str(primal["handle"])
                or row[5:7]!=[primal["law_digest"],primal["estimate_digest"]]):
            raise ValueError("Native VJP/primal binding differs")
        names=("weight_minus","increment_minus","utility_minus","weight_plus",
               "increment_plus","utility_plus","duration_seconds",
               "maximum_relative_linear_residual")
        result=dict(zip(names,(unword(x) for x in row[8:-1])))
        result.update(seed_digest=digest(row[7]),law_digest=row[5],
                      estimate_digest=row[6],authority="DENY_ALL")
        return result

    def _finish(self,*,kill):
        if self.process is None or self.closed:return
        self.closed=True
        if kill and self.process.poll() is None:self.process.kill()
        try:
            out,err=self.process.communicate(timeout=COMMAND_SECONDS)
        except subprocess.TimeoutExpired:
            self.process.kill();self.failed=True
            out,err=self.process.communicate(timeout=COMMAND_SECONDS)
        self.pending.extend(out);self.stderr.extend(err);self.stdout_bytes+=len(out)
        self.retain({"operation":"native_worker_terminal","phase":"returned",
            "exit_code":self.process.returncode,"terminated_on_failure":bool(kill),
            "stdout_tail_hex":bytes(self.pending).hex(),"stderr_hex":bytes(self.stderr).hex(),
            "commands":self.sequence,"contexts":len(self.contexts),
            "stdout_bytes":self.stdout_bytes,"io_seconds":self.io_seconds,
            "failed":self.failed,"binding":self.binding})
        if len(self.stderr)>STDERR_CAP or self.stdout_bytes>STDOUT_CAP:
            raise ValueError("Native final stream cap")
        if not kill and (self.process.returncode!=0 or self.pending or self.failed):
            raise RuntimeError("Native terminal was not complete success")
        path=Path(self.binding["binary_path"])
        if hashlib.sha256(path.read_bytes()).hexdigest()!=self.binding["binary_sha256"]:
            raise ValueError("Native executable changed during session")

    def close(self):
        if self.closed:return
        row=self._command("QUIT")
        if len(row)!=6 or row[4]!=str(len(self.contexts)):
            self.failed=True
            self._finish(kill=True)
            raise ValueError("Native final context count")
        self._finish(kill=False)

    def abort(self):
        self.failed=True
        self._finish(kill=True)
