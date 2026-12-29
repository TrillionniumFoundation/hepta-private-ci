"""One fixed diagnostic; no training, NDU solve, test pixels, or model retry."""
import io
import json
from pathlib import Path
import platform
import sys
import time
import torch
from . import config
from .counts import Counter,snapshot
from .data import load_manifest,load_split
from .evidence import Evidence
from .statistics import describe,fit_train,mixture,ndu_contract

def evaluate(prediction,data,captures,arm,split,gamma,evidence,counter,row):
    from video_metrics import metrics
    context,target,ids=data
    anchor=context[:,-1:].expand(-1,4,-1,-1,-1)
    stats=describe(anchor,prediction,target,ids,captures,evidence,arm+":"+split)
    policy=None
    if gamma is None:
        counter.begin("gamma_fits")
        policy=fit_train(stats["aggregate"],stats["identical_to_COPY"],evidence)
        counter.end("gamma_fits");gamma=policy["gamma"]
    mixed=mixture(anchor,prediction,gamma)
    scores={}
    for name,value in (("COPY",anchor),("final100",prediction),("train_gamma_mixture",mixed)):
        counter.begin("metric_calls")
        scores[name]=metrics(value,target,ids,captures)
        counter.end("metric_calls")
    L0,A,B=(stats["aggregate"][k] for k in ("L0","A","B"))
    for label,expected,actual in (("COPY",L0,scores["COPY"]["mse"]),
        ("final100",L0+2*B+A,scores["final100"]["mse"]),
        ("mixture",L0+2*gamma*B+gamma*gamma*A,scores["train_gamma_mixture"]["mse"])):
        evidence.require(abs(expected-actual)<=config.TOLERANCE,arm+":"+split+":quadratic:"+label,
            {"polynomial":expected,"direct":actual,"absolute_tolerance":config.TOLERANCE})
    stats.update(gamma_evaluated=gamma,metrics=scores,
        COPY_minus_mixture=L0-scores["train_gamma_mixture"]["mse"],
        COPY_minus_final100=L0-scores["final100"]["mse"])
    row["statistics"]=stats
    return stats,policy

