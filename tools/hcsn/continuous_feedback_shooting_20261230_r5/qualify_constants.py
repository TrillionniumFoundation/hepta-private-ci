"""Fixed three-constant qualification; no financial-field execution."""
import argparse, ctypes, hashlib, json, os, resource, sys, time, traceback, uuid
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path
if __package__:
    from .core import Budget, solve, query
else:
    from core import Budget, solve, query
POINTS=(F(0),F(1,2),F(17,20),F(16))

def serial(value):
    if isinstance(value,F): return str(value)
    if hasattr(value,"items"):
        return {str(k):serial(v) for k,v in value.items() if k!="budget"}
    if isinstance(value,(list,tuple)): return [serial(v) for v in value]
    return value

def endpoint(value):
    sign,mantissa,exponent,bits=value
    if bits<0: raise ArithmeticError("Nonfinite interval endpoint")
    out=F(-mantissa if sign else mantissa)
    return out*(1<<exponent) if exponent>=0 else out/F(1<<(-exponent))

def bounds(value):
    return tuple(endpoint(v) for v in value._mpi_)

def ivf(iv,value):
    value=F(value)
    return iv.mpf(value.numerator)/value.denominator

def closed_reference(iv,constant,x):
    alpha=ivf(iv,F(5,32)*constant)
    k=iv.sqrt(alpha*alpha+ivf(iv,F(25,8)))
    xx=ivf(iv,x)
    z=k*(16-xx)
    positive,negative=iv.exp(z),iv.exp(-z)
    sh,ch=(positive-negative)/2,(positive+negative)/2
    den=(iv.exp(k*16)-iv.exp(-k*16))/2
    factor=iv.exp(-alpha*xx)
    return bounds(factor*sh/den),bounds(-factor*(alpha*sh+k*ch)/den)

