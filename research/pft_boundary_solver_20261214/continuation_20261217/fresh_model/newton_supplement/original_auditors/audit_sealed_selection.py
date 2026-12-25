"""Read-only audit of a sealed fit selection; no model loading, fitting or final data."""
import argparse,hashlib,json,pathlib,math,time
import numpy as np

def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as handle:
        for block in iter(lambda:handle.read(1<<20),b""):
            h.update(block)
    return h.hexdigest()

def array_sha(value):
    value=np.ascontiguousarray(value)
    return hashlib.sha256(str(value.dtype).encode()+b":"+repr(value.shape).encode()+b"\n"+value.tobytes()).hexdigest()

def lse(z):
    maximum=z.max(axis=1)
    return maximum+np.log(np.exp(z-maximum[:,None]).sum(axis=1))

def near(a,b,name,rtol=2e-9,atol=2e-10):
    if not math.isfinite(float(a)) or not math.isfinite(float(b)) or abs(a-b)>atol+rtol*max(abs(a),abs(b)):
        raise ValueError("independent recomputation differs: "+name)

def run(args):
    started=time.perf_counter()
    root=pathlib.Path(args.selection).parent
    if sha(args.selection)!=args.selection_sha256:
        raise ValueError("selection SHA mismatch")
    selected=json.loads(pathlib.Path(args.selection).read_text())
    frozen=json.loads(pathlib.Path(args.source_freeze).read_text())
    if selected["sources"]["manifest_sha256"]!=sha(args.source_freeze):
        raise ValueError("source freeze SHA mismatch")
    if selected["input_manifest_sha256"]!="793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74":
        raise ValueError("predeclared input manifest changed")
    for name,pin in frozen["files"].items():
        if selected["sources"]["files"][name]!=pin["sha256"]:
            raise ValueError("source pin mismatch: "+name)
    if selected["model"]["parent_parameter_sha256"]!="edeca2746be8839e6938fefa033d682dfc03768bcffd29b87adf602fcac4af09":
        raise ValueError("parent differs from qualified model")
    counts={"training_adaptation":2048,"training_protection":256,
            "calibration_adaptation":512,"calibration_protection":128}
    if set(selected["observer_counts"])!=set(counts):
        raise ValueError("unexpected backbone observation stage")
    for name,count in counts.items():
        item=selected["observer_counts"][name]
        if item["prompts"]!=count or item["input_token_visits"]!=128*count:
            raise ValueError("backbone visit count mismatch")
    observed=root/"TRAINING_OBSERVATIONS.npz"
    if sha(observed)!=selected["training_observations_sha256"]:
        raise ValueError("training observation pin mismatch")
    with np.load(observed,allow_pickle=False) as data:
        h=data["hidden"].astype(np.float64); p=data["protected_hidden"].astype(np.float64)
        z=data["class_logits"]; rest=data["rest_logsumexp"]; labels=data["labels"]
        classes=data["classes"]; maximum=data["maximum_logits"]; own=data["own_logits"]
    if not np.array_equal(classes,np.asarray(selected["classes"])) or not np.array_equal(classes,np.unique(labels)):
        raise ValueError("writable classes differ from training union")
    columns=np.searchsorted(classes,labels)
    target=np.zeros_like(z); target[np.arange(len(z)),columns]=np.maximum(0.0,maximum-own+3.0)
    gram=h.T@h/len(h); gp=p.T@p/len(p); rhs=h.T@target/len(h)
    variance=np.trace(gram)/len(gram)
    pins={str(observed):sha(observed),str(args.selection):sha(args.selection),str(args.source_freeze):sha(args.source_freeze)}

    def evaluate(delta,rho,beta):
        regularizer=rho*variance
        a=gram+beta*gp
        a.flat[::len(a)+1]+=regularizer
        update=h@delta; protected=p@delta
        penalty=beta*np.sum(protected*protected)/(2*len(p))+regularizer*np.sum(delta*delta)/2
        jd=float(np.sum((update-target)**2)/(2*len(h))+penalty)
        gd=a@delta-rhs
        score=z+update
        normalizer=np.logaddexp(rest,lse(score))
        probabilities=np.exp(score-normalizer[:,None])
        probabilities[np.arange(len(score)),columns]-=1
        jb=float(np.mean(normalizer-score[np.arange(len(score)),columns])+penalty)
        gb=h.T@probabilities/len(h)+beta*(gp+gp.T)@delta/2+regularizer*delta
        return {"JD":jd,"JB":jb,"gradient_D_frobenius":float(np.linalg.norm(gd)),
                "gradient_B_frobenius":float(np.linalg.norm(gb))},regularizer

    records=selected["records"]
    expected={(m,r,b) for m in ("D","B") for r in (1e-6,1e-3,0.1) for b in (1,16,256)}
    if len(records)!=18 or {(r["method"],r["rho"],r["beta"]) for r in records}!=expected:
        raise ValueError("candidate grid differs from declaration")
    checks=[]
    recomputed={}
    base,_=evaluate(np.zeros((h.shape[1],len(classes))),1e-3,16)
    for record in records:
        method,rho,beta=record["method"],record["rho"],record["beta"]
        key=method+"_rho"+format(rho,".0e")+"_beta"+str(beta)
        if record["id"]!=key or sha(root/(key+".json"))!=record["report_sha256"]:
            raise ValueError("candidate report pin mismatch")
        raw=json.loads((root/(key+".json")).read_text())
        if raw!={k:v for k,v in record.items() if k!="report_sha256"}:
            raise ValueError("selection and candidate report disagree")
        fit=record["fit"]
        if method=="B" and "global_fit_evaluations" in fit:
            total=fit["global_fit_evaluations"]+record.get("postfit_objective_evaluations",0)
            if total>10000 or fit["iterations"]>2000 or total!=record["total_B_candidate_objective_evaluations"]:
                raise ValueError("CE budget accounting differs")
            if fit["converged"] and (fit.get("failure") is not None or fit.get("final_evaluation_failure") is not None or not fit.get("accepted_point_recomputed")):
                raise ValueError("exception or unaccepted point counted as convergence")
        if "artifact" not in record:
            if record["eligible"] or fit["converged"]:
                raise ValueError("missing candidate artifact counted as eligible")
            checks.append({"id":key,"artifact":False,"failure_retained":True})
            continue
        artifact=root/record["artifact"]["file"]
        if record["artifact"]["file"]!=key+".npz" or sha(artifact)!=record["artifact"]["sha256"]:
            raise ValueError("candidate artifact pin mismatch")
        pins[str(artifact)]=sha(artifact)
        with np.load(artifact,allow_pickle=False) as data:
            if not np.array_equal(data["classes"],classes):
                raise ValueError("artifact classes mismatch")
            ideal=data["delta"].copy(); installed=data["installed_delta"].copy()
        if array_sha(installed)!=record["installation"]["installed_delta_sha256"]:
            raise ValueError("actual installed delta digest mismatch")
        for mode,delta in (("ideal",ideal),("installed",installed)):
            actual,regularizer=evaluate(delta,rho,beta)
            recomputed[(key,mode)]=actual
            logged=record[mode+"_diagnostics"]
            for name,value in actual.items():
                near(value,logged[name],key+"/"+mode+"/"+name)
            for prefix in ("D","B"):
                bound=actual["gradient_"+prefix+"_frobenius"]**2/(2*regularizer)
                near(bound,logged[prefix+"_suboptimality_bound"],key+"/"+mode+"/"+prefix+"bound",rtol=1e-6,atol=1e-8)
        actual=recomputed[(key,"ideal")]
        denominator=max(1.0,float(np.linalg.norm(rhs))) if method=="D" else max(1.0,base["gradient_B_frobenius"])
        relative=actual["gradient_"+method+"_frobenius"]/denominator
        if fit["converged"]:
            near(relative,fit["relative_gradient"],key+" true solver residual",atol=1e-10)
            if relative>(1e-8 if method=="D" else 1e-7):
                raise ValueError("independent gradient fails declared convergence: "+key)
        installation=record["installation"]
        if installation["parent_head_sha256"]!="ead14b5eb65dbf5896f94b2d829bfe58a8d57dd08826ac66808e832da5195590" or installation["restored_parent_head_sha256"]!=installation["parent_head_sha256"] or installation["immutable_parameters_sha256"]!="89f6f7eaf75bf1eca207ee5774d386fec1ffeb2463e88b33f4ad30bf2da122ad":
            raise ValueError("physical restoration identity differs")
        checks.append({"id":key,"artifact":True,"two_objectives_two_gradients_recomputed":True})

    chosen={}
    for method in ("D","B"):
        candidates=[]
        for record in records:
            if record["method"]!=method:
                continue
            qualifies=False
            if record["fit"]["converged"] and "calibration" in record:
                a=record["calibration"]["adaptation"]; pcal=record["calibration"]["protection"]
                qualifies=(a["nll"]<=selected["parent_calibration"]["adaptation"]["nll"]-1e-4
                  and pcal["mean_kl_parent_to_candidate"]<=0.01 and pcal["nll_increase"]<=0.01 and pcal["top1_changes"]<=1)
            if bool(record["eligible"])!=bool(qualifies):
                raise ValueError("calibration eligibility recomputation differs")
            if qualifies:
                candidates.append(record)
        candidates.sort(key=lambda r:(r["calibration"]["adaptation"]["nll"],
          r["installation"]["installed_delta_frobenius"],-r["rho"],-r["beta"]))
        chosen[method]=candidates[0]["id"] if candidates else "parent"
        near(sum(r["candidate_total_seconds"] for r in records if r["method"]==method),
             selected["method_search_seconds"][method],"complete candidate cost sum",atol=1e-8)
    if chosen!=selected["chosen"]:
        raise ValueError("sealed selection differs from frozen calibration rule")
    for method in ("D","B"):
        if selected["all_nine_"+method+"_converged"]!=all(r["fit"]["converged"] for r in records if r["method"]==method):
            raise ValueError("complete-grid convergence flag differs")
    cross_path=root/"CROSS_OBJECTIVE_CHECKS.json"
    if sha(cross_path)!=selected["cross_checks_sha256"]:
        raise ValueError("cross-objective report pin mismatch")
    cross=json.loads(cross_path.read_text())
    all_cross=len(cross)==18 and all(row.get("cross_bounds_pass",False) for row in cross)
    if all_cross!=selected["all_cross_bounds_pass"]:
        raise ValueError("cross-objective final gate differs")
    for row in cross:
        if not row.get("available",False):
            continue
        rho,beta,mode=row["rho"],row["beta"],row["mode"]
        d=recomputed[("D_rho"+format(rho,".0e")+"_beta"+str(beta),mode)]
        b=recomputed[("B_rho"+format(rho,".0e")+"_beta"+str(beta),mode)]
        gd=d["JD"]-b["JD"]-d["gradient_D_frobenius"]**2/(2*rho*variance)
        gb=b["JB"]-d["JB"]-b["gradient_B_frobenius"]**2/(2*rho*variance)
        near(gd,row["D_cross_bound_residual"],"D cross bound",rtol=1e-6,atol=1e-8)
        near(gb,row["B_cross_bound_residual"],"B cross bound",rtol=1e-6,atol=1e-8)
    control=selected["control"]
    d=next((r for r in records if r["id"]==chosen["D"]),None)
    rho,beta=(d["rho"],d["beta"]) if d else (1e-3,16)
    if (control["rho"],control["beta"])!=(rho,beta):
        raise ValueError("CG comparison uses wrong hyperparameters or parent fallback")
    a=gram+beta*gp; a.flat[::len(a)+1]+=rho*variance
    if array_sha(a)!=control["matrix_sha256"] or array_sha(rhs)!=control["rhs_sha256"]:
        raise ValueError("CG matrix/RHS differs from reconstructed original moments")
    cfile=root/control["artifact"]["file"]
    if sha(cfile)!=control["artifact"]["sha256"]:
        raise ValueError("CG artifact pin mismatch")
    pins[str(cfile)]=sha(cfile)
    with np.load(cfile,allow_pickle=False) as data:
        c=data["delta"].copy(); dref=data["reference_D_delta"].copy()
    for method,delta in (("cg",c),("direct",dref)):
        relative=float(np.linalg.norm(a@delta-rhs))/max(1.0,float(np.linalg.norm(rhs)))
        near(relative,control[method]["relative_gradient"],"control "+method+" true residual",atol=1e-12)
    for path,digest in pins.items():
        if sha(path)!=digest:
            raise ValueError("audit input changed during read-only verification")
    result={"schema":"pft.natural14m.sealed-selection-independent-audit.v1","passed":True,
       "selection_sha256":args.selection_sha256,"source_freeze_sha256":sha(args.source_freeze),
       "source_sha256":sha(__file__),"checked_input_pins":pins,"candidate_checks":checks,
       "recomputed_chosen":chosen,"candidate_count":18,"new_model_forward":False,
       "fitting_or_selection_mutation":False,"final_test_split_loaded":False,
       "audit_seconds_separate_from_fit":time.perf_counter()-started,
       "numerical_comparison":"Independent NumPy full-vocabulary compressed CE and raw-row penalties; floating diagnostics, not interval proof.",
       "physical_execution_scope":"Identity records checked against qualified parent; this audit performs no new physical installation."}
    with open(args.out,"x",encoding="utf-8") as handle:
        json.dump(result,handle,sort_keys=True,indent=2,allow_nan=False); handle.write("\n")
    print(json.dumps({"passed":True,"audit_sha256":sha(args.out),"chosen":chosen},sort_keys=True))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("selection","selection-sha256","source-freeze","out"):
        parser.add_argument("--"+name,required=True)
    run(parser.parse_args())
