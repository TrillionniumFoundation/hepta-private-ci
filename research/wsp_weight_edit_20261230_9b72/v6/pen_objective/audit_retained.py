"""Independent retained-word audit. No model imports, inference, or fitting."""
from collections import Counter
from decimal import Decimal, localcontext
import hashlib, json, math, struct, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def require(ok,message):
    if not ok: raise ValueError(message)

def pin(path):
    raw=Path(path).read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def close(a,b,name,tol=1e-11):
    require(abs(float(a)-float(b))<=tol,name)

def verify_identity(values,identity,code):
    raw=struct.pack("<"+code*len(values),*values)
    require(len(raw)==identity["bytes"] and hashlib.sha256(raw).hexdigest()==identity["sha256"],"complete word identity")

def quantile(ordered,fraction):
    i=(len(ordered)-1)*fraction;a=math.floor(i);b=math.ceil(i)
    return ordered[a]+(i-a)*(ordered[b]-ordered[a])

def quality(q,labels):
    y=q["terminal_log_score"];pred=q["predictions"];n=len(labels)
    require(len(y)==len(pred)==q["samples"]==n,"all retained words")
    require(all(math.isfinite(v) and v<=1e-12 for v in y),"proper log scores")
    verify_identity(y,q["terminal_identity"],"d");verify_identity(pred,q["predictions_identity"],"q")
    confusion=[[0]*10 for _ in range(10)]
    for label,p in zip(labels,pred):
        require(0<=label<10 and isinstance(p,int) and 0<=p<10,"integer labels/predictions")
        confusion[label][p]+=1
    correct=sum(confusion[j][j] for j in range(10));macro=sum(confusion[j][j]/sum(confusion[j]) for j in range(10))/10
    require(confusion==q["confusion"] and correct==q["correct"],"complete confusion")
    close(correct/n,q["accuracy"],"accuracy");close(macro,q["macro_recall"],"macro recall")
    with localcontext() as ctx:
        ctx.prec=85;words=[Decimal.from_float(v) for v in y];count=Decimal(n);mean=sum(words)/count
        variance=sum((v-mean)**2 for v in words)/count;sigma=(Decimal(1)+variance).sqrt();beta=Decimal.from_float(0.1)
        ndu=mean-beta*sigma;coef=[Decimal(1)-beta*(v-mean)/sigma for v in words]
        require(abs(ndu-Decimal(q["NDU_Decimal_reference"]))<=Decimal("1e-60"),"85digit independent NDU")
        close(-mean,q["mean_CE"],"CE");close(ndu,q["terminal_NDU"],"FP64 NDU")
        close(min(words),q["terminal_min"],"minimum");close(max(words),q["terminal_max"],"maximum")
    rs=[(1-math.exp(v))**2 for v in y];lo=sum(rs)*(10/9)/n;hi=2*sum(rs)/n
    require(lo-1e-12<=q["mean_Brier"]<=hi+1e-12,"rigorous Brier bounds")
    losses=sorted(-v for v in y)
    return {"samples":n,"correct":correct,"accuracy":correct/n,"macro_recall":macro,"mean_CE_independent":float(-mean),
      "NDU_Decimal_85digits":str(ndu),"NDU_coefficient_min":float(min(coef)),"NDU_coefficient_max":float(max(coef)),
      "negative_NDU_coefficients":sum(v<0 for v in coef),"terminal_min":min(y),"terminal_max":max(y),
      "CE_loss_quantiles_posthoc_descriptive":{str(f):quantile(losses,f) for f in (0,.01,.05,.25,.5,.75,.95,.99,1)},
      "mean_worst_ceil_one_percent_CE_posthoc":sum(losses[-math.ceil(n*.01):])/math.ceil(n*.01),
      "mean_worst_ceil_five_percent_CE_posthoc":sum(losses[-math.ceil(n*.05):])/math.ceil(n*.05),
      "mean_Brier_source_reported":q["mean_Brier"],"mean_Brier_independent_exact_reconstruction":False,
      "mean_Brier_rigorous_lower_bound":lo,"mean_Brier_rigorous_upper_bound":hi}

def audit_events(directory,result):
    path=directory/result["operation_log"]["file"]
    require(pin(path)=={k:result["operation_log"][k] for k in ("bytes","sha256")},"log identity")
    events=[json.loads(line) for line in path.read_text().splitlines()]
    require(len(events)==result["operation_log"]["events"],"all operation records")
    counts=Counter()
    for i,event in enumerate(events,1):
        counts[event["operation"]]+=1
        require(event["event"]==i and event["count"]==counts[event["operation"]],"actual event counters")
    require(all(result["counts"][k]==v for k,v in counts.items()),"retained counters match log")
    for name,count in counts.items():
        if name.endswith("_started"): require(counts[name[:-8]+"_completed"]==count,"all started completed")
    return {"events":len(events),"operation_counter_types":len(counts),"all_started_completed":True}

