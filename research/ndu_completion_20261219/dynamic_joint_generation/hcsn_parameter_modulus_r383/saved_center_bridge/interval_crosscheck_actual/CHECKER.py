import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import types
from decimal import Decimal, localcontext
from fractions import Fraction as Q

for name, limit in (("CPU", (60, 65)), ("AS", (536870912, 536870912)),
                    ("FSIZE", (4194304, 4194304)), ("NOFILE", (64, 64)), ("CORE", (0, 0))):
    resource.setrlimit(getattr(resource, "RLIMIT_"+name), limit)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.umask(0o077)
begun = time.monotonic()
root = Path("/tmp/ndu-r384-interval-crosscheck-282018-v1")
if root.exists():
    raise ValueError("fresh crosscheck directory required")
root.mkdir(mode=0o700)
incoming = sys.stdin.buffer.read(65537)
if len(incoming) > 65536:
    raise ValueError("input cap")
spec = json.loads(incoming)
body = spec["module"].encode("utf-8")
source = sys.orig_argv[-1].encode("utf-8")
pin = lambda raw: dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
if pin(body) != spec["module_pin"] or pin(source) != spec["checker_pin"]:
    raise ValueError("exact source binding")
def save(name, raw):
    if len(raw) > 4194304:
        raise ValueError("output cap")
    fd = os.open(root/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("no write progress")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    if (root/name).read_bytes() != raw:
        raise ValueError("full output readback")
    return pin(raw)
def export(value):
    if type(value) is Q:
        return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))
    if type(value) is dict:
        return {key: export(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [export(item) for item in value]
    return value
def encoded(value):
    return (json.dumps(export(value), sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
save("SOURCE_MODULE.py", body)
save("CHECKER.py", source)
binary = Path(sys.executable).resolve()
binary_before = pin(binary.read_bytes())
trace = dict(schema="hepta.interval-crosscheck.actual-trace.v1", cases=[], first_error=None)
result = dict(schema="hepta.interval-crosscheck.actual-result.v1", status="STARTED",
              module=pin(body), checker=pin(source), interpreter_path=str(binary),
              interpreter_before=binary_before, decimal_precision=220,
              oracle_scope="finite numerical Decimal crosschecks; not a uniform transcendental proof",
              planned_cases=48, started=0, completed=0, passed=0, failed=0,
              actual_model_calls=0, actual_private_input_reads=0, actual_provider_calls=0)
module = types.ModuleType("checked_residual_intervals")
try:
    exec(compile(body, str(root/"SOURCE_MODULE.py"), "exec"), module.__dict__)
    def dec(q):
        return Decimal(q.numerator)/Decimal(q.denominator)
    def invoke(name, call, values, oracle, exact=None):
        row = dict(name=name, status="STARTED", interval_work={})
        trace["cases"].append(row)
        result["started"] += 1
        g = module.Grid(row["interval_work"], 160)
        try:
            band = call(g)
            row["band"] = band
            observations = []
            for value in values:
                reference = oracle(dec(value))
                observations.append(dict(input=value, reference=str(reference)))
                if not dec(band[0]) <= reference <= dec(band[1]):
                    raise AssertionError("independent numerical oracle outside interval")
            row["oracle"] = observations
            if exact is not None:
                if not band[0] <= exact <= band[1]:
                    raise AssertionError("exact rational outside interval")
                row["exact_rational_check"] = exact
            row["status"] = "PASS"
            result["passed"] += 1
            return band
        except BaseException as error:
            row.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error)))
            result["failed"] += 1
            raise
        finally:
            if row["status"] == "PASS":
                g.finish()
            else:
                row["interval_work"].update(status="FAILED", work=g.metadata())
            result["completed"] += 1
    with localcontext() as context:
        context.prec = 220
        for q in (Q(0), Q(1,1<<64), Q(1,2), Q(1), Q(159), Q(160), Q(161)):
            invoke("exp-point:"+str(q), lambda g,q=q:g.exp_minus(g.point(q)),
                   (q,), lambda x:(-x).exp(), Q(1) if q == 0 else None)
        for a,b in ((Q(0),Q(1)),(Q(159),Q(161)),(Q(1,3),Q(2,3))):
            invoke("exp-band:"+str((a,b)), lambda g,a=a,b=b:g.exp_minus((a,b)),
                   (a,(a+b)/2,b), lambda x:(-x).exp())
        values = (Q(-160),Q(-1),-Q(1,1<<64),Q(0),Q(1,1<<64),Q(1),Q(160))
        for q in values:
            invoke("sigmoid:"+str(q), lambda g,q=q:g.sigmoid(g.point(q)),
                   (q,), lambda x:Decimal(1)/(1+(-x).exp()), Q(1,2) if q == 0 else None)
        for q in values:
            invoke("tanh:"+str(q), lambda g,q=q:g.tanh(g.point(q)),
                   (q,), lambda x:(1-(-2*x).exp())/(1+(-2*x).exp()), Q(0) if q == 0 else None)
        for q in (Q(-1),Q(-1,10000),-Q(1,1<<64),Q(0),Q(1,1<<64),Q(1,10000),Q(1)):
            invoke("phi:"+str(q), lambda g,q=q:g.phi(g.point(q)), (q,),
                   lambda x:Decimal(1) if not x else (1-(-x).exp())/x,
                   Q(1) if q == 0 else None)
        for a,b in ((Q(1,4),Q(1,4)),(Q(1),Q(1)),(Q(4),Q(4)),
                    (Q(1,3),Q(1,3)),(Q(1,4),Q(4)),(Q(1,1000000),Q(1,1000))):
            invoke("inverse-root:"+str((a,b)), lambda g,a=a,b=b:g.inverse_sqrt((a,b)),
                   (a,(a+b)/2,b), lambda x:Decimal(1)/x.sqrt())
        for i, intervals in enumerate((((Q(-2),Q(3)),(Q(0),Q(0)),(Q(1,3),Q(2,3))),
                                      ((Q(-1,7),Q(1,7)),)*3,
                                      ((Q(0),Q(0)),)*3)):
            weights, bias = (Q(-3),Q(0),Q(2)), Q(1,7)
            corners = tuple(bias+sum(w*x for w,x in zip(weights, point))
                            for point in itertools.product(*intervals))
            band = invoke("signed-affine:"+str(i),
                          lambda g,v=intervals:g.affine(weights,bias,v), corners, lambda x:x)
            if not band[0] <= min(corners) <= max(corners) <= band[1]:
                raise AssertionError("exact exhaustive corner range")
        invoke("outward-negative", lambda g:g.out(Q(-1,3),Q(1,7)),
               (Q(-1,3),Q(1,7)), lambda x:x)
        invoke("clamp-cross-domain", lambda g:g.clamp((Q(-3),Q(4)),Q(-1),Q(1)),
               (Q(-1),Q(0),Q(1)), lambda x:x)
        refusals = (
            ("divide-zero",lambda g:g.over(g.point(Q(1)),(Q(-1),Q(1)))),
            ("negative-exp-domain",lambda g:g.exp_minus((Q(-1),Q(0)))),
            ("phi-domain",lambda g:g.phi((Q(-2),Q(0)))),
            ("inverse-root-zero",lambda g:g.inverse_sqrt((Q(0),Q(1)))),
            ("precision-domain",lambda g:module.Grid({},127)),
            ("inexact-number",lambda g:g.point(0.5)))
        for name, call in refusals:
            row=dict(name=name,status="STARTED",interval_work={})
            trace["cases"].append(row)
            result["started"] += 1
            g=module.Grid(row["interval_work"],160)
            try:
                call(g)
            except module.EnclosureRefusal as error:
                row.update(status="EXPECTED_REFUSAL",type=type(error).__name__,message=str(error))
                result["passed"] += 1
            else:
                result["failed"] += 1
                raise AssertionError("expected exact domain refusal")
            finally:
                row["interval_work"]["work"]=g.metadata()
                result["completed"] += 1
    if not result["started"] == result["completed"] == result["passed"] == 48:
        raise AssertionError("complete original 48 crosschecks")
    if "torch" in sys.modules:
        raise AssertionError("unexpected model library")
    result["status"]="PASS"
except BaseException as error:
    result["status"]="FAILED"
    trace["first_error"]=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
finally:
    result["interpreter_after"]=pin(binary.read_bytes())
    if result["interpreter_after"] != binary_before:
        result["status"]="FAILED"
        result["identity_error"]="interpreter changed"
    result["source_after"]=pin((root/"SOURCE_MODULE.py").read_bytes())
    if result["source_after"] != spec["module_pin"]:
        result["status"]="FAILED"
        result["source_identity_error"]="source changed"
    result["elapsed_seconds"]=time.monotonic()-begun
    result["max_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["trace"]=save("TRACE.json",encoded(trace))
    result["first_error"]=trace["first_error"]
    result_pin=save("RESULT.json",encoded(result))
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps(dict(status=result["status"],directory=str(root),result=result_pin,
                          trace=result["trace"],started=result["started"],passed=result["passed"],
                          first_error=trace["first_error"]),sort_keys=True),flush=True)
raise SystemExit(0 if result["status"]=="PASS" else 1)
