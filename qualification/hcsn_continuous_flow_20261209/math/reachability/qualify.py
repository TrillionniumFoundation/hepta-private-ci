"""Run the frozen two-roster reachability analysis in an unused output directory."""
import argparse
import datetime as dt
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
def clock(): return dt.datetime.now(dt.timezone.utc).isoformat()
def digest(p): return sha256(p.read_bytes()).hexdigest()

def inputs():
    path=HERE/"SOURCE_MANIFEST.json"
    m=json.loads(path.read_text())
    for k,v in m["source_sha256"].items():
        if digest(HERE/k)!=v: raise ValueError("changed source "+k)
    orig=ROOT/"hx_direct_gain_edit"
    for k,v in m["original_sha256"].items():
        if digest(orig/k)!=v: raise ValueError("changed input "+k)
    for k,v in json.loads((orig/"SOURCE_MANIFEST.json").read_text())["source_sha256"].items():
        if digest(ROOT/k)!=v: raise ValueError("changed upstream source "+k)
    return digest(path),json.loads((orig/"RESULT.json").read_text())

def run(out):
    ident,r=inputs()
    out["source_manifest_sha256"]=ident
    import numpy as np
    import scipy
    import mpmath
    from enclosures import IntervalHX,DIGITS,I,F,S,positive
    from design import analyze_design,CAP
    from bands import ensure,REL,restore,actual,minimize
    from hx_direct_gain_edit.feedback import FixedFeedback
    out["versions"]={"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,"mpmath":mpmath.__version__,
                     "thread_env":{name:os.getenv(name) for name in ["OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"]}}
    out["encoding"]={"intervals":"integer endpoint strings multiplied by 10^(-decimal_grid_digits)",
                     "decimal_grid_digits":DIGITS,"exact_rationals":"integer or numerator/denominator strings",
                     "input_float_semantics":"exact IEEE binary values"}
    physical=r["physical"]; roster=r["roster"]
    ensure(r["status"]=="passed" and roster["q_max"]==.75 and roster["epsilon"]==.0625,"input protocol")
    ensure(len(physical["data_sets"])==2 and len(physical["edits"])==4,"roster count")
    fb=FixedFeedback(json.loads((ROOT/"hx_cost_boundary/cases.json").read_text()),roster)
    ensure(fb.bounds==physical["domain"]["returned_bounds"],"same frozen cost domain")
    hx=IntervalHX(physical)
    q=hx.qmax*I(CAP)*(1+I(REL))
    positive(1-q)
    out["model"]={"low":hx.low,"width":hx.widthK,"high":hx.high,"boundary":hx.b,"gamma":hx.g,
                  "eta":hx.eta,"e_scale":hx.es,"n_scale":hx.ns,"q_max_robust":q,"relative_envelope":REL,
                  "domain_checks":hx.domain_checks}
    out["sets"]=[]
    summary=[]
    for j,data in enumerate(physical["data_sets"]):
        edits=physical["edits"][2*j:2*j+2]
        ensure([e["lambda"] for e in edits]==[.01,.25] and all(e["name"]==data["name"]+"/lambda="+str(e["lambda"]) for e in edits),"edit pairing")
        current={"name":data["name"],"H":data["H"],"B":data["B"],"z":data["z"]}
        out["sets"].append(current)
        d=current["design"]=analyze_design(data,edits)
        targets=current["targets"]=restore(hx,data,edits)
        problem=current["minimax"]={}
        theta=minimize(hx,data,targets,fb,problem)
        realized=current["actual"]={"ls":{},"minimax":{}}
        actual(hx,data,targets,d["unregularized"]["triangle"]["theta"],fb,realized["ls"])
        actual(hx,data,targets,theta,fb,realized["minimax"])
        ensure(theta==realized["minimax"]["theta"],"actual minimax writeback")
        for record in realized["minimax"]["runs"]:
            g=record["continuous_root_minus_target"]
            ensure(max(abs(g.l),abs(g.h))<problem["upper"]["t"].l,"verified continuous upper")
        summary.append({"name":data["name"],"rank":d["ranks_H_D_augmented"],
          "sse":{k:m["metrics"]["sse"] for k,m in d["unregularized"].items()},
          "ridge":[{"lambda":m["lambda"],"parts":m["sse_decomposition"],
                    "actual_error":m["saved_actual_max_cost_error"],
                    "actual_ratio":m["saved_actual_max_cost_error"]/hx.widthK.mid()} for m in d["ridge"]],
          "bounds":problem["bounds"],"min_dual_vertex_gap":problem["lower"]["dual"]["gap_lower"],
          "min_primal_signed_slack":problem["upper"]["primal"]["min_robust_row_slack"],
          "actual":{k:{key:m[key] for key in ["theta","gains","max_abs_computed_cost_error","max_computed_error_ratio",
                                           "computed_vs_exact_binary_max_bound"]} for k,m in realized.items()}})
    receipt=out["operations"]=fb.operation_receipt()
    ensure(receipt["operations"]["outer_root_solves"]==24 and receipt["operations"]["backward_calls"]==0,"actual solves")
    return {"sets":summary,"width":hx.widthK.mid(),"operations":receipt["operations"]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    directory=args.output.resolve()
    if directory.parent!=HERE: raise ValueError("output must be a new child of reachability")
    directory.mkdir(exist_ok=False)
    out={"schema":"hepta.hx.reachability.v1","started_utc":clock(),"status":"running"}
    start=time.perf_counter()
    try:
        summary=run(out)
        out.update({"status":"passed","summary":summary})
    except BaseException as exc:
        out.update({"status":"failed","error":traceback.format_exc(),"evidence":getattr(exc,"evidence",None)})
        raise
    finally:
        out.update({"finished_utc":clock(),"elapsed_seconds":time.perf_counter()-start})
        from bands import unpack
        for name,body in [("RESULT",out),("SUMMARY",out.get("summary",{"error":out.get("error")}))]:
            with (directory/(name+".json")).open("x") as f:
                json.dump(body,f,indent=2,default=unpack,allow_nan=False)
                f.write("\n")
        print(out["status"],str(directory),digest(directory/"RESULT.json"))
if __name__=="__main__": main()
