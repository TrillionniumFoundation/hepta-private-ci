"""Exactly one linprog call; structural preservation precedes status inspection."""
import hashlib
import math
import struct
import sys
import time
import warnings
import numpy as np
from nlm_problem import build, expanded_words, METHOD, OPTIONS

def projection(value):
    """Complete mapping contents, including dict-subclass OptimizeResult fields."""
    nodes=[]; seen={}; raw_bytes=0
    def walk(x, depth=0):
        nonlocal raw_bytes
        if depth>64 or len(nodes)>10000: raise ValueError("Bounded solver return graph")
        if x is None or type(x) in (str,bool,int,float): return x
        if type(x) is np.ndarray:
            if x.dtype.hasobject or x.dtype.fields is not None:
                raise TypeError("No opaque/object solver array")
            raw_bytes+=x.nbytes
            if raw_bytes>4<<20: raise ValueError("Complete solver-return array byte cap")
            return {"kind":"ndarray","value":x}
        if isinstance(x,np.generic):
            if x.dtype.hasobject or x.dtype.fields is not None:
                raise TypeError("Opaque solver scalar")
            return {"kind":"numpy_scalar","value":x}
        if isinstance(x,dict) or type(x) in (tuple,list):
            oid=id(x)
            if oid in seen: return {"node_ref":seen[oid]}
            token=len(nodes);seen[oid]=token;nodes.append(None)
            typename=type(x).__module__+"."+type(x).__qualname__
            if isinstance(x,dict):
                items=[]
                for a,b in x.items():
                    items.append((walk(a,depth+1),walk(b,depth+1)))
                row={"kind":"mapping","python_type":typename,"items":tuple(items)}
            else:
                row={"kind":"sequence","python_type":typename,
                     "items":tuple(walk(y,depth+1) for y in x)}
            nodes[token]=row
            return {"node_ref":token}
        raise TypeError("Unsupported complete solver-return type: "+str(type(x)))
    root=walk(value)
    return {"schema":"natural400.scipy-return.complete-mapping.v1",
            "root":root,"nodes":tuple(nodes),"array_raw_bytes":raw_bytes,
            "all_mapping_items_not_vars":True,"no_semantic_fields_filtered":True}

