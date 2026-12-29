"""Create-only evidence with first-error preservation and actual prefixes."""
import hashlib
import json
import math
import os
from pathlib import Path
import time
from . import config as C


def clean(value):
    if isinstance(value, dict):
        return {str(k):clean(v) for k,v in value.items()}
    if isinstance(value, (list,tuple)):
        return [clean(v) for v in value]
    if hasattr(value,"tolist"):
        return clean(value.tolist())
    if isinstance(value,float) and not math.isfinite(value):
        return {"nonfinite":repr(value)}
    return value


class Evidence:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.started = time.monotonic()
        self.state = {
            "schema":"ndu.scalar-envelope.seam-supplement.v1",
            "complete":False, "all_passed":False, "first_error":None,
            "cleanup_errors":[], "counts":{k:0 for k in C.EXPECTED},
            "core_counts_from_completed_solves":{}, "checks":[],
            "current_case":None, "active_core":None, "pending_event":None,
            "envelopes":[], "files":[], "written_bytes":0,
            "model_training_updates":0, "formal_gradient_certificate":False,
            "scope":"supplemental seam finite differences only; original qualification remains failed",
        }
        self.fd = os.open(self.output/"TRACE.jsonl",
                          os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.trace_bytes = 0
        self.trace_hash = hashlib.sha256()

    def checkpoint(self):
        if time.monotonic()-self.started > C.SOFT_SECONDS:
            raise TimeoutError("qualification cooperative deadline")

    def take(self, name):
        self.checkpoint()
        if name not in C.EXPECTED or self.state["counts"][name] >= C.EXPECTED[name]:
            self.state["rejected_work"] = {"name":name,"previous":self.state["counts"].get(name)}
            raise RuntimeError("predeclared work cap: "+name)
        self.state["counts"][name] += 1

    def _complete(self, name):
        self.state["counts"][name] += 1
        if self.state["counts"][name] > C.EXPECTED[name]:
            raise RuntimeError("completed work exceeded cap: "+name)

    def _write(self, fd, raw, trace=False):
        view = memoryview(raw)
        while view:
            n = os.write(fd,view)
            if n <= 0:
                raise OSError("short evidence write")
            self.state["written_bytes"] += n
            if trace:
                self.trace_bytes += n
                self.trace_hash.update(view[:n])
            view = view[n:]

    def event(self, name, payload):
        row = {"event":name,"case":self.state["current_case"],"payload":clean(payload)}
        self.state["pending_event"] = row
        raw = (json.dumps(row,separators=(",",":"),allow_nan=False)+"\n").encode()
        if len(raw)>C.EVENT_CAP or self.trace_bytes+len(raw)>C.TRACE_CAP:
            raise RuntimeError("predeclared trace byte cap")
        self._write(self.fd,raw,trace=True)
        self.state["pending_event"] = None

    def __call__(self, name, payload):
        if name.endswith("_complete"):
            self._complete(name)
        else:
            self.take(name)
        if name == "core_solve_begin":
            self.state["active_core"] = payload
        elif name == "core_solve_complete":
            target = self.state["core_counts_from_completed_solves"]
            for key,value in payload["counts"].items():
                if key == "maximum_observed_root_residual":
                    target[key] = max(target.get(key,0.0),value)
                else:
                    target[key] = target.get(key,0)+value
            self.state["active_core"] = None
        elif name == "envelope_complete":
            self.state["envelopes"].append(clean(payload))
        self.event(name,payload)
        self.checkpoint()

    def case(self, name):
        self.checkpoint()
        self.state["current_case"] = name
        self.event("case_begin",{"name":name})

    def check(self, name, passed, observed):
        if len(self.state["checks"]) >= C.CHECK_CAP:
            raise RuntimeError("check cap")
        row = {"name":name,"passed":bool(passed),"observed":clean(observed)}
        self.state["checks"].append(row)
        if not passed and "first_failed_check" not in self.state:
            self.state["first_failed_check"] = row

    def error(self, error, where="qualification", cleanup=False):
        row = {"type":type(error).__name__,"message":str(error),
               "diagnostics":None,"where":getattr(error,"evidence_where",where)}
        if self.state["first_error"] is None and not cleanup:
            self.state["first_error"] = row
        else:
            self.state["cleanup_errors"].append(row)
        try:
            row["diagnostics"] = clean(getattr(error,"diagnostics",None))
        except BaseException as diagnostic_error:
            self.state["cleanup_errors"].append({"type":type(diagnostic_error).__name__,
                "message":str(diagnostic_error),"diagnostics":None,
                "where":row["where"]+":diagnostics_clean"})

    def write_json(self, name, value, cap):
        raw = (json.dumps(clean(value),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        if len(raw)>cap:
            raise RuntimeError("JSON output cap: "+name)
        self.state["pending_file"] = {"name":name,"bytes":len(raw)}
        fd = os.open(self.output/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        primary = None
        try:
            self._write(fd,raw)
            os.fsync(fd)
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                os.close(fd)
            except BaseException as error:
                if primary is None:
                    error.evidence_where = "write_json:"+name+":close"
                    raise
                self.error(error,"write_json:"+name+":close",cleanup=True)
        pin = {"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        self.state["files"].append(pin)
        self.state.pop("pending_file",None)
        return pin

    def finish(self):
        if self.fd is not None:
            try:
                os.fsync(self.fd)
            except BaseException as error:
                self.error(error,"trace:fsync")
            try:
                os.close(self.fd)
            except BaseException as error:
                self.error(error,"trace:close")
            self.fd = None
        self.state["files"].append({"name":"TRACE.jsonl","bytes":self.trace_bytes,
                                   "sha256":self.trace_hash.hexdigest()})
        self.state["elapsed_seconds"] = time.monotonic()-self.started
        self.state["all_passed"] = (self.state["complete"]
            and self.state["first_error"] is None and not self.state["cleanup_errors"]
            and all(x["passed"] for x in self.state["checks"]))
        self.state["counter_scope"] = "Before final RESULT.json write; stdout returns its exact identity."
        return self.write_json("RESULT.json",self.state,C.REPORT_CAP)