def run(root,deadline):
    root=Path(root);evidence=Evidence(root,deadline);counter=Counter(evidence)
    state={"schema":"ndu.video-final100-mixture.actual.v1","complete":False,
        "scope":"fixed final100 weights; train-fit scalar gamma; already-public validation evaluation",
        "cases":[],"parameters":{},"policies":{},"new_holdout":False,
        "old_selected_step0_and_learned_false_preserved":True,"ndu_choice":None,
        "test_pixels_loaded":False,"backwards":0,"optimizer_updates":0,
        "runtime":{"python":platform.python_version(),"torch":torch.__version__}}
    started=time.monotonic();models={};private_before={};status=1
    try:
        evidence.require(sys.flags.isolated and sys.dont_write_bytecode,"-I -B process")
        evidence.require(platform.python_version()=="3.12.3" and torch.__version__=="2.9.1+cpu",
                         "original numerical runtime versions")
        torch.set_num_threads(config.THREADS);torch.set_num_interop_threads(config.INTEROP)
        binding=json.loads(evidence.read("INPUT_BINDING.json"))
        private={r["destination"]:r for r in binding["private_inputs"]}
        raw,manifest=load_manifest(evidence,binding)
        private_before["inputs/video_subset.zip"]=dict(evidence.records[-1])
        train=load_split(raw,manifest,"train",evidence,False)
        parent=root/"deps/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction"
        sys.path.insert(0,str(parent/"residual_v1"));sys.path.insert(1,str(parent))
        from residual_video_models import make_model
        from video_models import pinned_types,parameter_manifest
        types=pinned_types(root/"deps");state["pinned_types_calls"]=1
        with torch.no_grad():
            for arm in config.ARMS:
                counter.begin("initializations");torch.manual_seed(config.SEED)
                model=make_model(arm,types);counter.end("initializations")
                profile=parameter_manifest(model)
                name="inputs/"+arm+".final.pt";pin={k:private[name][k] for k in ("bytes","sha256")}
                weights=evidence.read(name,pin);private_before[name]=dict(evidence.records[-1])
                counter.begin("weight_loads")
                loaded=model.load_state_dict(torch.load(io.BytesIO(weights),map_location="cpu",
                                                       weights_only=True),strict=True)
                evidence.require(not loaded.missing_keys and not loaded.unexpected_keys,
                                 arm+":exact final state dictionary")
                counter.end("weight_loads");model.eval();model.requires_grad_(False)
                for label,value in model.named_parameters():
                    evidence.require(bool(torch.isfinite(value).all()),arm+":finite weight:"+label)
                models[arm]=model
                state["parameters"][arm]={"original_profile":profile,"before":snapshot(model),"after":None}
                counter.attach(model,arm)
                row={"arm":arm,"split":"train","started":True,"complete":False,"checkpoint":pin,"step":100}
                state["cases"].append(row)
                predicted=counter.predict(model,train[0],arm,"train")
                data=predicted.detach().cpu().numpy().astype("<f4",copy=False).tobytes()
                row["prediction"]=evidence.write(arm+".train.prediction.f32le",data)
                row["prediction"].update(shape=list(predicted.shape),dtype="<f4")
                stats,policy=evaluate(predicted,train,list(config.SPLITS["train"]),
                    arm,"train",None,evidence,counter,row)
                state["policies"][arm]=policy
                row["ndu_polynomial_input"]=ndu_contract("train",stats["per_capture"],policy)
                row["complete"]=True;evidence.json(arm+".TRAIN.json",row)
            state["policy_before_validation"]=evidence.json("TRAIN_POLICIES.json",
                {"schema":"ndu.video-final100-mixture.train-policy.v1","policies":state["policies"],
                 "validation_loaded":False,"test_loaded":False,"fit_only_train":True,
                 "arm_order":list(config.ARMS)})
            validation=load_split(raw,manifest,"validation",evidence,True)
            for arm in config.ARMS:
                row={"arm":arm,"split":"validation","started":True,"complete":False,"step":100}
                state["cases"].append(row)
                predicted=counter.predict(models[arm],validation[0],arm,"validation")
                data=predicted.detach().cpu().numpy().astype("<f4",copy=False).tobytes()
                row["prediction"]=evidence.write(arm+".validation.prediction.f32le",data)
                row["prediction"].update(shape=list(predicted.shape),dtype="<f4")
                stats,unused=evaluate(predicted,validation,list(config.SPLITS["validation"]),
                    arm,"validation",state["policies"][arm]["gamma"],evidence,counter,row)
                old=next(r for r in binding["old_selected_outcome"] if r["kind"]==arm)
                expected=old["final_validation"];actual=stats["metrics"]["final100"]
                pairs=[("global",expected["mse"],actual["mse"])]
                pairs += [(name,expected["per_capture"][name]["mse"],actual["per_capture"][name]["mse"])
                          for name in config.SPLITS["validation"]]
                pairs += [("horizon"+str(i+1),expected["per_horizon"][i]["mse"],
                           actual["per_horizon"][i]["mse"]) for i in range(4)]
                for label,left,right in pairs:
                    evidence.require(abs(left-right)<=config.TOLERANCE,
                        arm+":original final100 validation:"+label,
                        {"old":left,"new":right,"absolute_tolerance":config.TOLERANCE})
                row.update(old_selected_step=old["selected_step"],old_validation_mse=old["validation_mse"],
                           validation_used_for_gamma_fit=False)
                row["ndu_polynomial_input"]=ndu_contract("validation",stats["per_capture"],state["policies"][arm])
                row["complete"]=True;evidence.json(arm+".VALIDATION.json",row)
            for arm,model in models.items():
                state["parameters"][arm]["after"]=snapshot(model)
                evidence.require(state["parameters"][arm]["before"]==state["parameters"][arm]["after"],
                                 arm+":all parameters unchanged")
            for name,before in private_before.items():
                evidence.read(name,{k:private[name][k] for k in ("bytes","sha256")})
                evidence.require(before["before"]==evidence.records[-1]["after"],"input metadata unchanged:"+name)
            evidence.require(counter.totals==config.EXPECTED and counter.attempts==config.EXPECTED,
                "entire fixed operation inventory",{"attempted":counter.attempts,"completed":counter.totals})
            evidence.require(all(r["returned"] for r in counter.calls),"all forward/hooks returned")
            evidence.require([r["member"] for r in evidence.archive_reads]==[
                "manifest.json","UPSTREAM_README.md","ATTRIBUTION.md","train.rgb8","validation.rgb8"]
                and all(r["complete"] for r in evidence.archive_reads),"no test or undeclared decompression")
            status=0
    except BaseException as exc:
        if evidence.first_error is None:evidence.error(exc,"scientific-diagnostic")
    finally:
        counter.close()
        state.update(first_error=evidence.first_error,cleanup_errors=evidence.cleanup_errors,
            complete=status==0 and evidence.first_error is None and not evidence.cleanup_errors,
            calls=counter.calls,counts_attempted=counter.attempts,counts_completed=counter.totals,
            checks=evidence.checks,input_reads=evidence.records,archive_reads=evidence.archive_reads,
            archive_decoded_bytes=evidence.archive_decoded_bytes,
            outputs_before_result=evidence.artifacts.copy(),read_bytes=evidence.read_bytes,
            write_bytes_before_result=evidence.normal_written,elapsed_seconds=time.monotonic()-started)
        try:
            receipt=evidence.json("RESULT.json",state,True)
            index=evidence.json("OUTPUT_INDEX.json",
                {"schema":"ndu.video-final100-mixture.output-index.v1","outputs":evidence.artifacts.copy(),
                 "result":receipt,"includes_index_itself":False},True)
        except BaseException as exc:evidence.error(exc,"final-result-or-index",True);status=1
        if not state["complete"] or evidence.cleanup_errors:status=1
        print(json.dumps({"schema":"ndu.video-final100-mixture.stdout.v1","complete":status==0,
            "first_error":evidence.first_error,"cleanup_errors":evidence.cleanup_errors,
            "counts_attempted":counter.attempts,"counts_completed":counter.totals,
            "normal_written":evidence.normal_written,"emergency_written":evidence.emergency_written,
            "result":locals().get("receipt"),"index":locals().get("index")},
            sort_keys=True,allow_nan=False),flush=True)
    return status
