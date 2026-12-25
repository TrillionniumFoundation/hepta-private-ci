"""Public-file whitelist staging and protocol construction only; no NN/optimizer.

Run once to create a reviewable draft. No scientific module is imported. All
norm definitions below concern already-produced, immutable public-model heads.
"""
import ast
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import resource
import time
import numpy as np

ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent


def sha(data): return hashlib.sha256(data).hexdigest()
def pin(path):
    data=path.read_bytes()
    return {"path":str(path.relative_to(ROOT)),"bytes":len(data),"sha256":sha(data)}
def dump(path,value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
def canonical(values):
    h=hashlib.sha256()
    for key in sorted(values):
        a=values[key]
        h.update(key.encode());h.update(b"\0");h.update(a.dtype.str.encode());h.update(b"\0")
        h.update(",".join(map(str,a.shape)).encode());h.update(b"\0");h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def main():
    start=time.monotonic()
    assert not (ROOT/"PROTOCOL_FOR_REVIEW.json").exists()
    (ROOT/"inputs").mkdir(exist_ok=False)
    (ROOT/"provenance").mkdir(exist_ok=False)
    official="official_source_snapshot/downloads/hf/weights/instances/ncc5c260f/"
    mapping={
        "inputs/model.npz":official+"model.npz",
        "inputs/evidence.npz":official+"evidence.npz",
        "inputs/forward.py":official+"forward.py",
        "inputs/model_spec.json":official+"model_spec.json",
        "inputs/train65.npz":"recovery_inputs/train65.npz",
        "inputs/TRAIN65_LITERAL.json":"recovery_inputs/TRAIN65_LITERAL.json",
        "inputs/test_inputs.npz":"recovery_inputs/test_inputs.npz",
        "inputs/PRIOR_CANDIDATE_HEADS.npz":"recovery_actual_v1/CANDIDATE_HEADS.npz",
        "inputs/PRIOR_CANDIDATE_COMMIT.json":"recovery_actual_v1/CANDIDATE_COMMIT.json",
        "inputs/PRIOR_PREDICTIONS.npz":"recovery_actual_v1/FINAL_PREDICTIONS.npz",
        "provenance/official_centroid_meanrow_floor.py":"official_source_snapshot/downloads/hf/records/sessions/s9be29c2c302e4daa/final/centroid_meanrow_floor.py",
        "provenance/official_scanrefs.py":"official_source_snapshot/source_verified_v2/weightcode/baselines/fit/scanrefs.py",
        "provenance/prior_recovery_source.py":"recover_scan_v1.py",
        "provenance/prior_recovery_protocol.json":"RECOVERY_PROTOCOL_FROZEN.json",
    }
    records=[]
    for dest,origin in mapping.items():
        source=PRIOR/origin
        data=source.read_bytes()
        (ROOT/dest).write_bytes(data)
        assert (ROOT/dest).read_bytes()==data
        records.append({"destination":dest,"prior_relative_source":origin,
                        "bytes":len(data),"sha256":sha(data)})
    with np.load(ROOT/"inputs/model.npz",allow_pickle=False) as f:
        base={k:np.ascontiguousarray(f[k]) for k in f.files}
    base_identity=canonical(base)
    assert base_identity=="9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
    theta0=np.r_[base["head.weight"][3],base["head.bias"][[3]]].astype("<f4")
    with np.load(ROOT/"inputs/PRIOR_CANDIDATE_HEADS.npz",allow_pickle=False) as f:
        heads={k:np.ascontiguousarray(f[k]) for k in f.files}
    prior=json.loads((PRIOR/"recovery_actual_v1/RESULT.json").read_text())
    prior_external=json.loads((PRIOR/"RECOVERY_EXTERNAL_COST.json").read_text())
    radii={}
    for name,label,expected in (
        ("R_ADAM","E1_ADAM_LR0.01_S300",Fraction(3362581079163205665,1152921504606846976)),
        ("R_DIRECT","E1_DIRECT64",Fraction(9084125117208240954681,73786976294838206464))):
        head=heads[label]
        q=sum(((Fraction(float(x))-Fraction(float(a)))**2 for x,a in zip(head,theta0)),Fraction())
        assert q==expected
        scaled=q*(1<<298)
        assert scaled.denominator==1
        radii[name]={"source_head":label,"source_head_raw_sha256":sha(head.tobytes()),
                     "squared_units_2pow_minus298":str(scaled.numerator),
                     "exact_radius_squared":{"numerator":str(q.numerator),"denominator":str(q.denominator)},
                     "radius_display_only":float(q)**.5}
    with np.load(ROOT/"inputs/train65.npz",allow_pickle=False) as f:
        x,y=f['x'],f['y']
    assert sha(x.tobytes())=="e722ee3c6d5611decef79f0729e500b5d00a3b2d5f1ee79ca12b8095d5b1a6da"
    assert sha(y.tobytes())=="cb464d39c7922e4b1cdac9ff27efb56e5315063387aa7079552afb2f1a4742fc"
    assert x.shape==y.shape==(65,59) and int((y>=0).sum())==3120
    source_names=["projection.py","compare.py","run_once.py","prepare_public_bundle.py","MATHEMATICAL_SPEC_ZH.md"]
    for name in source_names:
        if name.endswith('.py'): ast.parse((ROOT/name).read_text(),filename=name)
    plan={
        "schema":"weightcode.equal_storage_radius.frozen_plan.v1",
        "status":"FOR_PARENT_REVIEW_NOT_EXECUTED",
        "scientific_runs_started":0,
        "study_identity":"post-hoc public SCAN ablation; no Hepta model, graph, H or fresh128",
        "source_pins":[pin(ROOT/name) for name in source_names],
        "input_pins":[{**pin(ROOT/dest),"phase":"evaluate" if dest in
                      ("inputs/test_inputs.npz","inputs/PRIOR_PREDICTIONS.npz") else "fit"} for dest in mapping],
        "data":{"rows":65,"valid_label_tokens":3120,"old_train_rows":64,
                  "train_x_raw_sha256":sha(x.tobytes()),"train_y_raw_sha256":sha(y.tobytes()),
                  "test_new_rows":2568,"test_old_rows":1000,
                  "test_canonical_sha256":"32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a",
                  "test_previously_consumed":True,"fresh_generalization_claimed":False,
                  "all_train_data_literal":"inputs/TRAIN65_LITERAL.json",
                  "new_rule_generated_commands":0,"test_decoded_before_candidate_commit":False},
        "model":{"base_canonical_sha256":base_identity,"base_parameters":803975,
                   "official_forward_f64_then_logits_f32":True,
                   "shared_embedding":"jump := F32(mean_F64(walk,look,run)), supplied to both methods",
                   "editable_head_support":129,"editable_head":"I_JUMP weight[128],bias[1]",
                   "protected_after_common_embedding":"all other parameter words",
                   "common_embedding_not_discovered_by_Adam":True,
                   "all_radii_center":"original stored I_JUMP head of base checkpoint"},
        "radii":radii,
        "projection":{"name":"inward-rounded radial storage contraction",
                       "dyadic_scale_bits":30,"integer_value_unit":"2^-149","integer_norm_unit":"2^-298",
                       "zero_unsafe_tolerance":True,"same_function_for_both_methods":True,
                       "claim_exact_lattice_nearest_point":False,"provisional_first_stored_F32":True,
                       "nonfinite_proposal":"fail and preserve available artifacts; no clipping repair"},
        "direct":{"formula":"base primitive head row mean; bias mean + .9*minimum old64 predicted primitive margin",
                  "extra_full_input_author_bias_used":False,"proposals_per_radius":1,
                  "same_maximum_budget_different_actual_norm_allowed":True},
        "optimization":{"rates":[.001,.01],"steps":[10,30,100,300],"steps_per_trajectory":300,
                        "trajectories":4,"maximum_optimizer_steps":1200,"batch":"all3120labeltokens",
                        "betas":[.9,.999],"epsilon":1e-8,"weight_decay":0,
                        "initial_head":"original q0; not the direct recipe","initial_moments":"all zero",
                        "projection":"after each F32 proposal; retain Adam moments",
                        "loss":"smooth seven-way F64 CE; six other logits fixed",
                        "gradient":"H^T(sigmoid(Hq-lse_other)-is_jump)/3120",
                        "gradient_checks":{"coordinates":[0,31,127,128],"extra_direction":"alternating +/-1/sqrt129",
                                           "epsilon":1e-4,"tolerance":"1e-7*max(1,abs(analytic))"},
                        "neural_backprop_calls":0,"official_full_model_Adam_replication_claimed":False},
        "selection":{"common_gate":"no originally correct old training sequence becomes wrong",
                     "direct":"unique proposal passes common gate else E1_KEEP; never choose by test",
                     "adam":"min(trainCE,steps,lr) among gate-passing fixed8 checkpoints in that radius; else E1_KEEP",
                     "across_method_winner_selected":False,"all_checkpoints_and_rejections_reported":True},
        "expected_complete_counts":{"primary_heads":19,"optimizer_steps":1200,
                                    "official_forward_rows":3633,"new_Hepta_data":0,
                                    "new_cloud_submissions_by_this_code":0},
        "budgets":{"all_optimizer_cpu_seconds":20,"child_cpu_seconds":60,"child_wall_seconds":120,
                   "watchdog_wall_seconds":125,"cpu_threads":1,
                   "owner_cost":"full RUSAGE_SELF separately, final receipt serialization after explicit snapshot",
                   "acceptance":"exit0,RESULT complete,noFAILURE,waited full child CPU<=60,wall<=120,optimizer<=20",
                   "over_budget_result":"retain as over budget; never call within-budget success"},
        "reuse":{"old_unconstrained_Adam_trajectories_retrained":False,
                 "old_unconstrained_endpoints_equated_with_projected_training":False,
                 "old_eight_full_factorial_rerun":False,"author_full_grammar_replay_rerun":False,
                 "old_H_saved":False,"new_train_H_saved":True,"new_test_H_saved":False,
                 "same_new_head_labels_deduplicate_test_readout":True,
                 "historical_predictions_reused_as_historical_controls":True,
                 "matching_head_byte_hash_alone_claims_cross_backend_prediction_identity":False},
        "output_policy":["complete65trainliteral+inputpins","sharedembeddingrow","projectioncontrols",
                         "all19headwords+rawtrainmetadata","all1200theta+m+vsteps","allprojectionreceipts",
                         "candidatecommitbeforetestdecode","all3568predictionsforall19heads",
                         "historicalcontrolswithidentityparity","allphasecosts+fullwaitedownerreceipt",
                         "failureavailablepartialartifacts_without_retry"],
        "prior_identity":{"prior_result":
                          {"sha256":sha((PRIOR/"recovery_actual_v1/RESULT.json").read_bytes()),
                           "bytes":(PRIOR/"recovery_actual_v1/RESULT.json").stat().st_size},
                          "prior_source_sha256":sha((PRIOR/"recover_scan_v1.py").read_bytes()),
                          "prior_is_recovery_run_not_original_lost_physical_run":True,
                          "E1_H_raw_sha256":prior['training_features']['E1']['H_sha256'],
                          "prior_recovery_reported_cost":prior['cost'],
                          "prior_recovery_phase_costs":prior['phase_costs'],
                          "prior_recovery_external_cost":prior_external,
                          "official_source_commit":"297c24db4b63c09a78d3552ac5f90865eaf95c9a",
                          "official_HF_revision":"4c27541829737b8a4c438634d12792043409706d",
                          "SCAN_revision":"c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f"},
        "limitations":["same maximum parameter ball, not same attained norm or equal actual compute",
                       "shared structural embedding repair is provided, not learned by Adam here",
                       "different direct structural objective versus CE; no general first-order impossibility inference",
                       "post-hoc fixed public split; no fresh holdout claim",
                       "training-sequence retention is not held-out or global retention theorem",
                       "analytic head gradient is not full-network traditional-training benchmark"],
        "execution":{"priority":"root-coordinated independent Kaggle CPU when staged and reviewed",
                     "automatic_provider_calls":False,"automatic_retry":False,
                     "command":"python run_once.py --root <bundle> --out <new_result_directory>",
                     "no_private_Hepta_artifacts_in_whitelist":True,
                     "freeze_requires_parent_source_review":True},
        "history":["Original comparison had no norm constraints for either method.",
                   "This new draft defines two equal maximum balls prospectively within the new experiment; it does not relabel old results.",
                   "Source review and protocol persistence precede any new model evaluation or projected trajectory."]}
    dump(ROOT/"PROTOCOL_FOR_REVIEW.json",plan)
    dump(ROOT/"PUBLIC_INPUT_WHITELIST.json",{"files":records,"private_Hepta_files":0,
         "raw_model_fitting_calls":0,"raw_forward_calls":0,"test_metrics_computed":0})
    usage=resource.getrusage(resource.RUSAGE_SELF)
    receipt={"phase":"INPUT_COPY_EXACT_EXISTING_BUDGET_DEFINITION_AND_AST_ONLY",
             "self_full_cpu_seconds":usage.ru_utime+usage.ru_stime,"wall_since_main_seconds":time.monotonic()-start,
             "original_input_files":len(mapping),"copied_bytes":sum(r['bytes'] for r in records),
             "neural_forward_calls":0,"optimizer_steps":0,"test_metrics_computed":0,
             "source_executed_for_scientific_run":False,
             "protocol":pin(ROOT/"PROTOCOL_FOR_REVIEW.json")}
    dump(ROOT/"PREPARATION_COST.json",receipt)
    print(json.dumps(receipt),flush=True)


if __name__=="__main__":main()
