"""Retained evidence audit after quiescence; no model or inverse root solves."""
import math
from runner_common import regular, decode, identity, FREEZE_SHA, INPUT_SHA

RIDGES=(1e-6,1e-3,1.0,1e3)
CAPS=dict(model_batches=72,model_rows=576,model_dense_macs=415531008,
    pca_calls=5,pca_dense_macs=1003520,ridge_solves=849,ridge_dense_macs=39696192,
    fold_calls=17,fold_dense_macs=40108032,head_calls=19,head_rows=448,
    head_dense_macs=132349952,ndu_roots=15,ndu_bisections=1200,
    dense_macs=628688704,backward_calls=0)

def require(condition,label):
    if not condition:
        raise ValueError(label)

def finite(x):
    require(type(x) in (int,float) and math.isfinite(x),"finite scalar")
    return x

def retained(x,c):
    return finite(x)<=finite(c)+2e-12+2e-10*abs(c)

def summary(item):
    losses=item["per_example_mse"]
    require(type(losses) is list and len(losses)==64 and
            all(0<=finite(x)<=4 for x in losses),"64 finite PCM losses")
    require(abs(sum(losses)/64-finite(item["speech_mean_mse"]))<=2e-12,"PCM mean")
    u=item["common_ndu"]; value,mean,var=(finite(u[k]) for k in ("value","mean","variance"))
    require(-4<=value<=0 and -4<=mean<=0 and 0<=var<=4,"NDU domain")
    rhs=mean-.1*(math.sqrt(1+var)-1)
    require(abs(rhs-finite(u["rhs"]))<=2e-12 and
            abs(1.02*value+.005*math.log(math.cosh(value))-rhs)<=2e-12 and
            0<=finite(u["root_absolute_residual"])<=2e-12,"retained NDU equation")
    return item["speech_mean_mse"]

def pca(r,rows):
    s=r["centered_singular_values"]
    require(r["train_rows"]==list(rows) and r["fit_row_count"]==len(rows)
            and r["rank"]==8 and r["target_used_for_preprocessing"] is False
            and len(s)==min(len(rows),64)
            and all(0<=finite(x) for x in s)
            and all(a>=b for a,b in zip(s,s[1:])),"train-only PCA declaration")
    require(0<=finite(r["svd_scaled_reconstruction_residual"])<=1e-10 and
            0<=finite(r["projection_orthogonal_max_error"])<=1e-10 and
            s[7]>1e-12*max(1,s[0]) and
            s[7]-s[8]>1e-8*max(s[0],1e-300),"PCA numerical gates")

def head(r,rows,ridge):
    groups=r["groups"]
    require(r["train_rows"]==list(rows) and r["ridge"]==ridge and r["dimension"]==9
            and r["mask_groups"]==len(groups) and 1<=len(groups)<=len(rows)+1
            and r["penalty_includes_intercept"] is True
            and r["transformed_target_surrogate"] is True
            and sum(g["columns"] for g in groups)==4096,"fixed masked ridge")
    for i,g in enumerate(groups):
        require(g["group"]==i and type(g["columns"]) is int and 1<=g["columns"]<=4096
                and 0<=g["active_rows"]<=len(rows)
                and 0<=finite(g["scaled_normal_residual"])<=1e-10,"ridge group residual")
    require(r["maximum_scaled_normal_residual"]==max(g["scaled_normal_residual"] for g in groups),
            "maximum ridge residual")

