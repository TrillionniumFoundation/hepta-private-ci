"""After the all-policy HCSN replay, diagnose old actors and compare controllers."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import traceback

import numpy as np

from .conditional import ConditionalController, PolicyBatch, Profile, residual_parts, solve, symmetric_policy
from .qualify import verify_freeze
from ..residual_controller_20261229.assess import refine
from ..residual_controller_20261229.policy_residual import quantize
from ..residual_controller_20261229.train import contexts, features, forward


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timing(rows):
    seconds = [r["elapsed_seconds"] for r in rows]
    return dict(calls=len(rows),seconds_sum=float(sum(seconds)),seconds_median=float(np.median(seconds)),
        policy_evaluations_sum=sum(r["policy_evaluations"] for r in rows),
        policy_evaluations_min=min(r["policy_evaluations"] for r in rows),
        policy_evaluations_max=max(r["policy_evaluations"] for r in rows))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--artifact-root",type=Path,required=True)
    parser.add_argument("--replay-report",type=Path,required=True)
    parser.add_argument("--qualification-report",type=Path,required=True); parser.add_argument("--output-dir",type=Path,required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True,exist_ok=False)
    protocol, freeze_sha = verify_freeze(); source = Path(__file__).resolve().parent
    report = dict(schema="hepta.conditional-ndu-development-comparison.v1",execution_complete=False,
        source_freeze_sha256=freeze_sha,training_steps=0,fresh_dp_oracle_calls=0,
        context_scope="24 old training + 36 already observed development + one known regression; no fresh heldout claim",
        cold=[],seeds=[],replay_sha256=digest(args.replay_report),qualification_sha256=digest(args.qualification_report))
    started = time.perf_counter(); arrays = {}; warm_timings = []; slsqp_timings = []
    try:
        qualification = json.loads(args.qualification_report.read_text())
        if not qualification["all_passed"] or qualification["source_freeze_sha256"] != freeze_sha:
            raise ValueError("this exact conditional source must pass qualification first")
        for name,expected in protocol["actor_artifacts"].items():
            if digest(args.artifact_root/name) != expected:
                raise ValueError("frozen actor artifact changed: "+name)
        replay = json.loads(args.replay_report.read_text())
        if (not replay["all_passed"] or replay["replayed_policies"] != 296
                or replay["training_steps"] != 0 or replay["actor_parameters_updated"] != 0):
            raise ValueError("the frozen full HCSN replay must finish before this diagnosis")
        if replay["upstream_sha256"] != protocol["replay_upstream"] or replay["source_sha256"] != protocol["replay_sources"]:
            raise ValueError("wrong HCSN replay source identity")
        expected_replay_inputs = {Path(n).name:h for n,h in protocol["actor_artifacts"].items()
                                 if Path(n).name not in ("ASSESSMENT.json","SCORED_POLICIES.npz")}
        if replay["input_sha256"] != expected_replay_inputs:
            raise ValueError("replay did not consume all seven frozen actor inputs")
        actor_protocol = json.loads((source.parent/"residual_controller_20261229/PRE_RUN_PROTOCOL.json").read_text())
        train = json.loads((args.artifact_root/"results/train/TRAINING.json").read_text())
        saved = np.load(args.artifact_root/"results/assess/ACTOR_EVALUATION.npz",allow_pickle=False)
        training_profiles = contexts(actor_protocol["train_cartesian"])
        observed = [Profile(budget=b,deadline_probability=d,service_cost=c) for b,d,c in saved["contexts"]]
        profiles = training_profiles+observed; count = len(profiles); offset = len(training_profiles)
        if (offset,count,len(observed)) != (24,61,37):
            raise ValueError("fixed context counts changed")
        batch = PolicyBatch(profiles); cold = []
        for i,p in enumerate(profiles):
            result = solve(p); cold.append(result)
            report["cold"].append(dict(context=i,**result["summary"],trace=result["trace"]))
        arrays["contexts"] = np.array([[p.budget,p.deadline_probability,p.service_cost] for p in profiles])
        arrays["conditional_q"] = np.array([r["q"] for r in cold])
        arrays["conditional_value"] = np.array([r["summary"]["value"] for r in cold])
        arrays["conditional_z"] = np.array([r["result"]["z"][0] for r in cold])
        arrays["conditional_late_value"] = np.array([r["result"]["late_value"][0] for r in cold])
        for name in ("raw_q","late_only_q"):
            arrays[name] = np.empty((4,count,5,4))
        for name in ("warm_q","slsqp_q"):
            arrays[name] = np.empty((4,37,5,4))
        for s,seed in enumerate(actor_protocol["seeds"]):
            weights = dict(np.load(args.artifact_root/f"results/train/final_{seed}.npz",allow_pickle=False))
            raw = forward(weights,features(profiles))[0]; raw_result = batch.evaluate(raw)
            assert abs(raw[offset:]-saved["raw_q"][s]).max() < 5e-13
            targets = np.array([r["summary"]["target"] for r in cold]); u = raw[:,0,0]
            late_only = symmetric_policy(np.column_stack((u,np.clip(targets-u,0,1-4*u))))
            late_result = batch.evaluate(late_only)
            arrays["raw_q"][s],arrays["late_only_q"][s] = raw,late_only
            row = dict(seed=seed,diagnosis=[],warm=[],slsqp=[],
                train_mean_value_replay_error=abs(raw_result["value"][:offset].mean()-train["seeds"][s]["final_mean_value"]))
            for i,p in enumerate(profiles):
                parts = residual_parts(raw[i],raw_result["gradient"][i])
                parts.update(context=i,group="train" if i<offset else "known" if i==count-1 else "observed_development",
                    raw_value=float(raw_result["value"][i]),late_only_value=float(late_result["value"][i]),
                    late_only_gap=float(late_result["observed_root_budgeted_gap"][i]),
                    late_only_value_gain=float(late_result["value"][i]-raw_result["value"][i]),
                    conditional_value=float(arrays["conditional_value"][i]),
                    conditional_regret=float(arrays["conditional_value"][i]-raw_result["value"][i]),
                    optimum_early_zero=cold[i]["summary"]["u"] == 0.,optimum_face=cold[i]["summary"]["face"])
                row["diagnosis"].append(parts)
                if i < offset:
                    continue
                j = i-offset; warm = solve(p,warm_u=float(u[i])); arrays["warm_q"][s,j] = warm["q"]
                row["warm"].append(dict(context=i,**warm["summary"],trace=warm["trace"])); warm_timings.append(warm["summary"])
                before = time.perf_counter(); candidate,status = refine(p,raw[i],trigger=-1.)
                elapsed = time.perf_counter()-before
                value = PolicyBatch([p]).evaluate(candidate[None]); arrays["slsqp_q"][s,j] = candidate
                status.update(context=i,elapsed_seconds=elapsed,policy_evaluations=status["function_calls"]+2,
                    value=float(value["value"][0]),continuous_value_difference=float(cold[i]["summary"]["value"]-value["value"][0]))
                row["slsqp"].append(status); slsqp_timings.append(status)
            report["seeds"].append(row)
        decision_path = args.output_dir/"CONTINUOUS_SOLUTIONS.npz"; np.savez_compressed(decision_path,**arrays)
        seal = dict(source_freeze_sha256=freeze_sha,continuous_sha256=digest(decision_path),
                    actor_artifacts=protocol["actor_artifacts"],replay_sha256=report["replay_sha256"],
                    old_integer_oracle_values_opened=False,scope="All continuous choices fixed before opening old grid values")
        (args.output_dir/"CONTINUOUS_SEAL.json").write_text(json.dumps(seal,indent=2,sort_keys=True)+"\n")
        old = np.load(args.artifact_root/"results/assess/SCORED_POLICIES.npz",allow_pickle=False)
        families = (np.broadcast_to(arrays["conditional_q"][offset:],(4,37,5,4)),
                    arrays["warm_q"],arrays["slsqp_q"],arrays["late_only_q"][:,offset:])
        values = np.empty((4,37,2,4)); gaps = np.empty_like(values)
        for s in range(4):
            for i,p in enumerate(observed):
                model = PolicyBatch([p])
                for k,units in enumerate((12,24)):
                    for f,policies in enumerate(families):
                        q,_,_ = quantize(policies[s,i],units); result = model.evaluate(q[None])
                        values[s,i,k,f] = result["value"][0]; gaps[s,i,k,f] = result["observed_root_budgeted_gap"][0]
        regret = old["oracle_value"][None,:,:,None]-values
        np.savez_compressed(args.output_dir/"GRID_SCORES.npz",value=values,gap=gaps,regret=regret,
            old_raw_regret=old["integer_regret"][:,:,:,0],old_refined_regret=old["integer_regret"][:,:,:,1])
        diagnosis = [r for seed in report["seeds"] for r in seed["diagnosis"]]
        report.update(execution_complete=True,conditional_target_passed=all(r["summary"]["observed_gap_target_passed"] for r in cold)
            and all(r["observed_gap_target_passed"] for r in warm_timings),
            slsqp_target_passed=all(r["target_passed"] for r in slsqp_timings),
            diagnostic_identities_passed=all(r["symmetric_support_error"]<1e-10 and r["late_only_value_gain"]>=-2e-12
                and -2e-11<=r["conditional_regret"]<=r["gap"]+2e-11
                and abs(sum(r["face_components"].values())-r["gap"])<1e-10 for r in diagnosis),
            train_value_replay_passed=all(r["train_mean_value_replay_error"]<2e-11 for r in report["seeds"]),
            grid_bounds_passed=bool(regret.min()>=-3e-11 and np.max(regret-gaps)<=3e-11),
            observed_development_regret_mean=regret[:,:36].mean(axis=(0,1)).tolist(),
            cold_observed_timing=timing([r["summary"] for r in cold[offset:]]),
            warm_observed_timing=timing(warm_timings),slsqp_observed_timing=timing(slsqp_timings),
            grid_axes="seed,37 observed contexts,K12/K24,cold/warm/SLSQP/late-only; cold is deterministic and repeated for aligned tables",
            scope="Post-observation diagnosis; forced SLSQP also runs the 31 cases skipped by the old protocol. No training, new DP search, or general wall-time advantage claim.")
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        np.savez_compressed(args.output_dir/"ALL_CONTINUOUS_OR_PARTIAL.npz",**arrays)
        (args.output_dir/"COMPARISON.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("cold","seeds")}),flush=True)
    if not all(report[k] for k in ("conditional_target_passed","diagnostic_identities_passed","train_value_replay_passed","grid_bounds_passed")):
        raise ArithmeticError("conditional controller or identity check failed; results retained")


if __name__ == "__main__":
    main()
