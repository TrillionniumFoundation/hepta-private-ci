"""Audit frozen historical result arithmetic and finite moment witnesses."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile
import numpy as np
from scipy.special import ndtr,log_ndtr

HERE=Path(__file__).resolve().parent
SOURCES=HERE/"historical_sources"

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def require(condition,message):
    if not bool(condition):
        raise ValueError(message)

def read(relative):
    return json.loads((SOURCES/relative).read_text())

def speech_audit():
    summary=read("speech/primary_results/summary.json")
    matched=read("speech/primary_results/matched.json")
    lookup={(r["arch"],r["method"],r["rung"]):r for r in summary}
    errors=[]
    for row in summary:
        errors.extend(abs(row["avg"][g]-np.mean(v)) for g,v in row["seed_accuracies"].items())
        errors.append(abs(row["median_cold_s"]-np.median(row["times"]["full_from_waveform_s"])))
    for row in matched:
        if "cold_ratio" not in row:
            continue
        c=lookup[(row["arch"],row["method"],row["editor_rung"])]
        b=lookup[(row["arch"],row["comparator"],row["comparator_rung"])]
        require(c["quality_gate"] and b["quality_gate"],"matched row without quality gate")
        errors.append(abs(row["cold_ratio"]-c["median_cold_s"]/b["median_cold_s"]))
        for g in c["avg"]:
            errors.append(abs(row["paired"][g]["mean"]-(c["avg"][g]-b["avg"][g])))
        require(row["supported"]==(row["cold_ratio"]<=.8 and
            all(row["paired"][g]["ci"][0]>=-.02 for g in ("A","B"))),"support decision mismatch")
    require(max(errors)<1e-12,"historical speech aggregate arithmetic")
    seal=read("speech/SEAL.json")
    state_manifest=read("speech/primary_states/manifest.json")
    input_manifest=read("speech/inputs/manifest.json")
    require(set(seal["candidates"])<=set(state_manifest["members"]),"missing candidate manifest entry")
    for name,dig in seal["candidates"].items():
        require(state_manifest["members"][name][1]==dig,"candidate seal/manifest disagreement")
    for name,dig in seal["data"].items():
        require(input_manifest["members"]["prior/"+name][1]==dig,"prior seal/manifest disagreement")
    for name,dig in seal["fresh"].items():
        require(input_manifest["members"]["fresh/"+name][1]==dig,"fresh seal/manifest disagreement")
    selected=[{k:r[k] for k in ("arch","method","rung","avg","passes","quality_gate",
            "third_domain_gate","median_cold_s")} for r in summary
            if r["arch"]=="literal" and r["rung"]==3 and r["method"] in ("keep","lm_joint","bp","ridge")]
    return {"summary_rows":len(summary),"matched_rows":len(matched),"max_arithmetic_error":float(max(errors)),
        "candidate_manifest_seal_matches":len(seal["candidates"]),"selected":selected,
        "lm_vs_bp":next(r for r in matched if r["arch"]=="literal" and r["method"]=="lm_joint" and r["comparator"]=="bp")}

def image_audit():
    results=read("image_text/RESULTS.json")
    seal=read("image_text/SEAL.json")
    data=read("image_text/DATA.json")
    errors=[]
    for domain,result in results.items():
        for name,row in result["means"].items():
            errors.append(abs(row["concordance"]-np.mean(row["seed_concordance"])))
        for key,row in result["contrasts"].items():
            _,comparator=key.split("-minus-")
            errors.append(abs(row["difference"]-(result["means"]["literal"]["concordance"]-
                                                  result["means"][comparator]["concordance"])))
        for name,info in result["quality_costs"].items():
            rungs=result["all_checkpoint_quality_and_time"][name]
            attained=[(int(step),values) for step,values in rungs.items()
                      if min(v[0] for v in values)>=.60]
            target=info["first_all_seed_observed_target"]
            require((target is None)==(not attained),"quality target disagreement")
            if target:
                step,values=min(attained)
                require(step==target["step"],"first quality target index")
                errors.append(abs(target["min_concordance"]-min(v[0] for v in values)))
    require(max(errors)<1e-12,"historical image aggregate arithmetic")
    require(seal["input"]==data["input_sha256"],"image input seal/data mismatch")
    for model in seal["neural"]:
        selected=max(model["rungs"],key=lambda r:r["dev_concordance"])
        require(model["selected"]==selected["step"],"source dev selection mismatch")
        require(all(len(r["sha256"])==64 for r in model["rungs"]),"checkpoint identity absent")
    source_code=[]
    for name,dig in seal["code"].items():
        path=SOURCES/"image_text"/name
        if path.exists():
            require(digest(path)==dig,"sealed image code differs: "+name)
            source_code.append(name)
    return {"max_arithmetic_error":float(max(errors)),"frozen_neural_models":len(seal["neural"]),
        "checkpoint_count":sum(len(r["rungs"]) for r in seal["neural"]),
        "matching_source_code":source_code,"counts":data["counts"],
        "parameter_counts":{arm:sorted({r["n_param"] for r in seal["neural"] if r["arm"]==arm})
            for arm in ("literal","smooth","sdpa")},
        "UCM":{"means":{k:v["concordance"] for k,v in results["ucm"]["means"].items()},
            "contrasts":results["ucm"]["contrasts"],
            "first_all_seed_targets":{k:v["first_all_seed_observed_target"]
                for k,v in results["ucm"]["quality_costs"].items()},
            "specific_pass":results["ucm"]["specific_pass"]},
        "scope":"aggregate/selection/identity audit; image checkpoint archive was not replayed"}

def financial_reference():
    path=SOURCES/"query/hx_reference.py"
    spec=importlib.util.spec_from_file_location("historical_hx_reference",path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module

def first(firm,assets,horizon,discount=0.):
    distance=np.maximum(0.,np.log(assets/firm.boundary_closed()))/firm.params.volatility
    drift=firm.mu/firm.params.volatility
    root=drift if discount==0 else np.sqrt(drift*drift+2*discount)
    scale=np.sqrt(horizon)
    return np.minimum(1.,np.exp((root-drift)*distance)*
        (ndtr(-distance/scale-root*scale)+
         np.exp(-2*distance*root+log_ndtr(-distance/scale+root*scale))))

def witness_check(row,raw,query):
    distributions=[]
    for sparse in row["primal"]:
        p=np.zeros(len(query))
        p[np.asarray(sparse["index"],dtype=int)]=sparse["weight"]
        require(np.min(p)>=-1e-10 and abs(p.sum()-1)<2e-7,"invalid witness distribution")
        distributions.append(p)
    p,r=distributions
    messages=np.stack((p@raw,r@raw))
    gap=float((p-r)@query)
    lo=raw.min(0);span=np.maximum(raw.max(0)-lo,1e-12)
    design=np.column_stack((np.ones(len(query)),(raw-lo)/span))
    coefficients=np.array(row["dual_scaled_coefficients"])
    dual=float(np.max(np.abs(query-design@coefficients)))
    errors={"moment_residual":float(np.max(np.abs(messages[0]-messages[1]))),
        "recorded_messages":float(np.max(np.abs(messages-np.array(row["raw_messages"])))),
        "recorded_probabilities":float(np.max(np.abs(np.array([p@query,r@query])-row["query_probabilities"]))),
        "recorded_gap":abs(gap-row["sharp_gap"]),
        "primal_vs_twice_dual_bound":abs(gap-2*dual)}
    require(max(errors.values())<2e-7,"witness arithmetic/finite dual certificate mismatch")
    fp32=bool(np.array_equal(messages[0].astype(np.float32),messages[1].astype(np.float32)))
    require(fp32==row["fp32_identical"],"FP32 message identity mismatch")
    return {"errors":errors,"fp32_identical":fp32,"gap":gap,
            "probabilities":[float(p@query),float(r@query)]}

def query_audit():
    module=financial_reference()
    params=module.Parameters()
    baseline=module.StationaryFirm(params,1)
    sets={"E+F":("E","F"),"E+G":("E","G"),"E+F+G":("E","F","G"),
          "E+F+x":("E","F","x"),"E+F+short":("E","F","short")}
    all_checks=[];primary=[]
    with zipfile.ZipFile(SOURCES/"query/dual/witnesses.zip") as archive:
        for name in sorted(archive.namelist()):
            record=json.loads(archive.read(name));assets=np.array(record["assets"])
            moments={"x":np.log(assets/baseline.boundary_closed()),
                "E":np.array([baseline.equity_green(v,baseline.boundary_closed()) for v in assets]),
                "F":first(baseline,assets,1.),"G":first(baseline,assets,1.,baseline.q),
                "short":first(baseline,assets,.25)}
            for row in record["rows"]:
                raw=np.column_stack([moments[k] for k in sets[row["set"]]])
                query=first(module.StationaryFirm(params,row["intensity"]),assets,row["horizon"])
                result=witness_check(row,raw,query)
                all_checks.append(result)
                if row["set"]=="E+F" and row["intensity"]==4 and row["horizon"]==.25:
                    primary.append({"grid":record["grid"],**result})
            if record["grid"]==513:
                strict=[]
                for row in read("query/dual/strict_interior.json"):
                    mask=assets>row["cutoff"]
                    raw=np.column_stack((moments["E"][mask],moments["F"][mask]))
                    query=first(module.StationaryFirm(params,4),assets[mask],.25)
                    strict.append({"cutoff":row["cutoff"],**witness_check(row["result"],raw,query)})
    return {"finite_witnesses":len(all_checks),"all_fp32_identical":all(r["fp32_identical"] for r in all_checks),
        "maxima":{k:max(r["errors"][k] for r in all_checks) for k in all_checks[0]["errors"]},
        "primary":primary,"strict_interior":strict,
        "scope":"recomputed financial readouts with frozen financial reference; independently checked supplied primal probabilities and finite uniform dual bounds; no LP solve and no continuum ambiguity theorem"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE/"historical_metrics_verification.json")
    args=parser.parse_args()
    require(not args.output.exists(),"retain prior audit result")
    result={"schema":"hepta-historical-metrics-verification-v1","status":"pass",
        "script_sha256":digest(__file__),"source_receipts_sha256":digest(HERE/"source_receipts.json"),
        "speech":speech_audit(),"image_text":image_audit(),"query":query_audit()}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"status":"pass","speech_rows":result["speech"]["summary_rows"],
        "image_checkpoints":result["image_text"]["checkpoint_count"],
        "query_witnesses":result["query"]["finite_witnesses"],
        "query_maxima":result["query"]["maxima"]},allow_nan=False))

if __name__=="__main__":
    main()