def selections(cv,sel):
    require(cv["schema"]=="hepta.speech-speakerfold-rank8-cv-selection.v1"
            and cv["rank"]==8 and cv["validation_used"] is False and cv["test_used"] is False
            and cv["actual_speaker_membership_verified"] is True
            and cv["encoder_pretrained_on_original_training_speakers"] is True
            and cv["speaker_metadata_used_only_for_training_fold_assignment"] is True
            and cv["label_values_fed_to_model"] is False
            and cv["speakers"]==4 and len(cv["folds"])==4,"training speaker CV")
    expected_ridge=[]
    for i,f in enumerate(cv["folds"]):
        held=list(range(16*i,16*(i+1))); train=[j for j in range(64) if j not in held]
        require(f["fold"]==i and f["held_rows"]==held and f["training_rows"]==train
                and (f["training_speakers"],f["held_speakers"])==(3,1)
                and len(f["fits"])==4,"complete disjoint fold roster")
        pca(f["subspace"],train)
        for fit,ridge in zip(f["fits"],RIDGES):
            require(fit["ridge"]==ridge,"four fixed lambda order")
            head(fit["head"],train,ridge)
            expected_ridge.extend((48,9,g["columns"],float(ridge),g["group"])
                                  for g in fit["head"]["groups"])
    rows=cv["candidates"]
    require(len(rows)==4 and tuple(r["ridge"] for r in rows)==RIDGES,"four OOF candidates")
    for row in rows:
        summary(row["summary"])
    ridge=min(rows,key=lambda r:(-r["summary"]["common_ndu"]["value"],r["ridge"]))["ridge"]
    require(ridge==cv["selected_ridge"],"training OOF F64 ordering")
    require(sel["schema"]=="hepta.speech-speakerfold-rank8-selection.v1"
            and sel["lambda_selected_on_training_oof_only"] is True
            and sel["validation_used_for_fixed_adoption_gate"] is True
            and sel["validation_used_for_lambda_or_rank"] is False
            and sel["test_used_for_selection"] is False
            and sel["selected_before_any_test_forward"] is True
            and sel["pristine_confirmation"] is False
            and sel["old_validation_and_test_previously_exposed"] is True,"adoption semantics")
    rows=sel["candidates"]
    require(len(rows)==3 and {r["name"] for r in rows}=={"original","silence","rank8"},
            "complete adoption candidate set")
    by={r["name"]:r for r in rows}
    for row in rows:
        for split in ("train","validation"):
            loss=summary(row[split])
            ceiling=min(by[name][split]["speech_mean_mse"] for name in ("original","silence"))
            require(row[split+"_ceiling"]==ceiling and type(row[split+"_retained"]) is bool
                    and row[split+"_retained"]==retained(loss,ceiling),"fixed retention gate")
    eligible=[r for r in rows if r["train_retained"] and r["validation_retained"]]
    selected=min(eligible,key=lambda r:(-r["validation"]["common_ndu"]["value"],r["name"]))["name"] if eligible else None
    require(selected==sel["selected"],"fixed adoption ordering")
    return ridge,selected,expected_ridge

def quote(kind,d):
    if kind=="model":
        require(d["rows"]==8 and d["kind"] in ("image","speech"),"model quote")
        m=8*(312832 if d["kind"]=="image" else 925696)
        return dict(model_batches=1,model_rows=8,model_dense_macs=m,dense_macs=m)
    if kind=="pca":
        n=d["rows"]; require(n in (48,64) and (d["columns"],d["rank"])==(64,8),"PCA quote")
        m=n*min(n,64)*64+64*8*8+n*64*8
        return dict(pca_calls=1,pca_dense_macs=m,dense_macs=m)
    if kind=="ridge":
        n,dim,k=d["rows"],d["dimension"],d["columns"]
        require(n in (48,64) and dim==9 and 1<=k<=4096,"ridge quote")
        m=n*dim*dim+n*dim*k+dim*dim*k
        return dict(ridge_solves=1,ridge_dense_macs=m,dense_macs=m)
    if kind=="fold":
        require((d["rank"],d["hidden"],d["outputs"])==(8,64,4096),"fold quote")
        m=64*8*4096+64*4096
        return dict(fold_calls=1,fold_dense_macs=m,dense_macs=m)
    if kind=="head":
        n=d["rows"]
        require(n in (16,64) and (d["rank"],d["hidden"],d["outputs"])==(8,64,4096),"head quote")
        m=n*(64*8+8*4096+64*4096)
        return dict(head_calls=1,head_rows=n,head_dense_macs=m,dense_macs=m)
    require(kind=="ndu" and (d["atoms"],d["bisections"])==(128,80),"NDU quote")
    return dict(ndu_roots=1,ndu_bisections=80)

