"""Frozen finite portfolio qualification entry; no model or network access."""
import argparse
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
from retention import RetainedOutput, error_record

sys.dont_write_bytecode = True
FILE_CAP = 4 * 1024 * 1024
TOTAL_CAP = 24 * 1024 * 1024


def identity(path):
    raw = path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",required=True)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, Path(args.out)
    expected = {}
    writer = RetainedOutput(output)
    retained = writer.retained
    report = {"schema":"ndu.fixed-joint-portfolio-qualification.v1","status":"STARTED",
              "case_started":0,"case_completed":0,"cases":[],"current_case":None,
              "primary_error":None,"integrity_errors":[],"retention_errors":[],
              "partial_case":None,"source_before":{},"source_after":{},
              "model_calls":0,"training_updates":0,"nominal_law_learning":False,
              "full_multimodal_joint_law_calibration":False,"scientific_retries":0}
    current = None
    output_created = False
    started = time.monotonic()
    write = writer.write
    try:
        output.mkdir(parents=False,exist_ok=False)
        output_created = True
        freeze_path=source/"SOURCE_FREEZE.json"
        freeze=json.loads(freeze_path.read_text())
        report["freeze_before"]=identity(freeze_path)
        expected=freeze["files"]
        for name,want in expected.items():
            if Path(name).name!=name or (source/name).is_symlink():
                raise ValueError("ordinary frozen source basename required")
            actual=identity(source/name)
            report["source_before"][name]=actual
            if actual!=want:
                raise ValueError("source identity mismatch: "+name)
        menu=json.loads((source/"FIXED_PORTFOLIOS.json").read_text())
        if len(menu["cases"])!=6 or menu["risk_bits"]!=112 or menu["grid_bits"]!=40:
            raise ValueError("fixed menu identity/cardinality")
        from portfolio_reference import Portfolio
        from portfolio_checks import verify
        write("START.json",{"argv":sys.argv,"python":sys.version,"executable":sys.executable,
                            "source_before":report["source_before"],"freeze":report["freeze_before"]})
        finals=[]
        for case in menu["cases"]:
            current=None
            report["current_case"]=case["id"]
            report["case_started"]+=1
            current=Portfolio(case)
            result=current.run()
            result_pin=write(case["id"]+".result.json",result)
            audit=verify(case,result)
            audit_pin=write(case["id"]+".audit.json",audit)
            final=result["evaluations"][result["final_evaluation"]]
            summary={"id":case["id"],"status":result["status"],"passed":audit["passed"],
                     "result":result_pin,"audit":audit_pin,"checks":audit["check_count"],
                     "accepted_updates":result["accepted_updates"],"risk_calls":result["completed_risk_calls"],
                     "returned_isqrt_calls":result["returned_isqrt_calls"],"alpha":final["alpha"],
                     "value_interval":final["value_interval"],"gap_upper":final["global_value_gap_upper"],
                     "distance_squared_upper":final["optimal_alpha_distance_squared_upper"]}
            report["cases"].append(summary)
            report["case_completed"]+=1
            finals.append(summary)
            if not audit["passed"]:
                raise ArithmeticError("portfolio qualification failed: "+case["id"])
        a,b=finals[4:6]
        aa,bb=list(map(Q,a["alpha"])),list(map(Q,b["alpha"]))
        mirrored_distance=sum((left-right)**2 for left,right in zip(aa,reversed(bb)))
        mirror_bound=4*(Q(a["gap_upper"])+Q(b["gap_upper"]))/Q(1,8)
        cross={"reversed_cost_direction":aa[0]>Q(1,2) and bb[0]<Q(1,2),
               "mirror_distance_squared":str(mirrored_distance),"mirror_bound":str(mirror_bound),
               "mirror_within_global_gap_bounds":mirrored_distance<=mirror_bound}
        report["cross_case_checks"]=cross
        if not cross["reversed_cost_direction"] or not cross["mirror_within_global_gap_bounds"]:
            raise ArithmeticError("predeclared joint-cost reflection relation failed")
        report["current_case"]=None
    except BaseException as error:
        report["primary_error"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        if current is not None:
            report["partial_case"]={"id":report["current_case"],"evaluations":current.evaluations,"moves":current.moves,
                "arithmetic_after_last_completed_record_unknown":any(x["status"]!="COMPLETE" for x in current.evaluations)}
    finally:
        for name,want in expected.items():
            try:
                actual=identity(source/name)
                report["source_after"][name]=actual
                if (source/name).is_symlink() or actual!=want:
                    raise ValueError("source changed")
            except BaseException as error:
                report["integrity_errors"].append({"name":name,"type":type(error).__name__,"message":str(error)})
        try:
            if report.get("freeze_before")!=identity(source/"SOURCE_FREEZE.json"):
                raise ValueError("freeze changed")
        except BaseException as error:
            report["integrity_errors"].append({"name":"SOURCE_FREEZE.json","type":type(error).__name__,"message":str(error)})
        report["elapsed_seconds"]=time.monotonic()-started
        report["retained_before_result"]=dict(retained)
        report["retention_before_result"]=writer.snapshot()
        report["risk_calls_in_completed_cases"]=sum(c["risk_calls"] for c in report["cases"])
        report["isqrt_calls_in_completed_cases"]=sum(c["returned_isqrt_calls"] for c in report["cases"])
        report["passed"]=(report["primary_error"] is None and not report["integrity_errors"]
                          and report["case_completed"]==6 and all(c["passed"] for c in report["cases"]))
        report["status"]="PASS_FINITE_JOINT_PORTFOLIOS" if report["passed"] else "FAILED_OR_UNRESOLVED"
        report["phase"]="BEFORE_RESULT_FILE_WRITE"
        result_pin=None
        try:
            if not output_created:
                raise RuntimeError("new output directory not created")
            result_pin=write("RESULT.json",report)
        except BaseException as error:
            report["passed"]=False
            report["status"]="FAILED_FINAL_RETENTION"
            report["retention_errors"].append(error_record("RESULT.json",error))
        primary=None if report["primary_error"] is None else {k:str(v)[:1800] for k,v in report["primary_error"].items()}
        try:
            if not output_created:
                raise RuntimeError("new output directory not created")
            write("FINAL.json",{"schema":"ndu.fixed-joint-portfolio-final.v2",
                               "phase":"BEFORE_FINAL_FILE_AND_STDOUT",
                               "passed":report["passed"],"status":report["status"],"result":result_pin,
                               "full_result_retained":result_pin is not None,
                               "retained_before_final":dict(retained),
                               "retention_before_final":writer.snapshot(),
                               "primary_error":primary,"integrity_errors":report["integrity_errors"],
                               "retention_errors":report["retention_errors"]})
        except BaseException as error:
            report["passed"]=False
            report["status"]="FAILED_FINAL_RETENTION"
            report["retention_errors"].append(error_record("FINAL.json",error))
        footer={"passed":report["passed"],"status":report["status"],"case_started":report["case_started"],
                "case_completed":report["case_completed"],"risk_calls_in_completed_cases":report["risk_calls_in_completed_cases"],
                "isqrt_calls_in_completed_cases":report["isqrt_calls_in_completed_cases"],"retained":retained,
                "retention_after_final":writer.snapshot(),"primary_error":primary,
                "integrity_errors":report["integrity_errors"],"retention_errors":report["retention_errors"],
                "outer_exit_and_dual_EOF_required":True}
        footer_raw=json.dumps(footer,sort_keys=True,allow_nan=False)
        if len(footer_raw.encode())>65535:
            report["passed"]=False
            report["status"]="FAILED_FINAL_RETENTION"
            footer_raw=json.dumps({"passed":False,"status":report["status"],
                "error":"final stream exceeded declared bound","full_footer_retained":False,
                "full_footer_bytes":len(footer_raw.encode()),
                "full_footer_sha256":hashlib.sha256(footer_raw.encode()).hexdigest(),
                "case_started":report["case_started"],"case_completed":report["case_completed"],
                "primary_error":primary,"retention_errors":report["retention_errors"]},sort_keys=True)
        print(footer_raw,flush=True)
    return 0 if report["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
