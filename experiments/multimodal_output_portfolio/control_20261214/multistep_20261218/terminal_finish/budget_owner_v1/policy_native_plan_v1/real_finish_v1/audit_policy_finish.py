"""Independent saved-data reader: no policy, owner, native library or neural framework imports."""
import argparse
from decimal import Decimal, localcontext
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

import numpy as np
import direct_oracle as oracle


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def arr_sha(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()


def main(args):
    p=read(args.protocol)
    report={"schema":"muni-learned-finish-independent-v1","complete":False,"fatal":None,
            "checks":[],"model_calls":0,"native_calls":0,"fit_calls":0,"producer_policy_calls":0}
    log=(args.output/"AUDIT_CASES.jsonl").open("x")
    def check(name,passed,detail):
        row={"name":name,"passed":bool(passed),"detail":detail}
        report["checks"].append(row)
        log.write(json.dumps(row,allow_nan=False)+"\n")
        log.flush()
        os.fsync(log.fileno())
    try:
        if np.__version__!=p["runtime"]["packages"]["numpy"] or any(
                name in sys.modules for name in ("torch","owned_planner","plan_semantics","hia_choice","policy")):
            raise ValueError("The independent reader must not load the producer, policy, gate or model")
        for name,expected in p["source_git_blobs"].items():
            b=(args.protocol.parent/name).read_bytes()
            if hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()!=expected:
                raise ValueError("Frozen source identity changed")
        for name,expected in p["audit_reference_files"].items():
            if sha(args.prefix_root/name)!=expected:
                raise ValueError("Old prefix reference changed")
        if (sha(args.finish_root/"results/RESULT.json")!=p["finish_result_sha256"]
                or sha(args.finish_root/"results/OUTPUTS.npz")!=p["finish_outputs_sha256"]):
            raise ValueError("Old FINISH reference changed")
        result=read(args.output/"RESULT.json")
        ledger=read(args.output/"EXECUTED_LEDGER.json")
        initial,final=result["initial_owner"],result["final_owner"]
        curs=read(args.output/"CURSOR_BINDING.json")
        decisions=read(args.output/"POLICY_DECISIONS.json")
        choice=read(args.output/"HIA_CHOICES.json")
        admission=read(args.output/"HIA_ADMISSION.json")
        data_admission=read(args.output/"DATA_ADMISSION.json")
        finish_admission=read(args.output/"FINISH_DATA_ADMISSION.json")
        policy=read(args.protocol.parent/"policy_core/POLICY.json")
        expected=read(args.protocol.parent/"DEVELOPMENT_EXPECTATION.json")["selected"]
        with np.load(args.output/"OUTPUTS.npz",allow_pickle=False) as z:
            arrays={k:z[k].copy() for k in z.files}
        raw=(args.protocol.parent/"muni_gate.so").read_bytes()
        native_identity={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                         "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
        check("frozen_source_native_admission_and_complete_result",
              result["complete"] and not result["failures"] and result["source_git_blobs"]==p["source_git_blobs"]
              and native_identity==admission["identity"]==p["native_artifact"]["identity"]
              and admission["loaded"] and not admission["torch_imported"] and admission["native_calls_at_admission"]==0
              and not admission["new_compilation"] and not admission["tensor_backend_changed"]
              and choice["binding"]==admission and data_admission["complete"] and not data_admission["torch_imported"]
              and finish_admission["header"]=={"descr":"<f4","fortran_order":False,"shape":[8,768]}
              and finish_admission["header_only"] and not finish_admission["terminal_values_loaded"]
              and not finish_admission["model_loaded"]
              and sha(args.protocol.parent/"policy_core/POLICY.json")==p["policy_sha256"],
              {"native":native_identity,"source_complete":result["complete"]})
        old=read(args.prefix_root/"results/RESULT.json")["cases"][0]
        x,c,z=arrays["state"],arrays["context"],arrays["initial_noise"]
        geometry=all(a.dtype==np.float32 and a.shape==(8,1,768) and np.isfinite(a).all() for a in (x,c,z,arrays["state_after"]))
        state_id=digest({"state_array_sha256":arr_sha(x),"step":0,"clock":0.0,
                         "cursor_total_budget":curs["total_nfe_budget"],"binding_sha256":digest(curs["binding"])})
        check("same_original_current_observations_and_owner_token",geometry and old["key"]==p["cohort_key"]
              and x.tobytes()==z.tobytes()==arrays["state_after"].tobytes()
              and arr_sha(x)==old["initial_noise_sha256"] and arr_sha(c)==old["context_sha256"]
              and curs["step"]==0 and curs["u"]==0 and curs["total_nfe_budget"]==50
              and curs["binding"]["context_sha256"]==arr_sha(c)
              and curs["binding"]["initial_noise_sha256"]==arr_sha(z)
              and initial["state_sha256"]==state_id and initial["binding_sha256"]==digest(curs["binding"])
              and curs["checkpoint"]=={"path_id":p["path_id"],"revision":0,
                                      "binding_sha256":digest(curs["binding"]),"state_sha256":state_id},
              {"state_sha256":arr_sha(x),"context_sha256":arr_sha(c),"checkpoint":curs["checkpoint"]})
        row=decisions["primary"]["decision"]
        plan=decisions["primary"]["plan"]
        with localcontext() as context:
            context.prec=70
            stats=oracle.stats(x,c,z)
            raw_scores,projected=oracle.value_scores(stats,1.0,policy["head0"])
            observed=row["statistics"]+row["scores"]["raw"]+row["scores"]["projected"]
            exact=stats+raw_scores+projected
            baseline=expected["decisions"][0]
            old_values=baseline["statistics"]+baseline["scores"]["raw"]+baseline["scores"]["projected"]
            error=max([abs(oracle.dec(a)-b) for a,b in zip(observed,exact,strict=True)]
                      +[abs(oracle.dec(a)-oracle.dec(b)) for a,b in zip(observed,old_values,strict=True)])
            terminal_eta=(-Decimal(2).ln()*2/32).exp()
            risk_error=abs(oracle.dec(result["terminal_eta"])-terminal_eta)
        semantic={"path_id":p["path_id"],"binding_sha256":initial["binding_sha256"],
                  "initial_state_sha256":initial["state_sha256"],"cap":16,"eta0":1.0,
                  "policy_sha256":p["policy_sha256"]}
        check("independent_decimal_scores_and_risk_semantics",
              error<=Decimal(str(p["scalar_tolerance"])) and risk_error<=Decimal(str(p["scalar_tolerance"]))
              and row["node"]==0 and row["remaining"]==16 and row["eta"]==1.0
              and row["action"]=="finish" and row["new_batch_nfe"]==2 and row["next_node"] is None
              and row["scores"]["continue_column"]==2 and row["scores"]["continue_feasible"]
              and projected[0]>projected[2] and decisions["primary"]==decisions["alias"]
              and result["successful_policy_prepares"]==2
              and result["semantic_binding_sha256"]==plan["context_sha256"]==digest(semantic),
              {"maximum_score_error":str(error),"terminal_eta_error":str(risk_error),"column":2})
        item=choice["records"][0]
        scores=row["scores"]["projected"]
        ranks=[int(scores[0]>scores[2]),int(scores[2]>scores[0]),-(1<<31),-(1<<31)]
        args_expected=[0,16,3,*ranks]
        admitted=[(0,2,1),(1,4,2),(2,16,2)]
        selected=max((i for i,cost,h in admitted if cost<=16 and h<=3),key=lambda i:(ranks[i],-i))
        command={"kind":"terminal","target_step":None,"allowance":2,"continuation_contract":"finish_now"}
        check("one_actual_native_ordinal_choice_and_zero_work_selection",
              choice["native_entered"]==choice["native_completed"]==len(choice["records"])==1
              and item["arguments"]==plan["native_arguments"]==args_expected and item["action"]==selected==0
              and item["command"]==command and item["complete"]
              and item["owner_before"]==item["owner_after"]==decisions["owner"]==initial
              and item["meter_before"]==item["meter_after"]==[0,0,0]
              and item["checkpoint"]==curs["checkpoint"] and plan["owner_receipt_sha256"]==digest(initial)
              and plan["checkpoint"]==[p["path_id"],0,initial["binding_sha256"],initial["state_sha256"]]
              and plan["value_column"]==2 and plan["eta"]==1.0 and plan["remaining"]==16 and plan["horizon"]==3
              and plan["target_step"] is None and plan["allowance"]==2 and plan["native_id"]==0
              and item["decision_file_sha256"]==sha(args.output/"POLICY_DECISIONS.json")
              and decisions["counts_before"]==decisions["counts_after"]==[0,0,0,0,0],
              {"arguments":args_expected,"native_id":selected,"head_column":2,"command":command})
        stage=read(args.output/"STAGE_finish.json")
        operation=final["operations"][0]
        check("one_nonrefundable_terminal_operation_closes_unused_budget",
              len(final["operations"])==1 and result["stages"]==[stage]
              and all(initial[k]==v for k,v in {"cap":16,"terminal_reserve":2,"revision":0,"status":"open",
                  "inherited_calls":0,"entered":0,"completed":0,"remaining_unentered_calls":16}.items())
              and all(final[k]==v for k,v in {"cap":16,"terminal_reserve":2,"revision":2,"status":"closed",
                  "inherited_calls":0,"entered":2,"completed":2,"remaining_unentered_calls":14}.items())
              and all(operation[k]==v for k,v in {"kind":"terminal","allowance":2,"entered":2,"completed":2,
                  "complete":True,"failure":None,"revision_started":1,"revision_closed":2}.items())
              and stage["checkpoint"]==curs["checkpoint"] and stage["owner"]==final
              and stage["required_new_calls"]==stage["entered"]==stage["completed"]==2,
              {"initial":initial,"final":final})
        with np.load(args.finish_root/"results/OUTPUTS.npz",allow_pickle=False) as archive:
            old_terminal=archive[p["finish_output_key"]].copy()
        terminal=arrays["terminal"]
        check("original_paid_finish_endpoint_and_preserved_prefix",
              set(arrays)=={"state","context","initial_noise","state_after","terminal"}
              and terminal.dtype==np.float32 and terminal.shape==(8,768)
              and terminal.tobytes()==old_terminal.tobytes() and arr_sha(terminal)==p["terminal_sha256"]
              and final["state_sha256"]==p["terminal_sha256"] and stage["legacy_terminal"]["terminal_u"]==1
              and stage["legacy_terminal"]["prefix_step"]==0 and stage["legacy_terminal"]["inherited_batch_nfe"]==0,
              {"terminal_sha256":arr_sha(terminal),"prefix_preserved":x.tobytes()==arrays["state_after"].tobytes()})
        flow=ledger["image_flow"]
        dims={"input_proj":(768,768),"t_embedder.mlp.0":(256,768),"t_embedder.mlp.2":(768,768),
              "context_proj.0":(768,768),"context_proj.2":(768,768),
              "final_layer.adaLN_modulation.1":(768,1536),"final_layer.linear":(768,768)}
        for i in range(10):
            for name,size in (("adaLN_modulation.1",(768,2304)),("mlp.fc1",(768,3072)),("mlp.fc2",(3072,768))):
                dims["blocks."+str(i)+"."+name]=size
        predicted={name:{"calls":1 if name.startswith("context_proj") else 2,"in_features":v[0],
                         "out_features":v[1],"mac":(1 if name.startswith("context_proj") else 2)*8*v[0]*v[1]}
                   for name,v in dims.items()}
        route=result["routes"][0]
        check("independent_true_entry_completion_and_linear_mac",
              flow["layers"]==predicted and (flow["batch_calls"],flow["linear_calls"],flow["linear_mac"])==(2,72,1097859072)
              and sum(v["mac"] for v in predicted.values())==1097859072 and ledger["completed_calls"]==2
              and flow["contexts"]=={"conditional":{"batch_calls":1,"sample_calls":8,"linear_calls":37,"mac":553648128},
                   "unconditional_context_none":{"batch_calls":1,"sample_calls":8,"linear_calls":35,"mac":544210944}}
              and len(result["routes"])==1 and route["ledgers_equal"]
              and all(route[k]==2 for k in ("allowance","entered","completed","owner_entered","owner_completed"))
              and route["trace_start"]==0 and route["trace_end"]==2
              and result["actual_new_work"]=={"entered_batch_nfe":2,"completed_batch_nfe":2,"sample_nfe":16,"linear_mac":1097859072},
              predicted)
        original=read(args.prefix_root/"results/EXECUTED_LEDGER.json")["image_flow"]["trace"][:2]
        check("same_original_two_decoder_fields",len(flow["trace"])==2
              and all(r["call"]==i+1 and all(r[k]==original[i][k] for k in p["trace_fields"])
                      for i,r in enumerate(flow["trace"])),{"events":2})
        boundaries=result["boundary_checks"]
        expected_counts=[[0,0,0,0,0]]*3+[[2,2,1097859072,1,1]]*3
        check("risk_alias_stale_plan_and_terminal_reuse_are_zero_work",
              [r["case"] for r in boundaries]==p["boundary_checks"]
              and all(r["native_calls"]==r["model_calls"]==0 and r["owner_unchanged"]
                      and r["counts_before"]==r["counts_after"]==count
                      for r,count in zip(boundaries,expected_counts,strict=True)),boundaries)
        binding=read(args.output/"MODEL_BINDING.json")
        old_binding=read(args.prefix_root/"results/MODEL_BINDING.json")
        check("same_weights_rng_forward_and_no_quality_fit",
              len(binding["before"])==75 and binding["before"]==binding["after"]==old_binding["before"]==old_binding["after"]
              and result["weights_unchanged"] and result["rng_unchanged"] and result["original_forward_restored"]
              and not result["quality_evaluated"]
              and all(result[k]==0 for k in ("training_steps","encoder_calls","clip_calls","new_noise_draws")),
              {"weights":75,"rng_unchanged":result["rng_unchanged"],"policy_refit":False})
        if len(report["checks"])!=10:
            raise AssertionError("The ten registered independent groups changed")
        report["complete"]=all(r["passed"] for r in report["checks"])
    except BaseException:
        report["fatal"]=traceback.format_exc()
    finally:
        log.close()
        with (args.output/"AUDIT.json").open("x") as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
            stream.write("\n")
    print(json.dumps({"complete":report["complete"],"groups":len(report["checks"]),"fatal":report["fatal"]}),flush=True)
    return 0 if report["complete"] else 4


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("output","prefix-root","finish-root","protocol"):
        parser.add_argument("--"+name,type=Path,required=True)
    raise SystemExit(main(parser.parse_args()))