def ledger(events,cv_pin,sel_pin,ridge,selected,expected_ridges):
    counts={k+s:0 for k in CAPS if k!="backward_calls" for s in ("_attempted","_completed")}
    counts["backward_calls"]=0
    cv_sealed=selection_sealed=False
    pending=None; operation=0; previous_time=0.0
    ridge_begins=[]; pca_begins=[]; head_rows=[]; ndu_labels=[]
    model_buckets={}; hidden_operations={}; finishes=[]
    for i,event in enumerate(events):
        require(type(event["sequence"]) is int and event["sequence"]==i,"event sequence")
        elapsed=finite(event["elapsed_seconds"])
        require(elapsed>=previous_time,"monotonic event time"); previous_time=elapsed
        kind,d=event["kind"],event["detail"]
        if d.get("split")=="validation":
            require(cv_sealed,"validation preceded training-only seal")
        if d.get("split")=="test":
            require(selection_sealed and selected is not None,"test preceded adoption seal")
        if kind.endswith(".begin"):
            basic=kind[:-6]
            require(pending is None and type(d["operation"]) is int and d["operation"]==operation,
                    "sequential admitted operation")
            charge=quote(basic,d); pending=(operation,basic,charge); operation+=1
            for k,v in charge.items():
                counts[k+"_attempted"]+=v
                require(counts[k+"_attempted"]<=CAPS[k],"work bound")
            if basic=="ridge":
                ridge_begins.append((d["rows"],d["dimension"],d["columns"],d["ridge"],d["group"]))
            elif basic=="pca":
                pca_begins.append(d["rows"])
            elif basic=="head":
                head_rows.append(d["rows"])
            elif basic=="ndu":
                ndu_labels.append((d["split"],d["label"]))
            elif basic=="model":
                key=(d["kind"],d["split"],d["phase"])
                model_buckets.setdefault(key,[]).append(d["first_row"])
                if d["kind"]=="speech" and d["phase"]=="original":
                    hidden_operations.setdefault(d["split"],[]).append(d["operation"])
        elif kind.endswith(".end"):
            basic=kind[:-4]
            require(pending is not None and pending[:2]==(d["operation"],basic),"matched completion")
            for k,v in pending[2].items():
                counts[k+"_completed"]+=v
            pending=None
        elif kind=="cv_selection.committed":
            require(not cv_sealed and pending is None and d==dict(ridge=ridge,identity=cv_pin),
                    "one exact training-only seal")
            cv_sealed=True
        elif kind=="selection.committed":
            require(cv_sealed and not selection_sealed and pending is None
                    and d==dict(selected=selected,identity=sel_pin),"one exact adoption seal")
            selection_sealed=True
        elif kind=="computation.finished":
            finishes.append(d)
        else:
            raise ValueError("unknown event")
    require(pending is None and cv_sealed and selection_sealed and len(finishes)==1,
            "complete operation/selection chain")
    require(ridge_begins==expected_ridges and pca_begins==[48]*4+[64],"actual fit roster")
    require(head_rows==[16]*16+[64]*2+([64] if selected=="rank8" else []),"actual head roster")
    expected_models={(k,s,"original") for k in ("image","speech") for s in ("train","validation")}
    if selected is not None:
        expected_models|={(k,"test","original") for k in ("image","speech")}
        expected_models|={("speech",s,"selected_actual_weights") for s in ("train","validation","test")}
    require(set(model_buckets)==expected_models and
            all(v==list(range(0,64,8)) for v in model_buckets.values()),"actual model roster")
    expected_ndu=[("train","original"),("train","silence")]
    expected_ndu += [("train","oof_"+str(i)) for i in range(4)]
    expected_ndu += [("train","rank8_refit"),("validation","original"),
                     ("validation","silence"),("validation","rank8_refit")]
    if selected is not None:
        expected_ndu += [("test","original"),("test","silence")]
        expected_ndu += [(s,"actual_selected") for s in ("train","validation","test")]
    require(ndu_labels==expected_ndu,"instrumented NDU call roster")
    return counts,hidden_operations,finishes[0]

