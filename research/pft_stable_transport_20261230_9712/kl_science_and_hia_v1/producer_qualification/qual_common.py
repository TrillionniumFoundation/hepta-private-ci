"""Finite synthetic qualification support; no scientific work on import."""
from contextlib import contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

NAMES = ("greedy_io","greedy_loader_compat","kl_io","kl_metadata","compressed_projection",
         "kl_candidate","kl_metrics","kl_native")


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def write_json(path, value):
    raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    path.write_bytes(raw)
    return identity(raw)


def source_copy(source, root, label):
    target = root/label/"source"
    target.parent.mkdir(parents=True,exist_ok=False)
    shutil.copytree(source,target)
    return target


def rebind_mutant(source, *, capsule=None, binary=None, protocol=None):
    """Only owned synthetic fixture copies are mutable; original source is untouched."""
    sci = source/"SCIENTIFIC_PROTOCOL.json"
    p = json.loads(sci.read_bytes()) if protocol is None else protocol
    if binary is not None:
        (source/"data/CAPSULE_DATA.bin").write_bytes(binary)
        pin = identity(binary)
        p["inputs"]["data/CAPSULE_DATA.bin"] = pin
        if capsule is not None:
            capsule["data"] = {"path":"CAPSULE_DATA.bin",**pin}
    if capsule is not None:
        p["inputs"]["data/CAPSULE.json"] = write_json(source/"data/CAPSULE.json",capsule)
    write_json(sci,p)
    freeze = json.loads((source/"SOURCE_FREEZE.json").read_bytes())
    freeze["files"] = {name:identity((source/name).read_bytes()) for name in freeze["files"]}
    return write_json(source/"SOURCE_FREEZE.json",freeze)["sha256"]


@contextmanager
def source_runner(source):
    before_path = list(sys.path)
    previous = {name:sys.modules.get(name) for name in NAMES}
    key = "pft_kl_control_runner"
    previous_runner = sys.modules.get(key)
    try:
        for name in NAMES:
            sys.modules.pop(name,None)
        sys.path.insert(0,str(source/"science"))
        spec = importlib.util.spec_from_file_location(key,source/"science/run_kl_comparison.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        spec.loader.exec_module(module)
        yield module
    finally:
        for name in NAMES:
            if previous[name] is None:
                sys.modules.pop(name,None)
            else:
                sys.modules[name] = previous[name]
        if previous_runner is None:
            sys.modules.pop(key,None)
        else:
            sys.modules[key] = previous_runner
        sys.path[:] = before_path


def load_module(path, key):
    spec = importlib.util.spec_from_file_location(key,path)
    if spec is None:
        from importlib.machinery import SourceFileLoader
        spec = importlib.util.spec_from_loader(key,SourceFileLoader(key,str(path)))
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


class Harness:
    def __init__(self, expected, event=None):
        self.expected = list(expected)
        self.records = []
        self.assertions_attempted = self.assertions_completed = 0
        self.current = None
        self.event = event
        self.event_errors = []

    def emit(self, value):
        if self.event is not None:
            try:
                self.event(value)
            except Exception as error:
                self.event_errors.append({"type":type(error).__name__,"message":str(error)})

    def check(self, condition, code):
        self.assertions_attempted += 1
        if not condition:
            raise AssertionError(code)
        self.assertions_completed += 1
        if self.current is not None:
            self.current["checks"].append(code)

    def expect(self, function, code=None, error_type=ValueError):
        try:
            function()
        except error_type as error:
            if code is not None:
                self.check(str(error) == code,"expected_error_code:"+code)
            return {"type":type(error).__name__,"message":str(error)}
        raise AssertionError("expected_rejection_not_raised")

    def case(self, name, function):
        record = {"name":name,"status":"entered","checks":[],"details":None}
        self.records.append(record)
        self.current = record
        started,cpu = time.monotonic(),time.process_time()
        self.emit({"event":"case_entered","name":name})
        try:
            self.check(name in self.expected and sum(x["name"] == name for x in self.records) == 1,
                       "declared_unique_case")
            record["details"] = function()
            record["status"] = "passed"
        except BaseException as error:
            raw = "".join(traceback.format_exception(type(error),error,error.__traceback__))
            record.update(status="failed",error_type=type(error).__name__,error_message=str(error),
                          traceback_prefix=raw[:16384],traceback_truncated=len(raw)>16384)
        finally:
            record["wall_seconds"] = time.monotonic()-started
            record["self_cpu_seconds"] = time.process_time()-cpu
            self.current = None
            self.emit({"event":"case_finished","record":record})
        return record

    def finish(self):
        names = [x["name"] for x in self.records]
        return {"case_count":len(names),"expected_case_count":len(self.expected),
            "exact_case_roster":names == self.expected,
            "cases_passed":sum(x["status"] == "passed" for x in self.records),
            "assertions_attempted":self.assertions_attempted,"assertions_completed":self.assertions_completed,
            "event_errors":self.event_errors,
            "passed":names == self.expected and not self.event_errors and all(x["status"] == "passed" for x in self.records),
            "records":self.records}
