#!/usr/bin/env python3
"""Frozen Laplace correction: 90-digit boundaries plus the original deterministic grid."""
import argparse,hashlib,itertools,json,math,platform,resource,signal,time,traceback
from decimal import Decimal,localcontext
from pathlib import Path
import renewal_reference as legacy
import renewal_reference_v2 as ref
import verify_renewal_v2_regression as regression

PROTOCOL_BLOB="a0ad54d973882a9b843ccd97b2db0de5795a642c"
SOURCE_BLOBS={
 "renewal_reference.py":"f86da7fdcb20d38844240b1882a36d458a77c72d",
 "renewal_reference_v2.py":"3dda28a95ec25d3a144a0fac9ca21b645e41ea56",
 "verify_renewal_v1.py":"fdc7c6012e1102e54549b8a02eed686db57a4b5f",
 "verify_renewal_v2_regression.py":"bc8357368c5a23898af9cbeb87b0921a8be8be19"}
RELATIVE_TOLERANCE=5e-14

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def save(p,v):Path(p).write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")
def timeout(signum,frame):raise TimeoutError("120-second total science cap")
def reference(v,mu,sigma,b,s):
 with localcontext() as ctx:
  ctx.prec=90
  v,mu,sigma,b,s=(Decimal.from_float(float(x)) for x in (v,mu,sigma,b,s))
  a=(mu-(mu*mu+2*sigma*sigma*s).sqrt())/(sigma*sigma)
  return (a*(b-v)).exp()/(s*(1-(a*b).exp()))

