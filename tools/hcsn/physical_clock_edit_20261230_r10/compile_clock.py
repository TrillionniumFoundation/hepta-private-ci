"""One saved-mean physical clock edit; no ODE, oracle or optimizer."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import time
import traceback
import uuid

HELPER_SHA="95604a7372aed202d00fecc6be15937b025d8c37cf6fcc738d0a43949d2adebd"
TARGET=F(2,5)
MEAN_TARGET=F(23,10)
CLOCK_BOX=(F(1),F(3,2))
FORMATS=(("F64","d",F(1,10**9),F(1,10**10)),("F32","f",F(1,10**7),F(1,10**7)))


def require(condition,message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def wire(value):
    if isinstance(value,F):
        return str(value)
    if isinstance(value,dict):
        return {str(k):wire(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):
        return [wire(v) for v in value]
    return value


def save(path,value):
    path.write_text(json.dumps(wire(value),ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def one_format(record,helper,result,output,kind,fmt,gate,original_gate):
    item=dict(format=kind,status="binding_saved_mean",accepted=False,gate=gate)
    result["formats"].append(item)
    def persist():
        save(output/"RESULTS.json",result)
    persist()
    try:
        drive,original_rate,original_error,scalar_sha=helper.scalar_input(record,kind,fmt,original_gate)
        original=record["f64_field" if kind=="F64" else "f32_field"]
        if kind=="F64":
            matched=[row for row in record["root_iterations"] if row.get("accepted_for_f64") is True]
            require(len(matched)==1 and matched[0] is record["root_iterations"][-1],
                    "The F64 input must be the last qualified root query")
            query=matched[0]["query"]
        else:
            query=original["query"]
        require(F(query["c"])==-drive and F(query["x"])==F(17,20),
                "Mean query does not belong to the stored scalar/reset distance")
        mean=tuple(F(v) for v in query["ideal_mean_interval"])
        require(len(mean)==2 and 0<mean[0]<=mean[1],"Positive ordered ideal mean required")
        require(tuple(F(v) for v in query["ideal_rate_interval"])==original_rate
                ==(1/(helper.H+mean[1]),1/(helper.H+mean[0])),
                "Mean/rate inverse identities differ")
        clock=MEAN_TARGET/((mean[0]+mean[1])/2)
        item.update(original_scalar_sha256=scalar_sha,original_drift=-drive,
                    original_ideal_mean_interval=mean,original_ideal_rate_interval=original_rate,
                    original_target_error=original_error,real_clock_proposal=clock,
                    status="constructing")
        persist()
        c_bytes=bytes.fromhex(original["bytes_hex"])
        s_bytes=struct.pack("<"+fmt,float(clock))
        data=c_bytes+s_bytes
        path=output/("PHYSICAL_CLOCK_"+kind+".bin")
        item.update(file=path.name,layout="c,s; little endian; h remains 1/5",
                    bytes=len(data),bytes_hex=data.hex(),sha256=sha(data),status="write_intent")
        persist()
        path.write_bytes(data)
        item["status"]="written"
        persist()
        readback=path.read_bytes()
        item.update(readback_sha256=sha(readback),readback_bytes=len(readback))
        persist()
        require(readback==data and readback[:len(c_bytes)]==c_bytes,"Field readback changed")
        decoded=struct.unpack("<2"+fmt,readback)
        require(all(math.isfinite(v) for v in decoded),"Nonfinite field")
        stored_c,stored_s=map(F,decoded)
        require(stored_c==-drive,"Original drift byte changed")
        item.update(exact_decoded_fields=(stored_c,stored_s),status="rate_enclosure")
        persist()
        require(CLOCK_BOX[0]<=stored_s<=CLOCK_BOX[1],"Clock left the frozen box")
        physical_mean=(stored_s*mean[0],stored_s*mean[1])
        denominator=(helper.H+physical_mean[0],helper.H+physical_mean[1])
        rate=(1/denominator[1],1/denominator[0])
        error=max(abs(x-TARGET) for x in rate)
        item.update(physical_mean_interval=physical_mean,denominator_interval=denominator,
                    ideal_physical_rate_interval=rate,ideal_target_error_upper=error,
                    target_rate=TARGET,physical_h=helper.H,
                    tail_physical_drift=stored_c/stored_s,
                    physical_diffusion_D=F(8,25)/stored_s,
                    clock_conversion_error=abs(stored_s-clock),
                    accepted=error<=gate,status="accepted" if error<=gate else "fixed_gate_failed")
        persist()
    except Exception as error:
        item.update(status="failed",accepted=False,
                    failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
        persist()
        raise


def main():
    parser=argparse.ArgumentParser()
    for name in ("r8-results","r8-sha256","r8-source-commit","r9-helper","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    output=Path(args.output).resolve()
    require(not output.exists(),"New output directory required")
    output.mkdir(parents=True)
    began=time.perf_counter()
    source=Path(__file__).resolve()
    result=dict(schema="hepta.hcsn.physical-clock-edit.r10.v1",execution_id=str(uuid.uuid4()),
                utc=datetime.now(timezone.utc).isoformat(),status="preflight",accepted=False,
                source_sha256_before=sha(source.read_bytes()),formats=[],
                new_financial_evaluations=0,new_ode_solves=0,new_stochastic_paths=0,
                new_optimizer_calls=0,new_network_forward_iterations=0,adopted_by_runtime=False)
    try:
        require(sys.float_info.radix==2 and sys.float_info.mant_dig==53,"Binary64 required")
        helper_path=Path(args.r9_helper).resolve()
        require(helper_path.is_file() and sha(helper_path.read_bytes())==HELPER_SHA,
                "Pinned source-only R9 helper differs")
        result["helper_sha256"]=HELPER_SHA
        spec=importlib.util.spec_from_file_location("fixed_r9_binding_helpers",helper_path)
        helper=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        data_path=Path(args.r8_results)
        require(data_path.is_file() and data_path.stat().st_size<=8*1024**2,"R8 input size admission")
        raw=data_path.read_bytes()
        require(len(raw)<=8*1024**2 and sha(raw)==args.r8_sha256,"R8 input identity")
        record=json.loads(raw)
        result["r8_results_sha256"]=sha(raw)
        require(record["schema"]=="hepta.hcsn.stationary-rate-edit.qualification.v1"
                and record["execution_id"]=="hcsn-stationary-rate-r8-20261230-v1"
                and record["source_commit"]==args.r8_source_commit
                and record["field_sha256"]==helper.FIELD_SHA
                and record["status"]=="completed" and record["accepted"] is True,
                "Not the bound successful R8 qualification")
        checks=("source_and_resource_preflight","constant_exact_baseline",
                "twelve_rejections_before_counts","f64_written_target","f32_written_target",
                "source_identity_before_after","input_field_identity_after","scientific_180_seconds")
        require(all(record["checks"].get(k) is True for k in checks)
                and record["journal"]["closed"] is True,"R8 qualification incomplete")
        helper.source_identity(record)
        result.update(r8_source_commit=record["source_commit"],field_sha256=helper.FIELD_SHA,
                      clock_box=CLOCK_BOX,target_rate=TARGET,target_mean=MEAN_TARGET,
                      fixed_physical_h=helper.H,helper_main_executed=False,status="compiling")
        for format_row in FORMATS:
            one_format(record,helper,result,output,*format_row)
        result["source_sha256_after"]=sha(source.read_bytes())
        result["helper_sha256_after"]=sha(helper_path.read_bytes())
        result["r8_results_sha256_after"]=sha(data_path.read_bytes())
        require(result["source_sha256_after"]==result["source_sha256_before"]
                and result["helper_sha256_after"]==HELPER_SHA
                and result["r8_results_sha256_after"]==args.r8_sha256,"Postflight bytes changed")
        result["accepted"]=len(result["formats"])==2 and all(x["accepted"] for x in result["formats"])
        result["status"]="completed" if result["accepted"] else "fixed_gate_failed"
    except Exception as error:
        result.update(status="failed",accepted=False,
                      failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    result["seconds_before_final_serialization"]=time.perf_counter()-began
    result["python"]=sys.version
    save(output/"RESULTS.json",result)
    summary={k:result.get(k) for k in ("schema","execution_id","accepted","status","failure",
              "seconds_before_final_serialization","new_financial_evaluations","new_ode_solves",
              "new_optimizer_calls","adopted_by_runtime")}
    summary["formats"]=[{k:x.get(k) for k in ("format","status","accepted","bytes","sha256",
                          "ideal_target_error_upper")} for x in result["formats"]]
    save(output/"SUMMARY.json",summary)
    print(json.dumps(wire(summary),ensure_ascii=False,allow_nan=False))
    return 0 if result["accepted"] else 1


if __name__=="__main__":
    raise SystemExit(main())
