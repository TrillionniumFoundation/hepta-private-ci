"""Global capture names and exact observed-return coverage for the fixed pure7.

No DP, model or bank computation here. A deadline observed at a returned-value
callback is recorded in the same attempted capture before it is raised.
"""
from hashlib import sha256
import json
import math
import sys
from importlib.machinery import BuiltinImporter, ExtensionFileLoader
from pathlib import Path

class Retainer:
    def __init__(self, store):
        self.store=store
        self.entered=self.acknowledged=0
        self.names=[]
        self.tags={}
        self.observed={"distance_returns":0,"reference_returns":0,"exp_returns":0,
                       "fsum_returns":0,"refusal_exceptions":0,"sink_exception_records":0}
        self.checks_received=self.false_checks=0
        self.final_counts=None
        self.last_callback=None

    def snapshot(self):
        return {"callbacks_entered":self.entered,"captures_acknowledged":self.acknowledged,
          "tag_counts":dict(self.tags),"returned_values_observed_at_callback":dict(self.observed),
          "checks_received":self.checks_received,"false_checks":self.false_checks,
          "final_algorithm_counts":self.final_counts,"last_callback":self.last_callback,
          "unobserved_function_work_is_not_inferred":True}

    def __call__(self, tag, value):
        if type(tag) is not str or not tag or len(tag)>128:
            raise ValueError("Bounded exact callback tag")
        self.entered+=1
        name="text_"+str(self.entered).zfill(6)
        self.tags[tag]=self.tags.get(tag,0)+1
        self.last_callback={"sequence":self.entered,"name":name,"tag":tag,
                            "capture_acknowledged":False}
        if tag=="call_return" and value.get("kind") in ("distance","reference"):
            self.observed[value["kind"]+"_returns"]+=1
        elif tag=="nested.levenshtein_return":
            self.observed["distance_returns"]+=1
        elif tag=="nested.primitive_return":
            self.observed[value["role"]+"_returns"]+=1
        elif tag=="refusal_exception":
            self.observed["refusal_exceptions"]+=1
        elif tag=="sink_failure_observed":
            self.observed["sink_exception_records"]+=1
        elif tag=="check":
            self.checks_received+=1
            self.false_checks+=value["passed"] is not True
        elif tag=="qualification_return":
            self.final_counts=dict(value["counts"])
        boundary=None
        try: self.store.gate()
        except Exception as error:
            boundary={"type":type(error).__name__,"message":str(error)}
        self.store.capture(name,{"callback_sequence":self.entered,"tag":tag,
            "boundary_observed_before_retention":boundary,"value":value},
            completed_call={"callback_sequence":self.entered,"tag":tag,
                            "callback_value_received":True})
        self.acknowledged+=1
        self.names.append(name)
        self.last_callback={**self.last_callback,"capture_acknowledged":True}
        if boundary is not None:
            raise RuntimeError("Boundary recorded with callback value; no next operation permitted")
        self.store.gate()


def math_identity(record):
    """Bind the actual primitive provider, including CPython built-in math."""
    spec=math.__spec__
    if spec is None or spec.name!="math" or math.exp.__module__!="math" or math.fsum.__module__!="math":
        raise ValueError("Actual math primitive provider")
    filename=getattr(math,"__file__",None)
    common={"module":"math","origin":spec.origin,
        "loader":getattr(spec.loader,"__module__","")+"."+getattr(spec.loader,"__qualname__",type(spec.loader).__qualname__),
        "python":record(sys.executable),"exp_module":math.exp.__module__,
        "fsum_module":math.fsum.__module__}
    if spec.origin=="built-in":
        if (spec.loader is not BuiltinImporter or "math" not in sys.builtin_module_names
                or filename is not None or spec.has_location):
            raise ValueError("Built-in math identity")
        return {**common,"kind":"builtin","file":None}
    if (not isinstance(spec.loader,ExtensionFileLoader) or not spec.has_location
            or type(filename) is not str or Path(filename).resolve()!=Path(spec.origin).resolve()):
        raise ValueError("Native math extension identity")
    return {**common,"kind":"extension","file":record(filename)}


def readback_rows(reader,retainer):
    rows=[]
    for name,returned in reader.read_captures(retainer.store.root,list(retainer.names)):
        retainer.store.gate()
        manifest=returned["manifest"]
        raw=json.dumps(manifest,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        row={"name":name,"capture_sequence":manifest["capture_sequence"],
             "frame_sequence":manifest["frame_sequence"],"graph":manifest["graph"],
             "readback_manifest_canonical_sha256":sha256(raw).hexdigest(),
             "readback_manifest_canonical_bytes":len(raw),
             "arrays":len(returned["array_bytes"]),"byte_values":len(returned["byte_values"])}
        rows.append(row)
        if name!="text_"+str(len(rows)).zfill(6) or row["capture_sequence"]!=len(rows) or row["arrays"]!=0:
            raise ValueError("Exact complete ordered pure callback captures required")
    retainer.store.gate()
    return rows