def run(output,protocol):
 started=time.perf_counter();stage=Path(__file__).parent;out=Path(output)
 if out.exists() and any(out.iterdir()):raise ValueError("output must be new")
 out.mkdir(parents=True,exist_ok=True)
 report=dict(schema="renewal-laplace-v2-boundary-and-regression-v1",complete=False,
  source_sha256=sha(__file__),protocol_sha256=sha(protocol),python=platform.python_version(),
  decimal_precision=90,relative_tolerance=RELATIVE_TOLERANCE,rows=[],failures=[],
  training_steps=0,model_calls=0,new_monte_carlo_paths=0,source_bindings={})
 oldhandler=signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,120)
 try:
  if blob(Path(protocol).read_bytes())!=PROTOCOL_BLOB:raise ValueError("protocol gate")
  for name,identity in SOURCE_BLOBS.items():
   p=stage/name
   if blob(p.read_bytes())!=identity:raise ValueError("frozen source gate: "+name)
   report["source_bindings"][name]=dict(bytes=p.stat().st_size,sha256=sha(p),git_blob=identity)
  for module,name in ((legacy,"renewal_reference.py"),(ref,"renewal_reference_v2.py"),(regression,"verify_renewal_v2_regression.py")):
   if Path(module.__file__).resolve()!=(stage/name).resolve():raise ValueError("source import location")
  oldsource=(stage/"verify_renewal_v1.py").read_text();newsource=(stage/"verify_renewal_v2_regression.py").read_text()
  begin='            for case, (mu, sigma, b, fraction, t) in enumerate(itertools.product('
  oldend='            for case, (mu, b, t) in enumerate(itertools.product((-1., 0., 1., 3.), (.5, 1.), (.5, 2.))):'
  newend='            # v2 numeric regression:'
  oldblock=oldsource[oldsource.index(begin):oldsource.index(oldend)]
  newblock=newsource[newsource.index(begin):newsource.index(newend)]
  if oldblock!=newblock:raise ValueError("original 324/9 deterministic loop changed")
  report["identical_deterministic_loop_sha256"]=hashlib.sha256(oldblock.encode()).hexdigest()
  cases=[(0.,-1.,1.,1.,1e-20)]
  cases.extend((.2,mu,sigma,1.,discount) for mu,sigma,discount in itertools.product(
   (-3.,-1.,-1e-8,0.,1e-8,1.,3.),(.35,1.),(1e-30,1e-20,1e-12,1e-6)))
  for index,values in enumerate(cases):
   expected=reference(*values);old=None;old_error=None
   try:
    old=legacy.count_mean_laplace(*values)
    if not math.isfinite(old):old_error="nonfinite "+repr(old);old=None
   except Exception as error:old_error=type(error).__name__+": "+str(error)
   actual=ref.count_mean_laplace(*values)
   if not math.isfinite(actual) or actual<=0:raise ArithmeticError("v2 must be finite and positive")
   with localcontext() as ctx:
    ctx.prec=90
    relative=abs(Decimal.from_float(actual)-expected)/expected
    old_relative=None if old is None else abs(Decimal.from_float(old)-expected)/expected
   passed=relative<=Decimal.from_float(RELATIVE_TOLERANCE)
   preserved=(actual==old) if values[1]>=0 else None
   if not passed or preserved is False:report["failures"].append(dict(case=index,relative_error=str(relative),nonnegative_branch_preserved=preserved))
   report["rows"].append(dict(case=index,voltage=values[0],drift=values[1],sigma=values[2],
    barrier=values[3],discount=values[4],legacy_value=old,legacy_error=old_error,
    legacy_relative_error=None if old_relative is None else str(old_relative),
    v2_value=actual,reference_decimal=str(expected),relative_error=str(relative),
    nonnegative_branch_exact=preserved,passed=passed))
  if len(report["rows"])!=57:raise AssertionError("57 boundaries")
  if not str(report["rows"][0]["legacy_error"]).startswith("ZeroDivisionError:"):raise AssertionError("legacy counterexample not reproduced")
  save(out/"boundary_partial.json",report)
  code=regression.run(out/"deterministic_regression",protocol)
  summary=json.loads((out/"deterministic_regression"/"summary.json").read_text())
  report["regression_summary"]=summary
  if code!=0 or not summary["complete"] or (summary["cases"],summary["laplace_cases"],summary["sampling_cases"])!=(324,9,0):
   raise AssertionError("original 324/9 v2 regression incomplete")
  for name,identity in SOURCE_BLOBS.items():
   if blob((stage/name).read_bytes())!=identity:raise AssertionError("frozen source changed")
  report["complete"]=not report["failures"] and all(r["passed"] for r in report["rows"])
 except Exception as error:
  report["complete"]=False;report["failure"]=type(error).__name__+": "+str(error);report["traceback"]=traceback.format_exc()
 finally:
  signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,oldhandler)
 report["elapsed_seconds"]=time.perf_counter()-started
 usage=resource.getrusage(resource.RUSAGE_SELF)
 report["process_cpu_seconds"]=usage.ru_utime+usage.ru_stime
 report["peak_rss_bytes"]=usage.ru_maxrss*1024
 save(out/"analysis.json",report)
 summary={k:v for k,v in report.items() if k not in ("rows","traceback")}
 summary.update(boundary_cases=len(report["rows"]),
  legacy_exceptions=sum(r["legacy_error"] is not None for r in report["rows"]),
  legacy_finite_relative_failures=sum(r["legacy_relative_error"] is not None and Decimal(r["legacy_relative_error"])>Decimal.from_float(RELATIVE_TOLERANCE) for r in report["rows"]),
  max_v2_relative_error=str(max((Decimal(r["relative_error"]) for r in report["rows"]),default=Decimal(0))),
  counterexample=report["rows"][0] if report["rows"] else None)
 save(out/"summary.json",summary)
 files=[dict(path=str(p.relative_to(out)),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(out.rglob("*")) if p.is_file()]
 save(out/"artifact-manifest.json",dict(schema="renewal-laplace-v2-manifest-v1",complete=report["complete"],files=files,
  source_sha256=report["source_sha256"],protocol_sha256=report["protocol_sha256"]))
 print(json.dumps({k:summary.get(k) for k in ("complete","boundary_cases","legacy_exceptions",
  "legacy_finite_relative_failures","max_v2_relative_error","elapsed_seconds","failure")}),flush=True)
 return 0 if report["complete"] else 4

if __name__=="__main__":
 parser=argparse.ArgumentParser()
 parser.add_argument("--output",required=True);parser.add_argument("--protocol",required=True)
 args=parser.parse_args();raise SystemExit(run(args.output,args.protocol))
