"""One bounded qualification of five complete finite information-policy frontiers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time


class Deadline(BaseException):
    pass


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def pinned(path,pin):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular pinned source: "+path.name)
    raw=path.read_bytes()
    if identity(raw)!={k:pin[k] for k in ("bytes","sha256")}:
        raise ValueError("source identity: "+path.name)
    return raw


def main():
    began=time.perf_counter()
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args();here=Path(__file__).resolve().parent
    if not __debug__:
        raise ValueError("qualification assertions must be enabled")
    raw=(here/"SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=args.freeze_sha256:
        raise ValueError("explicit final policy source freeze")
    freeze=json.loads(raw)
    expected={"policy_accounting.py","policy_schema.py","policy_plan.py","policy_eval.py",
        "policy_select.py","policy_cases.py","qualify_policy.py","BASIS_PINS.json","PROTOCOL_ZH.md",
        "basis/exact_law.py","basis/directed_decimal.py","basis/unscaled_jvp_v2.py",
        "basis/interval_law.py","basis/interval_node.py"}
    if freeze["schema"]!="hepta.finite-information-policy-frontier.source.v1" or set(freeze["files"])!=expected:
        raise ValueError("closed source membership")
    before={name:identity(pinned(here/name,pin)) for name,pin in freeze["files"].items()}
    pins=json.loads((here/"BASIS_PINS.json").read_bytes())
    for name,pin in pins["basis_sources"].items():
        if before["basis/"+name]!=pin:
            raise ValueError("unchanged v2/chain backend identity")
    descriptor=os.open(Path(args.output),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    rows=[];plans=[];budget=None;fatal=None
    def deadline(signum,frame):
        raise Deadline("60-second qualification deadline; no retry")
    signal.signal(signal.SIGALRM,deadline);signal.alarm(60)
    try:
        sys.path.insert(0,str(here))
        sys.path.insert(0,str(here/"basis"))
        from policy_accounting import Budget
        from policy_plan import compile_plan
        from policy_eval import evaluate
        from policy_select import select_root
        from policy_cases import cases,check
        budget=Budget(root_cap=18,combination_cap=20)
        fixtures=cases()
        if len(fixtures)!=5:
            raise ValueError("exactly the five predeclared fixtures")
        for name,problem,combinations,numerical,conflicts in fixtures:
            row={"name":name,"passed":False,"frontier_complete":False,"progress":{},
                "predeclared":{"raw_combinations":combinations,
                    "point_roots":numerical,"enclosures":numerical,"conflicts":conflicts}}
            rows.append(row)
            compiled=compile_plan(problem,budget,row["progress"])
            plan=row["progress"]["planning"]
            assert plan["raw_combinations"]==combinations
            assert plan["numerical_candidates"]==numerical
            assert len(plan["conflicts"])==conflicts
            plans.append((name,compiled,row))
        assert budget.reserved_roots==18 and budget.work.raw_combinations==20
        assert budget.work.incompatible_combinations==2
        for name,compiled,row in plans:
            try:
                all_values,roots=evaluate(compiled,budget,row["progress"])
                row["frontier_complete"]=True
                row["selection"]=select_root(roots,compiled.alphabets,budget.work)
                row["checks"]=check(name,all_values,roots,row["selection"],
                                   compiled,budget,row["progress"])
                row["passed"]=True
            except Exception as error:
                row.update(error_type=type(error).__name__,error=str(error))
            finally:
                row["cumulative_work"]=budget.record()
    except BaseException as error:
        fatal={"type":type(error).__name__,"error":str(error)}
    finally:
        signal.alarm(0)
        after={};recheck_error=None
        try:
            after={name:identity((here/name).read_bytes()) for name in freeze["files"]}
        except Exception as error:
            recheck_error={"type":type(error).__name__,"error":str(error)}
        totals=None if budget is None else budget.record()
        expected_work={
            "policy":{"admission_attempts":5,"admitted_instances":5,
                "structural_nodes":20,"structural_actions":15,"admission_word_conversions":214,
                "rational_leaf_checks":22,"raw_combinations":20,"incompatible_combinations":2,
                "compatible_candidate_plans":18,"leaf_plans":11,
                "child_midpoint_conversions":48,"proposal_requests":18,"enclosure_requests":18,
                "accepted_candidates":18,"shadow_attempts":18,"shadow_word_conversions":236,
                "shadow_atom_terms":28,"exact_value_shadows":14,"exact_tangent_shadows":14,
                "declined_value_shadows":4,"exact_shadow_containment_checks":28,
                "root_selection_calls":6,"rational_square_witnesses":2},
            "point_backend":{"root_attempts":18,"accepted_roots":18,"rejected_roots":0,
                "rational_word_conversions":308,"exact_moment_atoms":38,
                "proposal_iterations":0,"proposal_residual_evaluations":0,
                "guard_h_evaluations":18,"guard_jvp_evaluations":18},
            "interval_backend":{"law_attempts":18,"law_completed":18,
                "law_admission_rejections":0,"law_numeric_failures":0,"law_interruptions":0,
                "node_enclosure_attempts":18,"accepted_node_enclosures":18,
                "rejected_node_enclosures":0,"interrupted_node_enclosures":0,
                "rational_word_conversions":296,"child_interval_checks":48,
                "pair_terms":22,"square_enclosures":22,"same_child_cancellations":16,
                "zero_probability_pair_visits":11,"guard_h_evaluations":18,
                "guard_jvp_evaluations":18}}
        counts_match=(totals is not None and totals["unfinished_point_root_attempts"]==0
            and all(totals[section].get(key)==value for section,items in expected_work.items()
                    for key,value in items.items()))
        passed=(fatal is None and recheck_error is None and len(rows)==5
            and all(row["passed"] and row["frontier_complete"] for row in rows)
            and before==after and counts_match)
        result={"schema":"hepta.finite-information-policy-frontier.qualification.v1",
            "passed":passed,"source_freeze_sha256":args.freeze_sha256,
            "source_before":before,"source_after":after,"recheck_error":recheck_error,
            "environment":{"python":platform.python_version(),"platform":platform.platform()},
            "cases":rows,"work":totals,"predeclared_work":expected_work,
            "fatal":fatal,"deadline_seconds":60,"elapsed_seconds":time.perf_counter()-began,
            "automatic_retry":False,"historical_reference_inverse_solves":0,
            "model_calls":0,"native_calls":0,"owner_calls":0,"hia_calls":0,
            "original_scientific_results_reexecuted":False,
            "policy_coverage":"all compatible policy classes of each fixed finite information graph",
            "local_child_value_pruning":False,
            "leaf_contract":"exact rational affine leaves; F64 midpoints used only for proposals",
            "conditional_law_calibration_claimed":False,
            "continuous_policy_or_information_model_optimality_claimed":False}
        body=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(body);stream.flush();os.fsync(stream.fileno())
    print(json.dumps({"passed":passed,"result_identity":identity(body),
        "work":totals,"fatal":fatal,"elapsed_seconds":result["elapsed_seconds"]},sort_keys=True))
    if not passed:
        raise SystemExit(1)


if __name__=="__main__":
    main()
