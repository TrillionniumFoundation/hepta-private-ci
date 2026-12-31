"""Twenty predeclared pure-rational cases. SOURCE_ONLY until a separate approval."""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import time
import traceback
from shared_capture_conditional_selector_v1.conditional_law import CellLaw
from shared_capture_copy_catalog_v1.copy_catalog import all_plans
from shared_capture_copy_catalog_v1.copy_graph import terminal_ticks
from .prefix_bounds import prefix_bounds,copy_replacements
from .choice_contract import Unsupported,SCALE

def fixture(videos, image=Fraction(1,3)):
    videos = tuple(tuple(row) for row in videos)
    names = tuple("fixture-"+str(i) for i in range(len(videos)))
    return CellLaw("a"*64,"excluded-query",0,names,image,videos,(image,)*len(videos))

def f(record):
    return Fraction(int(record["numerator"]),int(record["denominator"]))

def source_check(root, freeze):
    rows = []
    for item in freeze["files"]:
        raw = (root/item["relative_path"]).read_bytes()
        if len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:
            raise ValueError("frozen active source: "+item["relative_path"])
        rows.append(item)
    for item in freeze["basis"]:
        raw = Path(item["path"]).read_bytes()
        if len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:
            raise ValueError("frozen source dependency")
    return rows

def run(report, save):
    plans = all_plans()
    z,o,h = Fraction(0),Fraction(1),Fraction(1,2)
    def check(name,passed,details):
        report["records"].append({"name":name,"kind":"positive","passed":bool(passed),"details":details})
        save()
        if not passed: raise AssertionError(name)
    def positive(name,law,keys):
        value = prefix_bounds(law,plans)
        check(name,value["retained_keys"]==keys and len(value["coverage"])==15,value)
        return value
    positive("all-loss-one-no-gain",fixture([(o,o,o,o)]),["copy_video0"])
    positive("all-loss-zero-benefit",fixture([(z,z,z,z)]),["copy_video4"])
    mixed = positive("paired-contrasts-keep-all",fixture([(z,z,z,z),(o,o,o,o)]),
                     ["copy_video"+str(k) for k in range(5)])
    positive("good-first-two-only",fixture([(z,z,o,o)]),["copy_video2"])
    positive("maximum-twenty-one-support",fixture([(h,h,h,h)]*21),["copy_video4"])
    permuted = prefix_bounds(fixture([(o,o,o,o),(z,z,z,z)]),plans)
    check("uniform-atom-permutation",permuted["pairwise_bounds"]==mixed["pairwise_bounds"]
          and permuted["retained_keys"]==mixed["retained_keys"],
          {"left":mixed["paired_terminal_ticks_sha256"],"right":permuted["paired_terminal_ticks_sha256"]})
    thirds = fixture([(Fraction(1,3),Fraction(2,3),Fraction(1,7),Fraction(6,7))])
    differences = []
    for k in range(5):
        a,l,c = (terminal_ticks(thirds,mode,k)[0] for mode in ("absent","learned","copy"))
        differences.append({"k":k,"copy_minus_absent":c-a,"copy_minus_learned":c-l})
    check("floor-exact-half-and-monotone",all(x["copy_minus_absent"]==SCALE//2
          and x["copy_minus_learned"]>=0 for x in differences),differences)
    replacements = copy_replacements(plans)
    check("all-ten-same-slot-copy-replacements",len(replacements)==10 and all(
        f(x["generation_advantage_lower"])>0 for x in replacements),replacements)
    good = fixture([(h,h,h,h)])
    wrong_fee = json.loads(json.dumps(plans))
    wrong_fee[0]["steps"][0]["fee_rate_ticks"] += 1
    cases = (
        ("wrong-law-type",{},plans),
        ("duplicate-capture",replace(fixture([(h,h,h,h)]*2),capture_ids=("same","same")),plans),
        ("query-in-support",replace(good,capture_ids=("excluded-query",)),plans),
        ("empty-support",fixture([]),plans),
        ("too-many-support",fixture([(h,h,h,h)]*22),plans),
        ("wrong-vector-shape",replace(good,video_losses=((h,h,h),)),plans),
        ("negative-loss",replace(good,video_losses=((Fraction(-1),h,h,h),)),plans),
        ("loss-above-one",replace(good,video_losses=((Fraction(2),h,h,h),)),plans),
        ("float-not-exact-fraction",replace(good,video_losses=((0.5,h,h,h),)),plans),
        ("image-mean-changed",replace(good,image_point=Fraction(3,4)),plans),
        ("slot-fee-changed",good,wrong_fee),
        ("incomplete-catalog",good,plans[10:]),
    )
    if len(cases)!=12: raise AssertionError("fixed twelve rejection cases")
    for name,law,catalog in cases:
        row={"name":name,"kind":"rejection","entered":True,"passed":False}
        report["records"].append(row);save()
        try:
            prefix_bounds(law,catalog)
        except Unsupported as error:
            row.update(passed=True,error_type=type(error).__name__,error=str(error))
        save()
        if not row["passed"]: raise AssertionError(name)

