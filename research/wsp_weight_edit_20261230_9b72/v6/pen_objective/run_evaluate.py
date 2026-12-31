"""Fixed replay of frozen actual PenDigits candidates; no fitting or selection."""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import resource
import signal
import time
import numpy as np
import scipy
import weight_edit_core as core
from run_fit import checked, encode, pin, put, Meter


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--protocol",required=True);parser.add_argument("--sha256",required=True)
    args=parser.parse_args();raw=Path(args.protocol).read_bytes()
    core.require(hashlib.sha256(raw).hexdigest()==args.sha256,"reviewed frozen replay protocol")
    protocol=json.loads(raw);here=Path(__file__).resolve().parent
    core.require(protocol["schema"]=="hepta.wsp.pen-v6.eval-protocol.v1","declared replay contract")
    for name,entry in protocol["sources"].items():
        core.require(pin(here/name)==entry,"complete pinned replay source: "+name)
    core.require(all(os.environ.get(n)=="1" for n in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")),"single-thread BLAS")
    out=Path(protocol["output"]);out.mkdir(exist_ok=False)
    started,cpu=time.monotonic(),time.process_time()
    result={"schema":"hepta.wsp.pen-v6.eval-result.v1","status":"FAILED_OR_PARTIAL","execution_completed":False,
      "protocol_sha256":args.sha256,"scope":"actual frozen PenDigits checkpoint; separate from unavailable speech CURRENT and Pocket4",
      "new_training_steps":0,"new_candidate_selection":False,"production_adoption":False,
      "test_historically_exposed_to_project":True,"new_pristine_generalization_claimed":False,
      "runtime":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__}}
    def timeout(_a,_b):
        raise TimeoutError("fixed 180-second replay deadline")
    signal.signal(signal.SIGALRM,timeout);signal.alarm(180)
    meter=Meter(out,result)
    try:
        original_inputs={k:{"path":r["path"],**pin(r["path"])} for k,r in protocol["inputs"].items()}
        for r in protocol["inputs"].values():
            checked(r)
        manifest=json.loads(checked(protocol["inputs"]["candidates"]))
        fit=json.loads(checked(protocol["inputs"]["fit_result"]))
        core.require(fit["execution_completed"] and fit["candidate_manifest"]["sha256"]==protocol["inputs"]["candidates"]["sha256"],"successful exact fit/selection lineage")
        core.require(manifest["fit_protocol_sha256"]==fit["protocol_sha256"]==protocol["fit_protocol_sha256"],"same frozen fit protocol")
        source=Path(protocol["inputs"]["feature_source"]["path"])
        spec=importlib.util.spec_from_file_location("frozen_pen_replay_v6",source)
        pen=importlib.util.module_from_spec(spec);spec.loader.exec_module(pen)
        test_raw=checked(protocol["inputs"]["test"])
        values=np.loadtxt(io.BytesIO(test_raw),delimiter=",",dtype=np.int64)
        core.require(values.shape==(3498,17) and ((values[:,:16]>=0)&(values[:,:16]<=100)).all()
                     and ((values[:,16]>=0)&(values[:,16]<10)).all(),"all official 3498 coordinate/label records")
        xy=values[:,:16].reshape(3498,8,2).astype(np.float64);labels=values[:,16].copy()
        meter.emit("actual_feature_pass_started",{"examples":3498})
        features=pen.features(xy)["mixed"]
        meter.emit("actual_feature_pass_completed",{"examples":3498})
        meter.emit("actual_checkpoint_load_started",{"method":"unchanged"})
        with np.load(protocol["inputs"]["checkpoint"]["path"],allow_pickle=False) as z:
            bank={k:z[k].copy() for k in z.files}
        meter.emit("actual_checkpoint_load_completed",{"method":"unchanged"})
        original_ids=core.bank_identity(bank)
        core.require(original_ids==fit["checkpoint_parameter_identities"],"same full parent bank")
        saved={k:v.copy() for k,v in bank.items()}
        baseline_logits=meter.readout(lambda:pen.logits(bank,"mixed",features),3498,"parent test")
        baseline=core.quality(baseline_logits,labels)
        core.require(baseline["correct"]==2909,"retained official-test baseline parity")
        result["datasets"]={"examples":3498,"features":core.identity(features),"raw_coordinates":core.identity(values[:,:16]),
                             "labels":core.identity(labels),"official_mirror_sha256":protocol["inputs"]["test"]["sha256"]}
        result["methods"]={"unchanged":baseline};result["restores"]=[]
        put(out,"unchanged.quality.json",encode(baseline));meter.emit("baseline_quality_frozen")
        candidates={r["method"]:r for r in manifest["candidates"]}
        core.require(set(candidates)==set(protocol["method_order"]),"complete six candidate coverage")
        candidate_files_before={}
        for method in protocol["method_order"]:
            r=candidates[method];path=Path(protocol["candidate_directory"])/r["file"]
            checked({"path":str(path),**{k:r[k] for k in ("bytes","sha256")}})
            candidate_files_before[str(path)]=pin(path)
            meter.emit("actual_checkpoint_load_started",{"method":method})
            with np.load(path,allow_pickle=False) as z:
                actual={k:z[k].copy() for k in z.files}
            meter.emit("actual_checkpoint_load_completed",{"method":method})
            core.require(core.bank_identity(actual)==r["all_parameter_identities"],"actual candidate complete tensor identity")
            core.require(all(core.identity(actual[k])==original_ids[k] for k in bank if k not in ("mixed_W","mixed_b")),"all unselected tensors exactly preserved")
            try:
                meter.emit("selected_install_started",{"method":method})
                bank["mixed_W"][:]=actual["mixed_W"];bank["mixed_b"][:]=actual["mixed_b"]
                core.require(core.bank_identity(bank)==r["all_parameter_identities"],"actual installation matches candidate manifest")
                meter.emit("selected_install_completed",{"method":method})
                logits=meter.readout(lambda:pen.logits(bank,"mixed",features),3498,"candidate test "+method)
                q=core.quality(logits,labels)
                pred=np.array(q["predictions"]);old=np.array(baseline["predictions"])
                q["versus_parent"]={"fixed":int(((pred==labels)&(old!=labels)).sum()),
                   "regressed":int(((pred!=labels)&(old==labels)).sum()),"changed":int((pred!=old).sum()),
                   "terminal_NDU_delta":q["terminal_NDU"]-baseline["terminal_NDU"],
                   "CE_delta":q["mean_CE"]-baseline["mean_CE"]}
                q["candidate_file"]={k:r[k] for k in ("file","bytes","sha256","generation")}
                result["methods"][method]=q
                put(out,method+".quality.json",encode(q));meter.emit("candidate_quality_frozen",{"method":method})
            finally:
                meter.emit("selected_restore_started",{"method":method})
                bank["mixed_W"][:]=saved["mixed_W"];bank["mixed_b"][:]=saved["mixed_b"]
            core.require(core.bank_identity(bank)==original_ids,"complete parent byte restoration")
            restored=meter.readout(lambda:pen.logits(bank,"mixed",features),3498,"restore test "+method)
            core.require(np.array_equal(restored,baseline_logits),"3498 original logits exactly restored")
            result["restores"].append({"method":method,"complete_tensor_identity":True,"complete_original_logits_bitwise_equal":True,
                                       "logits":core.identity(restored)})
            meter.emit("selected_restore_completed",{"method":method})
        comparisons=[]
        for left in ("direct","CE","NDU"):
            for right in ("unchanged","zero","constant","permuted","direct","CE","NDU"):
                if left==right:
                    continue
                a=result["methods"][left];b=result["methods"][right]
                ap=np.array(a["predictions"]);bp=np.array(b["predictions"])
                ay=np.array(a["terminal_log_score"]);by=np.array(b["terminal_log_score"])
                comparisons.append({"left":left,"right":right,"correct_delta":a["correct"]-b["correct"],
                  "left_fixes":int(((ap==labels)&(bp!=labels)).sum()),"left_regressions":int(((ap!=labels)&(bp==labels)).sum()),
                  "NDU_delta":a["terminal_NDU"]-b["terminal_NDU"],"CE_delta":a["mean_CE"]-b["mean_CE"],
                  "log_score_better":int((ay>by).sum()),"log_score_equal":int((ay==by).sum()),"log_score_worse":int((ay<by).sum())})
        result["comparisons"]=comparisons
        after={k:{"path":r["path"],**pin(r["path"])} for k,r in protocol["inputs"].items()}
        core.require(original_inputs==after and all(pin(p)==v for p,v in candidate_files_before.items()),"all source/input/candidate files unchanged")
        result["identities_before"]=original_inputs;result["identities_after"]=after
        result["candidate_files_checked_before_after"]=candidate_files_before
        c=meter.counts
        core.require(c["actual_checkpoint_load_completed"]==7 and c["actual_feature_pass_completed"]==1
                     and c["actual_detector_batch_completed"]==13 and c["actual_detector_example_completions"]==45474
                     and c["selected_install_completed"]==c["selected_restore_completed"]==6,"actual complete replay counts")
        result["terminal_quality_groups"]=len(result["methods"])
        result["external_label_terminal_words"]=sum(v["samples"] for v in result["methods"].values())
        result["fixed_nonexecution_counts"]={"new_training_steps":0,"original_file_writes":0}
        result["status"]="COMPLETED_ALL_FIXED_ACTUAL_CANDIDATES_AND_EXACT_RESTORES"
        result["execution_completed"]=True
    except BaseException as error:
        result["error"]={"type":type(error).__name__,"message":str(error)}
    finally:
        signal.alarm(0)
        meter.close()
        result.update(wall_seconds=time.monotonic()-started,CPU_seconds=time.process_time()-cpu,
                      peak_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
        put(out,"RESULT.private.json",encode(result))
    print(json.dumps({"status":result["status"],"output":str(out),"CPU_seconds":result["CPU_seconds"],"wall_seconds":result["wall_seconds"]}))
    return 0 if result["execution_completed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
