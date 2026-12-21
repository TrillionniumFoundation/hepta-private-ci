"""Exact integer/rational qualification of existing native HIA dot on frozen ordinary26."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import resource
import struct
import time
import traceback
import numpy as np

from build import SOURCES,sha,write
from native_runtime import NativeDot,require
from quantization import N,Q,R,Hold,fraction,quantize_features,quantize_head,ratio,upward
from study_inputs import StudyInputs

def host_controls(native):
    before=native.calls
    for value in ([0.0]*25,[math.nan]*26,[math.inf]*26,[16.000000000000004]+[0.0]*25,[-16.000000000000004]+[0.0]*25):
        try:quantize_features(value)
        except Hold:pass
        else:raise ValueError("expected feature HOLD")
    for value in ([0.0]*25,[math.nan]*26,[math.inf]*26,[math.ldexp(1.0,1023)]+[0.0]*25,[math.ldexp(1.0,-1022)]+[0.0]*25):
        try:quantize_head(value)
        except Hold:pass
        else:raise ValueError("expected head HOLD")
    require(native.calls==before,"HOLD executed native")
    zero=quantize_head(np.zeros(26));require(zero[0]==1 and not zero[1].any(),"zero-head scale")
    require(np.array_equal(quantize_features([16,-16]+[0]*24),[4096,-4096]+[0]*24),"feature endpoints")
    source=struct.pack("<26h",*([0]*26));output=b"\x6d"*16;workspace=source
    invalid=[("short-source",source[:-1],output,workspace),
             ("short-output",source,output[:-1],workspace),
             ("short-workspace",source,output,workspace[:-1]),
             ("late-range",source,output,workspace[:-2]+struct.pack("<h",4097))]
    for label,s,o,w in invalid:native.raw(s,o,w,label,expect_rejection=True)
    return {"host_HOLD_cases":10,"native_rejection_calls":4,"valid_endpoint_pack_checks":2}

def summary_panels(panels):
    result={}
    for task in (0,1):
        rows=[x for x in panels if x["task"]==task]
        for profile in ("raw","calibrated"):
            result[f"task{task}:{profile}"]={
                "panels":len(rows),"rows":64*len(rows),
                "saved":{metric:float(np.mean([x[profile]["saved"][metric] for x in rows])) for metric in ("nll","brier","error")},
                "native":{metric:float(np.mean([x[profile]["native"][metric] for x in rows])) for metric in ("nll","brier","error")},
                "sign_flips":sum(x[profile]["sign_flips"] for x in rows),
                "uncertified_rows":sum(x[profile]["uncertified_rows"] for x in rows),
                "certified_sign_flips":sum(x[profile]["certified_sign_flips"] for x in rows),
            }
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study",required=True,type=Path)
    parser.add_argument("--fit-pin",required=True)
    parser.add_argument("--calibration-pin",required=True)
    parser.add_argument("--result-pin",required=True)
    parser.add_argument("--build",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    source=Path(__file__).resolve().parent;out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter_ns();cpu=time.process_time_ns()
    report={"schema":"hepta.ordinary26-native-qualification.v1","status":"FAIL","new_independent_benchmark":False,"training_calls":0,"generated_panels":0,"adoptions":0}
    native=None;rows_file=None
    try:
        frozen={n:sha(source/n) for n in SOURCES}
        build=json.loads((args.build/"BUILD_RESULT.json").read_text())
        require(build["source_files"]==frozen,"source/build identity")
        inputs=StudyInputs(args.study,args.fit_pin,args.calibration_pin,args.result_pin)
        write(out/"INPUT_INVENTORY.json",{"root":str(inputs.root),"pins":inputs.pins,"files":inputs.before,
            "consumer_entrypoint_sha256":sha(Path(__file__)),"original_runner_impersonated":False})
        write(out/"SOURCE_MANIFEST.json",{"files":frozen,"build_result_sha256":sha(args.build/"BUILD_RESULT.json")})
        native=NativeDot(args.build,out/"NATIVE_TRACE.jsonl")
        controls=host_controls(native)
        from calibration_core import metrics,probability
        from reg_study import identity
        meter={};panel_results=[];models={};rows=0;held=[]
        maxima={key:0.0 for key in ("feature_abs","weight_abs","quantization_error","quantization_bound","saved_dot_error","native_calibration_rounding","saved_calibration_total_error")}
        rows_file=(out/"ROW_CHECKS.jsonl").open("x")
        for panel in inputs.panels():
            name=panel["case"]["name"];beta=panel["beta"];alpha=panel["alpha"]
            W,weights,scale=quantize_head(beta)
            b=[fraction(v) for v in beta];wf=fraction(W);af=fraction(alpha)
            require([int(v) for v in weights]==[round(v*Q/wf) for v in b],"head ties-even oracle")
            require(all(abs(fraction(int(q))*wf/Q-v)<=wf/(2*Q) for q,v in zip(weights,b)),"head quantization interval")
            if name not in models:
                models[name]={"W":W,"scale":scale,"alpha":alpha,"beta":[float(v) for v in beta],"quantized_weights":[int(v) for v in weights],
                    "frozen_model_identity":identity(beta)}
            native_raw=[];native_cal=[];bounds={"raw":[],"calibrated":[]};actual_diffs={"raw":[],"calibrated":[]}
            for index,phi in enumerate(panel["phi"]):
                label=f"{name}/{panel['name']}/{index}"
                try:features=quantize_features(phi)
                except Hold as exc:
                    held.append({"label":label,"reason":str(exc)});raise
                f=[fraction(v) for v in phi]
                require([int(v) for v in features]==[round(v*Q/R) for v in f],"feature ties-even oracle")
                require(all(abs(Fraction(int(q)*R,Q)-v)<=Fraction(R,2*Q) for q,v in zip(features,f)),"feature quantization interval")
                integer=native.dot(weights,features,label)
                oracle=sum(int(a)*int(c) for a,c in zip(weights,features))
                require(integer==oracle and abs(integer)<=N*Q*Q,"exact native integer oracle")
                exact=sum((a*c for a,c in zip(f,b)),Fraction())
                quantized=Fraction(integer)*R*wf/(Q*Q)
                margin=float(integer)*scale
                require(fraction(margin)==quantized,"exact binary64 dequantization")
                epsilon=Fraction(R,2*Q)*sum(map(abs,b))+wf/(2*Q)*sum(map(abs,f))+N*R*wf/(4*Q*Q)
                error=abs(quantized-exact)
                require(error<=epsilon,"exact rational error bound")
                saved_raw=fraction(panel["raw"][index])
                saved_cal=fraction(panel["calibrated"][index])
                calibrated=float(alpha*margin)
                calibration_rounding=abs(fraction(calibrated)-af*quantized)
                saved_dot_error=abs(saved_raw-exact)
                saved_cal_error=abs(saved_cal-af*exact)
                raw_bound=epsilon+saved_dot_error
                cal_bound=af*epsilon+calibration_rounding+saved_cal_error
                raw_diff=abs(quantized-saved_raw);cal_diff=abs(fraction(calibrated)-saved_cal)
                require(raw_diff<=raw_bound and cal_diff<=cal_bound,"saved-float comparison bound")
                native_raw.append(margin);native_cal.append(calibrated)
                bounds["raw"].append(raw_bound);bounds["calibrated"].append(cal_bound)
                actual_diffs["raw"].append(raw_diff);actual_diffs["calibrated"].append(cal_diff)
                values={"feature_abs":max(map(abs,map(float,phi))),"weight_abs":max(map(abs,map(float,beta))),
                    "quantization_error":float(error),"quantization_bound":upward(epsilon),"saved_dot_error":float(saved_dot_error),
                    "native_calibration_rounding":float(calibration_rounding),"saved_calibration_total_error":float(saved_cal_error)}
                for key,value in values.items():maxima[key]=max(maxima[key],value)
                rows_file.write(json.dumps({"label":label,"S":integer,"exact_margin":ratio(exact),"quantized_margin":ratio(quantized),
                    "quantization_error":ratio(error),"epsilon":ratio(epsilon),"saved_dot_error":ratio(saved_dot_error),
                    "native_calibration_rounding":ratio(calibration_rounding),"saved_calibration_total_error":ratio(saved_cal_error),
                    "comparison_bounds":{k:ratio(v[-1]) for k,v in bounds.items()},
                    "saved_raw":float(saved_raw),"native_raw":margin,"saved_calibrated":float(saved_cal),"native_calibrated":calibrated},sort_keys=True)+"\n")
                rows+=1
            result={"case":panel["case"],"task":panel["task"],"family":panel["family"],"name":panel["name"],
                "input_sha256":panel["input_sha256"],"predictions_sha256":panel["predictions_sha256"]}
            for profile,prediction in (("raw",np.array(native_raw)),("calibrated",np.array(native_cal))):
                saved=panel[profile];labels=panel["labels"]
                previous=metrics(saved,labels,meter,"saved_"+profile)
                current=metrics(prediction,labels,meter,"native_"+profile)
                expected=panel["scores"]["ordinary26__"+profile]
                require(all(previous[k]==expected[k] for k in previous),"original metric replay")
                certified=[abs(fraction(x))>bound for x,bound in zip(saved,bounds[profile])]
                flips=(saved>0)!=(prediction>0)
                require(not any(bool(a) and bool(c) for a,c in zip(flips,certified)),"certified sign flip")
                mean_bound=sum(bounds[profile],Fraction())/64
                score_checks={}
                for metric,factor in (("nll",Fraction(1)),("brier",Fraction(1,2))):
                    allowance=64*max(math.ulp(previous[metric]),math.ulp(current[metric]),math.ulp(1.0))
                    bound=upward(factor*mean_bound)
                    require(abs(current[metric]-previous[metric])<=bound+allowance,"numeric score bound")
                    score_checks[metric]={"analytic_bound":ratio(factor*mean_bound),"bound_upward":bound,"numeric_rounding_allowance":allowance}
                p0=probability(saved,meter,"saved_probability");p1=probability(prediction,meter,"native_probability")
                require(all(abs(float(a)-float(c))<=upward(bound/4)+64*math.ulp(1.0) for a,c,bound in zip(p0,p1,bounds[profile])),"probability bound")
                result[profile]={"saved":previous,"native":current,"mean_margin_bound":ratio(mean_bound),
                    "max_margin_difference":float(max(actual_diffs[profile])),"mean_margin_difference":float(sum(actual_diffs[profile],Fraction())/64),
                    "sign_flips":int(flips.sum()),"uncertified_rows":sum(not c for c in certified),
                    "certified_sign_flips":sum(bool(a) and bool(c) for a,c in zip(flips,certified)),"score_checks":score_checks}
            panel_results.append(result)
        require(rows==6144 and len(panel_results)==96 and len(models)==24 and not held,"complete numerical registry")
        require(native.calls==6144+controls["native_rejection_calls"],"native call count")
        origins=inputs.final_checks()
        require(frozen=={n:sha(source/n) for n in SOURCES},"qualification source changed")
        require(sha(args.build/build["library"])==native.library_sha256,"native library changed")
        write(out/"MODELS_ADMITTED.json",models)
        write(out/"PANEL_RESULTS.json",panel_results)
        report.update(status="PASS",input_pins=inputs.pins,models=24,panels=96,scientific_rows=rows,HOLD_rows=held,
            controls=controls,native_calls=native.calls,scientific_native_calls=6144,native_integer_mac=6144*26,
            native_call_ns=native.native_ns,native_call_median_ns=float(np.median(native.durations)),native_call_p95_ns=float(np.percentile(native.durations,95)),
            library_sha256=native.library_sha256,maxima=maxima,summary=summary_panels(panel_results),host_scoring_costs=meter,
            imported_project_sources=origins,source_files=frozen,source_and_study_unchanged=True,
            tensor_bytes_per_call=120,python_and_numpy_host_packing=True,existing_HIA_dot_kernel_reused=True,
            data_role="fixed_protocol_reproduction_reused_numerical_qualification")
    except BaseException:
        report["error"]=traceback.format_exc();raise
    finally:
        if rows_file:rows_file.close()
        if native:native.trace.close()
        report["completed_scientific_rows"]=locals().get("rows",0)
        report["observed_native_calls"]=native.calls if native else 0
        report["native_call_ns_prefix"]=native.native_ns if native else 0
        report["wall_ns"]=time.perf_counter_ns()-started;report["process_cpu_ns"]=time.process_time_ns()-cpu
        report["peak_process_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        write(out/"RESULT.json",report)
        print(json.dumps({k:report[k] for k in ("status","scientific_rows","native_calls","wall_ns","error") if k in report}))
if __name__=="__main__":main()