def limits():
    if sys.platform!="linux": raise RuntimeError("Linux resource accounting required")
    affinity=sorted(os.sched_getaffinity(0))
    if not affinity: raise RuntimeError("No admissible CPU")
    os.sched_setaffinity(0,{affinity[0]})
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU,(200,210))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024*1024,64*1024*1024))
    return {"affinity":sorted(os.sched_getaffinity(0)),
            "RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
            "RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "RLIMIT_FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "numeric_library_imported_before_limits":"mpmath" in sys.modules}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    parser.add_argument("--source-commit",required=True)
    args=parser.parse_args()
    if len(args.source_commit)!=40 or any(c not in "0123456789abcdef" for c in args.source_commit):
        parser.error("Full fixed source commit required")
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    result={"schema":"hepta.hcsn.positive-shooting.constants.v1",
            "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
            "source_commit":args.source_commit,"scope":"Three constant fields; finite-domain values and state derivatives only",
            "scientific_financial_calls":0,"training_calls":0,"monte_carlo_paths":0,
            "reference_call_attempts":0,"reference_calls_completed":0,
            "query_attempts":0,"queries_completed":0,"invalid_query_attempts":0,
            "status":"started","accepted":False,"cases":[],"checks":[]}
    budget=None
    def query_event(kind,record):
        with (output/"QUERIES.jsonl").open("a",encoding="utf-8") as handle:
            handle.write(json.dumps({"kind":kind,"record":serial(record)},allow_nan=False)+"\n")
    def recorded_query(solution,x,kind="valid"):
        name="invalid_query_attempts" if kind=="invalid" else "query_attempts"
        result[name]+=1
        identity={"kind":kind,"index":result[name],"input":repr(x)}
        query_event("started",identity)
        try:
            row=query(solution,x)
        except Exception as error:
            query_event("failed",{**identity,"error_type":type(error).__name__,"error":str(error)})
            raise
        if kind=="valid": result["queries_completed"]+=1
        query_event("completed",{**identity,"result":row})
        return row
    def record_hook(kind,record):
        if kind in ("step_started","step_completed"):
            with (output/"STEPS.jsonl").open("a",encoding="utf-8") as handle:
                handle.write(json.dumps({"kind":kind,"record":serial(record)},allow_nan=False)+"\n")
        temporary=output/"CURRENT_STEP.tmp"
        temporary.write_text(json.dumps({"kind":kind,"record":serial(record)},allow_nan=False)+"\n",encoding="utf-8")
        temporary.replace(output/"CURRENT_STEP.json")
    try:
        result["resource_limits"]=limits()
        import mpmath
        if mpmath.__version__!="1.3.0": raise RuntimeError("Pinned mpmath 1.3.0 required")
        if (sys.float_info.radix,sys.float_info.mant_dig,sys.float_info.rounds)!=(2,53,1):
            raise RuntimeError("Declared binary64 environment required")
        libc=ctypes.CDLL(None)
        libc.fegetround.argtypes=()
        libc.fegetround.restype=ctypes.c_int
        if libc.fegetround()!=0: raise RuntimeError("Actual round-to-nearest mode required")
        mpmath.iv.dps=90
        result["versions"]={"python":sys.version,"mpmath":mpmath.__version__}
        budget=Budget(seconds=180,record_hook=record_hook)
        for constant in (F(-1),F(0),F(1)):
            pieces=[{"left":"0","right":"16","coefficients":[str(constant)]+["0"]*20}]
            case_start=time.perf_counter()
            rows=[]
            case={"constant":constant,"queries":rows,"status":"started","accepted":False,
                  "C1_connections":False,"exact_integrals":False}
            result["cases"].append(case)
            solution=solve(pieces,F(0),budget)
            case["solution"]=solution
            for x in POINTS:
                row=recorded_query(solution,x)
                rows.append(row)
                result["reference_call_attempts"]+=1
                ref_identity={"constant":str(constant),"x":str(x),"index":result["reference_call_attempts"]}
                query_event("reference_started",ref_identity)
                vu,du=closed_reference(mpmath.iv,constant,x)
                result["reference_calls_completed"]+=1
                query_event("reference_completed",{**ref_identity,"value":vu,"derivative":du})
                ev=max(abs(F(row["value"])-v) for v in vu)
                ed=max(abs(F(row["derivative"])-v) for v in du)
                row.update({"reference_value":vu,"reference_derivative":du,
                            "reference_value_error_upper":ev,"reference_derivative_error_upper":ed})
                row["passed"]=(row["numeric_value_error"]<=F(1,10**13)
                               and row["numeric_derivative_error"]<=F(1,10**13)
                               and ev<=row["numeric_value_error"]
                               and ed<=row["numeric_derivative_error"])
            connected=all(a["x_left"]==b["x_right"] and a["r_end"]==b["r"][0]
                          and a["s_end"]==b["s"][0]
                          for a,b in zip(solution["steps"],solution["steps"][1:]))
            exact_integrals=all((j+1)*r["r"][j+1]==(r["x_right"]-r["x_left"])*r["s"][j]
                                for r in solution["steps"] for j in range(49))
            case.update(status="completed",C1_connections=connected,exact_integrals=exact_integrals,
                        seconds=time.perf_counter()-case_start,
                        accepted=connected and exact_integrals and all(r["passed"] for r in rows))
            if not case["accepted"]:
                raise ArithmeticError("Original constant-case value/derivative gate failed")
        before=recorded_query(solution,F(1,2))
        pieces[0]["coefficients"][0]="123"
        after=recorded_query(solution,F(1,2))
        alias_ok=(before["value"].hex()==after["value"].hex()
                  and before["derivative"].hex()==after["derivative"].hex()
                  and before["numeric_value_error"]==after["numeric_value_error"])
        try: solution["denominator"]=F(1)
        except TypeError: immutable=True
        else: immutable=False
        try: solution["steps"][0]["r"]=(F(1),)
        except TypeError: nested_immutable=True
        else: nested_immutable=False
        count_before=dict(budget.counts)
        invalid=[]
        for bad in (True,complex(1,0),float("nan"),float("inf"),-1,17):
            try: recorded_query(solution,bad,"invalid")
            except (TypeError,ValueError,OverflowError): invalid.append(True)
            else: invalid.append(False)
        result["checks"]=[
            {"name":"three_constants_twelve_value_derivative_gates","passed":all(c["accepted"] for c in result["cases"])},
            {"name":"exact_integral_C1_connections","passed":all(c["exact_integrals"] and c["C1_connections"] for c in result["cases"])},
            {"name":"owned_immutable_representation","passed":alias_ok and immutable and nested_immutable},
            {"name":"invalid_inputs_before_count","passed":all(invalid) and budget.counts==count_before},
            {"name":"fixed_step_query_counts","passed":budget.counts["steps"]==384 and budget.counts["queries"]==14
             and result["query_attempts"]==result["queries_completed"]==14
             and result["invalid_query_attempts"]==6
             and result["reference_call_attempts"]==result["reference_calls_completed"]==12}]
        result["accepted"]=all(x["passed"] for x in result["checks"])
        result["status"]="accepted" if result["accepted"] else "rejected"
    except Exception as error:
        result["status"]="failed"
        for case in result["cases"]:
            if case["status"]=="started": case["status"]="failed"
        result["failure"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    finally:
        result["accepted"]=result["status"]=="accepted" and result["accepted"]
        result["seconds_before_final_artifacts"]=time.perf_counter()-started
        result["counts"]=dict(budget.counts) if budget is not None else {}
        result["counter_semantics"]="admitted work reserved before arithmetic; not necessarily completed on failure"
        result["peak_child_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["source_sha256"]={name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
                                 for name in ("core.py","qualify_constants.py")}
        result["arithmetic_scope"]="Fraction polynomials and residuals; mpmath.iv 90-digit analytic constant reference"
        result["limitations"]=["No financial field consumed","No parameter gradients","No reset or half-line value qualified",
                               "No speed advantage, training or new data claim",
                               "No real differentiability claim for a discrete binary64 mapping"]
        if budget is not None:
            (output/"RUN_PROGRESS.json").write_text(json.dumps(serial({"runs":budget.runs,"rejections":budget.rejections}),allow_nan=False)+"\n",encoding="utf-8")
        (output/"RESULTS.json").write_text(json.dumps(serial(result),indent=2,allow_nan=False)+"\n",encoding="utf-8")
        summary={k:v for k,v in result.items() if k!="cases"}
        summary["cases"]=[{k:v for k,v in c.items() if k!="solution"} for c in result["cases"]]
        (output/"SUMMARY.json").write_text(json.dumps(serial(summary),indent=2,allow_nan=False)+"\n",encoding="utf-8")
        receipt={"execution_id":result["execution_id"],"source_commit":args.source_commit,
                 "accepted":result["accepted"],"child_seconds_through_artifacts":time.perf_counter()-started,
                 "files":{p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
                          for p in sorted(output.iterdir()) if p.is_file()}}
        (output/"FINAL_RECEIPT.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"execution_id":result["execution_id"],"accepted":result["accepted"],"status":result["status"],
                      "seconds_before_final_artifacts":result["seconds_before_final_artifacts"],"counts":result["counts"]}))
    return 0 if result["accepted"] else 1
if __name__=="__main__":
    raise SystemExit(main())