def main():
    parser=argparse.ArgumentParser()
    for name in ("source-root","source-freeze","freeze-sha256","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    output=Path(args.output);output.mkdir(mode=0o700,parents=False,exist_ok=False)
    report={"schema":"hepta.copy-compute-prefix-qualification.v1","records":[],"passed":False,
        "expected_records":20,"expected_rejections":12,"model_calls":0,"native_calls":0,
        "numeric_roots":0,"actual_owner_route_qualified":False,"authority":"DENY_ALL",
        "retention_errors":[]}
    start=time.perf_counter()
    def save():
        if time.perf_counter()-start>10:
            raise TimeoutError("fixed ten-second pure qualification deadline")
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        if len(raw)>2*1024*1024:raise ValueError("bounded qualification JSON")
        path=output/"PARTIAL.json"
        temporary=output/"PARTIAL.write"
        with open(temporary,"wb") as target:
            os.chmod(temporary,0o600);target.write(raw);target.flush();os.fsync(target.fileno())
        os.replace(temporary,path)
    primary=None;freeze=None
    try:
        import resource
        report["resources"]={"affinity":sorted(os.sched_getaffinity(0)),
            "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS))}
        if len(report["resources"]["affinity"])!=1 or report["resources"]["rlimit_as"]!=[134217728]*2:
            raise ValueError("actual one CPU / AS128MiB")
        raw=Path(args.source_freeze).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=args.freeze_sha256:raise ValueError("source freeze")
        freeze=json.loads(raw)
        report["sources_before"]=source_check(Path(args.source_root),freeze)
        run(report,save)
        report["passed"]=len(report["records"])==20 and sum(r["kind"]=="rejection" for r in report["records"])==12
        if not report["passed"]:raise AssertionError("full fixed coverage")
    except BaseException as error:
        primary=error;report.update(passed=False,error_type=type(error).__name__,traceback=traceback.format_exc())
    finally:
        try:
            if freeze is not None:report["sources_after"]=source_check(Path(args.source_root),freeze)
        except BaseException as error:
            report["passed"]=False
            report["retention_errors"].append({"phase":"source-after","type":type(error).__name__})
            if primary is None:primary=error
        report["wall_seconds"]=time.perf_counter()-start
        # Failure retention is not suppressed by the internal success deadline.
        try:
            raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
            if len(raw)>2*1024*1024:raise ValueError("bounded final JSON")
            with open(output/"QUALIFICATION.json","xb") as target:
                os.chmod(output/"QUALIFICATION.json",0o600)
                target.write(raw);target.flush();os.fsync(target.fileno())
        except BaseException as secondary:
            if primary is None:primary=secondary
        if primary is not None:raise primary.with_traceback(primary.__traceback__)

if __name__=="__main__":
    main()
