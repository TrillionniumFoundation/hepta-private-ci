"""One frozen interval-input chain qualification, using sealed point proposals."""
import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time


class Deadline(BaseException):
    pass


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def read_exact(path,pin):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular pinned file required: "+path.name)
    raw=path.read_bytes()
    if identity(raw)!={k:pin[k] for k in ("bytes","sha256")}:
        raise ValueError("exact identity mismatch: "+path.name)
    return raw


def main():
    began=time.perf_counter()
    parser=argparse.ArgumentParser()
    for key in ("freeze-sha256","sealed-candidate","historical-reference","output"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args();here=Path(__file__).resolve().parent
    if not __debug__:
        raise ValueError("qualification assertions must be enabled")
    raw=(here/"SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=args.freeze_sha256:
        raise ValueError("explicit chain source freeze")
    freeze=json.loads(raw)
    expected={"interval_law.py","interval_node.py","chain_cases.py","qualify_chain.py",
        "BASIS_PINS.json","PLAN_AND_PROOF_ZH.md",
        "basis/exact_law.py","basis/directed_decimal.py","basis/unscaled_jvp_v2.py"}
    if freeze["schema"]!="hepta.fixed-policy-chain-interval.source.v1" or set(freeze["files"])!=expected:
        raise ValueError("closed chain source membership")
    before={name:identity(read_exact(here/name,pin)) for name,pin in freeze["files"].items()}
    pins=json.loads((here/"BASIS_PINS.json").read_bytes())
    input_paths={"sealed_candidate":Path(args.sealed_candidate),"historical_reference":Path(args.historical_reference)}
    inputs={name:read_exact(path,pins[name]) for name,path in input_paths.items()}
    input_before={name:identity(body) for name,body in inputs.items()}
    candidate,historical=json.loads(inputs["sealed_candidate"]),json.loads(inputs["historical_reference"])
    name="three_stages_fixed_total_time"
    sealed=next(row for row in candidate["scalar_cases"] if row["name"]==name)
    old=next(row for row in historical["scalar_cases"] if row["name"]==name)
    output=Path(args.output);descriptor=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    rows=[];algebra=[];work_objects=[];fatal=None;work_type=None
    def deadline(signum,frame):
        raise Deadline("60-second qualification deadline; no retry")
    signal.signal(signal.SIGALRM,deadline);signal.alarm(60)
    try:
        sys.path.insert(0,str(here))
        sys.path.insert(0,str(here/"basis"))
        from interval_law import ChainWork
        from interval_node import ChainBound
        from chain_cases import fixed_chain,zero_rate_boundary,wide_input_rejection,algebraic_cases
        work_type=ChainWork
        jobs=[
            ("fixed_original_chain",lambda w,p:fixed_chain(sealed,old,w,p)),
            ("zero_rate_boundary",lambda w,p:zero_rate_boundary(w)),
            ("wide_input_rejection",lambda w,p:wide_input_rejection(w))]
        for label,function in jobs:
            work=ChainWork();row={"name":label,"passed":False,"progress":{}}
            work_objects.append(work);rows.append(row)
            try:
                row["result"]=function(work,row["progress"]);row["passed"]=True
            except ChainBound as error:
                row.update(error_type=type(error).__name__,reason=error.reason,
                    partial_record=error.record,work_at_error=error.work_after)
            except Exception as error:
                row.update(error_type=type(error).__name__,error=str(error))
            finally:
                row["work"]=asdict(work)
        algebraic_cases(algebra)
    except BaseException as error:
        fatal={"type":type(error).__name__,"error":str(error)}
    finally:
        signal.alarm(0)
        after={};input_after={};recheck_error=None
        try:
            after={name:identity((here/name).read_bytes()) for name in freeze["files"]}
            input_after={name:identity(path.read_bytes()) for name,path in input_paths.items()}
        except Exception as error:
            recheck_error={"type":type(error).__name__,"error":str(error)}
        work_rows=[asdict(work) for work in work_objects]+[asdict(row["work"]) for row in algebra]
        totals={} if work_type is None else {key:sum(row[key] for row in work_rows) for key in asdict(work_type())}
        serialized_algebra=[dict(row,work=asdict(row["work"])) for row in algebra]
        expected_work={"law_attempts":10,"law_completed":10,"node_enclosure_attempts":8,
            "accepted_node_enclosures":7,"rejected_node_enclosures":1,"interrupted_node_enclosures":0,
            "pair_terms":22,"same_child_cancellations":8,"zero_probability_pair_visits":2,
            "square_enclosures":22,"rational_word_conversions":188,"child_interval_checks":36,
            "guard_h_evaluations":8,"guard_jvp_evaluations":7}
        counts_match=all(totals.get(k)==v for k,v in expected_work.items())
        passed=(fatal is None and recheck_error is None and len(rows)==3 and len(algebra)==2
            and all(row["passed"] for row in rows+serialized_algebra) and counts_match
            and before==after and input_before==input_after)
        result={"schema":"hepta.fixed-policy-chain-interval.qualification.v1","passed":passed,
            "source_freeze_sha256":args.freeze_sha256,"source_before":before,"source_after":after,
            "input_before":input_before,"input_after":input_after,"recheck_error":recheck_error,
            "environment":{"python":platform.python_version(),"platform":platform.platform()},
            "enclosure_cases":rows,"algebraic_cases":serialized_algebra,"work":totals,
            "predeclared_work":expected_work,"fatal":fatal,"deadline_seconds":60,
            "elapsed_seconds":time.perf_counter()-began,"automatic_retry":False,
            "new_point_proposal_inverse_solves":0,"new_reference_inverse_solves":0,
            "reused_sealed_point_proposals":6,"declared_algebraic_point_proposals":2,
            "new_model_calls":0,"native_calls":0,"owner_calls":0,"hia_calls":0,
            "chain_certificate_scope":"fixed_declared_policy_and_leaf_enclosures",
            "bellman_optimality_claimed":False,"policy_argmax_derivative_claimed":False,
            "conditional_law_calibration_claimed":False}
        body=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(body);stream.flush();os.fsync(stream.fileno())
    print(json.dumps({"passed":passed,"result_identity":identity(body),"work":totals,
        "elapsed_seconds":result["elapsed_seconds"],"fatal":fatal},sort_keys=True))
    if not passed:
        raise SystemExit(1)


if __name__=="__main__":
    main()