def review(results,environment):
    raw=regular(results/"RESULT.json",cap=1024**2); r=decode(raw)
    require(r.get("schema")=="hepta.speech-speakerfold-rank8.v1"
        and r.get("status") in {"COMPLETED","COMPLETED_NO_ELIGIBLE_CANDIDATE","COMPLETED_REJECTED_ACTUAL_GATE"}
        and r.get("source_freeze_sha256")==FREEZE_SHA and r.get("input_manifest_sha256")==INPUT_SHA
        and r.get("production_adoption_authorized") is False and r.get("pristine_confirmation") is False
        and r.get("validation_test_previously_exposed") is True
        and r.get("protocol_informed_by_previously_exposed_development_results") is True
        and r.get("versions")==environment and r.get("source_files")==42,"rank-eight result contract")
    cv_raw=regular(results/"CV_SELECTION.json",cap=1024**2); cv=decode(cv_raw); cv_pin=identity(cv_raw)
    sel_raw=regular(results/"SELECTION.json",cap=1024**2); sel=decode(sel_raw); sel_pin=identity(sel_raw)
    ridge,selected,expected_ridges=selections(cv,sel)
    require(r["cv_selection_identity"]==cv_pin and sel["cv_selection_identity"]==cv_pin
        and r["selection_identity"]==sel_pin and r["candidates"]==sel["candidates"]
        and r["selected"]==selected and r["selected_ridge"]==ridge
        and sel["selected_ridge"]==ridge,"sealed cross-document identity")
    full=r["full_fit"]; pca(full["subspace"],range(64)); head(full["head"],range(64),ridge)
    expected_ridges.extend((64,9,g["columns"],float(ridge),g["group"]) for g in full["head"]["groups"])
    event_raw=regular(results/"EVENTS.jsonl",cap=4*1024**2)
    events=[decode(line) for line in event_raw.splitlines()]
    require(1<=len(events)<=4096 and all(len(line)<=8192 for line in event_raw.splitlines()),"bounded events")
    counts,hidden_ops,finish=ledger(events,cv_pin,sel_pin,ridge,selected,expected_ridges)
    work=r["work"]
    require(work["counters"]==counts and work["caps"]==CAPS and not work["pending_operations"]
        and work["events"]==len(events) and work["event_bytes"]==len(event_raw),"recomputed work")
    env=decode(regular(results/"private"/"ENVIRONMENT.private.json",cap=65536))
    require(env["python"].split()[0]==environment["python"] and env["torch"]==environment["torch"]
        and env["numpy"]==environment["numpy"] and env["torch_cuda_build"] is None
        and env["gpu_initialized"] is False and len(env["affinity"])==1
        and (env["threads"],env["interop_threads"])==(1,1)
        and env["address_space"]==[16*1024**3]*2,"actual exact CPU environment")
    for name,pin in r["private_artifacts"].items():
        require("/" not in name and "\\" not in name and name not in ("",".",".."),"private basename")
        regular(results/"private"/name,pin)
    for split,operations in hidden_ops.items():
        meta=decode(regular(results/"private"/("HIDDEN."+split+".META.private.json")))
        expected_rows=[b*64+j for b in range(4) for j in range(16)] if split=="train" else list(range(64))
        require(meta["schema"]=="hepta.speech-speakerfold-rank8-hidden-cache.v1"
            and meta["split"]==split and meta["shape"]==[64,64] and meta["dtype"]=="float64"
            and meta["input_manifest_sha256"]==INPUT_SHA and meta["scientific_source_freeze_sha256"]==FREEZE_SHA
            and meta["hidden_identity"]==r["private_artifacts"]["HIDDEN."+split+".npy"]
            and meta["extraction"]==dict(capture_count=8,model_batches_completed=8,model_rows=64,
                operation_tokens=operations,model_dense_macs=64*925696,model_phase="original")
            and [x["local_row"] for x in meta["rows"]]==list(range(64))
            and [x["source_row"] for x in meta["rows"]]==expected_rows,"hidden cache source provenance")
    accepted=quality=rollback=False
    for key in ("actual_candidate_accepted","candidate_rejected_and_rolled_back","speech_development_mse_below_silence"):
        require(type(r[key]) is bool,"strict scientific outcome bool")
    if selected is None:
        require(r["status"]=="COMPLETED_NO_ELIGIBLE_CANDIDATE" and r["test_scored"] is False
            and not r["changed_parameter_names"] and not r["actual_candidate_accepted"]
            and not r["candidate_rejected_and_rolled_back"] and not r["speech_development_mse_below_silence"]
            and finish==dict(status="no_eligible_candidate")
            and r["final_in_memory_parameter_identities"]==r["before_parameter_identities"]
            and not (results/"private"/"SELECTED_PROVISIONAL.speech.pt").exists(),"no eligible outcome")
    else:
        for split in ("train","validation","test"):
            summary(r["final"][split])
        gates={s:retained(r["final"][s]["speech_mean_mse"],min(
            r["baselines"][s][k]["speech_mean_mse"] for k in ("original_summary","silence_summary")))
            for s in ("train","validation")}
        accepted=all(gates.values()); rollback=not accepted
        require(r["actual_admission_gates"]==gates and r["actual_candidate_accepted"]==accepted
            and r["candidate_rejected_and_rolled_back"]==rollback and r["test_scored"] is True,
            "actual model retention gates")
        before,after,final=(r[k] for k in ("before_parameter_identities","after_parameter_identities",
                                         "final_in_memory_parameter_identities"))
        require(set(before)==set(after)==set(final),"complete parameter identity domain")
        changed=[k for k in before if before[k]!=after[k]]
        require(changed==r["changed_parameter_names"]
            and set(changed)<={"speech.decoder.2.weight","speech.decoder.2.bias"}
            and final==(after if accepted else before) and r["backward_calls"]==0
            and r["retained_checkpoint_is_provisional_selected_candidate"] is True,"two tensor edit and rollback")
        status="COMPLETED" if accepted else "COMPLETED_REJECTED_ACTUAL_GATE"
        quality=bool(accepted and selected=="rank8" and all(
            r["final"][s]["speech_mean_mse"]<r["baselines"][s]["silence_summary"]["speech_mean_mse"]-2e-12
            for s in ("validation","test")))
        require(r["status"]==status and r["speech_development_mse_below_silence"]==quality
            and finish==dict(status=status,selected=selected,quality=quality),"descriptive quality outcome")
    return dict(schema="hepta.speech-speakerfold-rank8-result-review.v1",passed=True,
        scientific_status=r["status"],selected=selected,selected_ridge=ridge,
        actual_candidate_accepted=accepted,actual_gate_rollback=rollback,
        speech_development_mse_below_silence=quality,production_adoption_authorized=False,
        source_freeze_sha256=FREEZE_SHA,result_identity=identity(raw),event_identity=identity(event_raw),
        cv_selection_identity=cv_pin,selection_identity=sel_pin,event_count=len(events),
        work_recomputed=counts,private_hidden_split_count=len(hidden_ops),
        selected_before_test_verified=True,lambda_before_validation_verified=True,
        scalar_selection_scope="fixed 80-step binary64 ordering, not interval-separated real NDU optimality",
        wrapper_new_model_calls=0,wrapper_new_inverse_solves=0,
        environment_projection=dict(python=env["python"].split()[0],torch=env["torch"],numpy=env["numpy"],
            affinity=env["affinity"],threads=env["threads"],interop_threads=env["interop_threads"],
            address_space=env["address_space"]))