def run():
    fp=json.loads((ROOT/"FIT_PROTOCOL.private.json").read_text());ep=json.loads((ROOT/"EVAL_PROTOCOL.private.json").read_text())
    fit=json.loads((ROOT/"fit_v1/RESULT.private.json").read_text());ev=json.loads((ROOT/"eval_v1/RESULT.private.json").read_text())
    require(fit["execution_completed"] and ev["execution_completed"],"both actual runs complete")
    for filename,proto,result in (("FIT_PROTOCOL.private.json",fp,fit),("EVAL_PROTOCOL.private.json",ep,ev)):
        require(pin(ROOT/filename)["sha256"]==result["protocol_sha256"],"same protocol")
        for name,r in proto["sources"].items(): require(pin(ROOT/name)==r,"frozen sources")
        for r in proto["inputs"].values(): require(pin(r["path"])=={k:r[k] for k in ("bytes","sha256")},"frozen inputs")
    manifest=json.loads((ROOT/"fit_v1/CANDIDATES.frozen.json").read_text())
    records=list(manifest["candidates"])+list(fit["native_fixture"]["files"].values())
    for rows in fit["fit_rows"].values():
        for row in rows: records.extend(row[key] for key in ("parameter_payload","retained_record"))
    for r in records: require(pin(ROOT/"fit_v1"/r["file"])=={k:r[k] for k in ("bytes","sha256")},"frozen payloads")
    raw=Path(fp["inputs"]["development"]["path"]).read_bytes();devlabels=list(raw[20+1495*160:])
    require(len(devlabels)==1495,"complete development labels")
    partitions={g:[devlabels[i] for i in fit["preparation"][key]] for g,key in (("train","train_rows"),("validation","validation_rows"))}
    fitgroups={}
    for family,rows in fit["fit_rows"].items():
        for row in rows:
            for group in partitions: fitgroups[family+"/"+str(row["lambda"])+"/"+group]=quality(row[group],partitions[group])
    selected={method:{g:quality(groups[g],partitions[g]) for g in partitions} for method,groups in fit["selected_materialized"].items()}
    labels=[int(line.split(",")[-1]) for line in Path(ep["inputs"]["test"]["path"]).read_text().splitlines() if line.strip()]
    verify_identity(labels,ev["datasets"]["labels"],"q")
    replay={m:quality(q,labels) for m,q in ev["methods"].items()}
    for pair in ev["comparisons"]:
        a=ev["methods"][pair["left"]];b=ev["methods"][pair["right"]]
        fixes=sum(ap==y and bp!=y for ap,bp,y in zip(a["predictions"],b["predictions"],labels))
        regressions=sum(ap!=y and bp==y for ap,bp,y in zip(a["predictions"],b["predictions"],labels))
        require((fixes,regressions,fixes-regressions)==(pair["left_fixes"],pair["left_regressions"],pair["correct_delta"]),"paired classification counts")
        ay=a["terminal_log_score"];by=b["terminal_log_score"]
        require((sum(x>y for x,y in zip(ay,by)),sum(x==y for x,y in zip(ay,by)),sum(x<y for x,y in zip(ay,by)))==
                (pair["log_score_better"],pair["log_score_equal"],pair["log_score_worse"]),"paired outcome counts")
        close(a["terminal_NDU"]-b["terminal_NDU"],pair["NDU_delta"],"paired NDU delta");close(a["mean_CE"]-b["mean_CE"],pair["CE_delta"],"paired CE delta")
    require(len(ev["restores"])==6 and all(r["complete_tensor_identity"] and r["complete_original_logits_bitwise_equal"] for r in ev["restores"]),"actual restoration receipts")
    return {"status":"PASS_RETAINED_WORD_AUDIT_WITH_EXPLICIT_BRIER_LIMITATION","source":pin(Path(__file__)),
      "fit_result":pin(ROOT/"fit_v1/RESULT.private.json"),"evaluation_result":pin(ROOT/"eval_v1/RESULT.private.json"),
      "fit_candidate_quality_groups":len(fitgroups),"fit_selected_quality_groups":sum(len(v) for v in selected.values()),
      "replay_quality_groups":len(replay),"replay_paired_comparisons":len(ev["comparisons"]),
      "fit_event_audit":audit_events(ROOT/"fit_v1",fit),"replay_event_audit":audit_events(ROOT/"eval_v1",ev),
      "all_current_source_input_candidate_bytes_match":True,"fit_candidate_audits":fitgroups,"fit_selected_audits":selected,"replay_audits":replay,
      "model_imports":0,"checkpoint_array_loads":0,"feature_generation_calls":0,"model_forward_calls":0,"training_steps":0,
      "exact_Brier_limitation":"Original outputs retain true-label log probabilities and predictions, not all class probabilities. Exact independent Brier cannot be recovered; rigorous bounds were checked. No additional model call.",
      "fit_gate_limitation":"Frozen runner asserted actual parent-relative validation gate/margin. Separate parent validation outputs were not retained, so this audit does not reconstruct that parent validation quality."}

if __name__=="__main__":
    start=time.monotonic();cpu=time.process_time();output={"status":"FAILED_OR_PARTIAL","model_forward_calls":0,"training_steps":0}
    try: output=run()
    except BaseException as e: output["error"]={"type":type(e).__name__,"message":str(e)}
    output.update(wall_seconds=time.monotonic()-start,CPU_seconds=time.process_time()-cpu)
    path=ROOT/"AUDIT_RETAINED.private.json"
    with path.open("x") as f: json.dump(output,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps({"status":output["status"],"output":str(path),**pin(path)}))
    raise SystemExit(0 if output["status"].startswith("PASS_") else 1)