def json_words(value):
    """Lossless public encoding, including NaN/Inf original bits and all array bytes."""
    if value is None or type(value) in (str,bool,int): return value
    if type(value) is float:
        raw=struct.pack("<d",value)
        return {"python_F64_hex":value.hex(),"raw_le_hex":raw.hex()}
    if type(value) is np.ndarray:
        raw=value.tobytes(order="C")
        return {"numpy_dtype":value.dtype.str,"shape":list(value.shape),
                "raw_c_order_hex":raw.hex(),"sha256":hashlib.sha256(raw).hexdigest()}
    if isinstance(value,np.generic):
        return {"numpy_scalar_dtype":value.dtype.str,"raw_hex":value.tobytes().hex()}
    if type(value) in (list,tuple):return [json_words(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k:json_words(v) for k,v in value.items()}
    raise TypeError("Unexpected public solver-return object")

class OneSolver:
    def __init__(self, linprog, meter):
        self.linprog=linprog;self.meter=meter
        self.attempted=0;self.returned=0;self.retained=0
        self.warning_rows=[];self.capture=None;self.raw=None;self.projected=None
        self.start=None;self.elapsed=None;self.failure=None
    def counts(self):
        return {"linprog_attempted":self.attempted,"linprog_returned":self.returned,
                "complete_result_retained":self.retained,"automatic_retries":0}
    def run(self, request):
        if self.attempted or self.returned or self.raw is not None:
            raise ValueError("Exactly one fixed LP; no solver retry")
        expected=build(request["feature_words"],request["labels"])
        # This reconstructs only the fixed 48x120 request, not a scientific forward.
        for name in ("c","A_ub","b_ub","phi_f64"):
            if (type(request[name]) is not np.ndarray or request[name].dtype != expected[name].dtype
                    or request[name].shape != expected[name].shape
                    or request[name].tobytes() != expected[name].tobytes()):
                raise ValueError("Complete original-coordinate LP request changed")
        if any(request[n]!=expected[n] for n in ("constraint_order","groups","bounds","method","options")):
            raise ValueError("Frozen LP geometry/options differ")
        self.meter.store.gate()
        self.attempted=1;self.start=time.monotonic()
        caught=[]
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                self.raw=self.linprog(request["c"],A_ub=request["A_ub"],b_ub=request["b_ub"],
                    bounds=request["bounds"],method=METHOD,options=dict(OPTIONS))
                self.elapsed=time.monotonic()-self.start;self.returned=1
                # No status/index/feasibility inspection before full projection.
                self.projected=projection(self.raw)
                self.capture=self.meter.snapshot("margin_LP_complete_raw_return",
                    {"complete_original_return":self.projected,"elapsed_seconds":self.elapsed,
                     "counts":self.counts(),
                     "native_stdout_stderr":"Complete child stdout.raw/stderr.raw retained by outer"},
                    completed_call={"role":"actual_scipy_return_before_any_semantic_inspection"})
                self.meter.major.append(self.capture)
                self.retained=1
            self.warning_rows=[{"category":w.category.__module__+"."+w.category.__name__,
                "message":str(w.message),"filename":w.filename,"lineno":w.lineno,
                "source_repr":repr(w.source)} for w in caught]
            result={"complete_projection":self.projected,"capture":self.capture,
                    "warnings":tuple(self.warning_rows),"elapsed_seconds":self.elapsed,
                    "counts":self.counts(),"request_method":METHOD,"options":dict(OPTIONS)}
            self.meter.keep("margin_LP_warnings_and_return_metadata",result)
            return result
        except BaseException as error:
            self.failure={"type":type(error).__name__,"message":str(error),
                          "solver_counts":self.counts(),
                          "elapsed_seconds":None if self.start is None else time.monotonic()-self.start}
            raise
        finally:
            self.warning_rows=[{"category":w.category.__module__+"."+w.category.__name__,
                "message":str(w.message),"filename":w.filename,"lineno":w.lineno,
                "source_repr":repr(w.source)} for w in caught]
            primary=sys.exc_info()[1]
            try:self.meter.keep("margin_LP_attempt_prefix",{
                "counts":self.counts(),"warnings":tuple(self.warning_rows),
                "failure":self.failure,"complete_capture":self.capture,
                "return_projection":self.projected,
                "raw_result_type":None if self.raw is None else type(self.raw).__module__+"."+type(self.raw).__qualname__})
            except BaseException as error:
                if primary is None:raise
                try:print("LP prefix retention also failed: "+repr(error),file=sys.stderr,flush=True)
                except BaseException:pass

    def inspect(self, feature_words, labels):
        if self.returned!=1 or self.retained!=1 or self.raw is None:
            raise ValueError("Actual complete solver return must precede inspection")
        raw=self.raw
        if not isinstance(raw,dict):raise TypeError("Actual SciPy mapping result")
        status=raw.get("status");success=raw.get("success")
        record={"raw_status":status,"raw_success":success,"raw_message":raw.get("message"),
                "raw_nit":raw.get("nit"),"raw_fun":raw.get("fun"),
                "full_original_capture":self.capture,"status_is_not_a_proof":True}
        marg=raw.get("ineqlin")
        marg=marg.get("marginals") if isinstance(marg,dict) else None
        valid_marg=(type(marg) is np.ndarray and marg.dtype==np.dtype("<f8")
                    and marg.shape==(48,) and bool(np.all(np.isfinite(marg))))
        record["dual_suggestion_available"]=valid_marg
        record["marginal_words"]=tuple(float(x).hex() for x in marg) if valid_marg else None
        record["raw_marginal_object"]=marg
        if type(status) is not int or status!=0 or success is not True:
            record.update(usable=False,reason="one_solver_return_did_not_report_success",
                          proposal=None,real_infeasibility_or_optimality_proven=False)
        else:
            proposal=expanded_words(raw.get("x"),feature_words,labels)
            record.update(usable=proposal["usable"],proposal=proposal,
                          reason=None if proposal["usable"] else proposal["reason"],
                          real_infeasibility_or_optimality_proven=False)
        return record
