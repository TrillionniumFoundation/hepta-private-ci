"""One immutable Belief49 LP endpoint; no model forward or alternate solve."""
from pathlib import Path
import json
import os
import resource
import sys
import time
import traceback
import warnings

CPU0 = time.process_time()
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
WALL0 = time.monotonic()

import numpy as np
from scipy.optimize import linprog
import inputs as inp
import execution_io as runio
import plan_math as pm
import lp_program as lp
import parameter_gates as pg


def main():
    root = Path(sys.argv[1]).resolve()
    out = root / "proposal_v1"
    out.mkdir(mode=0o700,exist_ok=False)
    os.umask(0o077)
    protocol = inp.loads((root / "PROTOCOL.json").read_bytes())
    budget = runio.Budget(CPU0,CHILD0,WALL0,180,360)
    captured, records = {}, {}
    phase = "source_and_runtime_admission"
    status = "PROPOSAL_INCOMPLETE"
    error = candidate = parameter = residuals = solver_summary = construction = diagnostic = None
    solver_calls = 0
    try:
        seal,captured = runio.source_capture(root,out)
        runio.runtime_check(protocol)
        inp.write_json(out / "INTENT.json",{"source_commit":seal["git_commit"],"maximum_solver_calls":1,
            "maximum_candidates":1,"model_calls":0,"owner_calls":0,"new_worlds":0,
            "fresh512":False,"final1024":False,"clipping_nudge_rescaling_or_second_solve":False})
        phase = "authenticate_original131_targets"
        data = inp.load_inputs(protocol,out,budget.check)
        records = data["input_records"]
        original_belief = data["original_words"][pg.INDICES].copy()
        assert np.isfinite(original_belief).all() and np.all(np.abs(original_belief) <= 8)
        radius, square = pm.radius(original_belief)
        inp.write_json(out / "DECLARED_SOURCE_RADIUS.json",{"radius_word":pm.words([radius]),
            "radius":radius,"source_only_square_exact":str(square),"before_optimizer":True})
        inp.write_json(out / "INPUT_LINEAGE.private.json",records)
        inp.write_json(out / "WORLD_LINEAGE.private.json",data["worlds"])
        lp.save_arrays(out / "BASELINE_ACTION_DATA.private.npz",hidden=data["hidden"],heads=data["heads"],
            scores=data["scores"],legal=data["legal"],old_actions=data["old_actions"],targets=data["targets"],
            public_sha256=np.asarray([x["public_sha256"] for x in data["keys"]],dtype="S64"),
            state_sha256=np.asarray([x["state_sha256"] for x in data["keys"]],dtype="S64"))
        phase = "zero_forward_representation_diagnostic"
        diagnostic = lp.representation_diagnostic(data,out,budget.check)
        phase = "construct_complete_exact_threshold_LP"
        matrix,rhs,objective,bounds,state,kind,sign,construction = lp.construct(data,original_belief,out,budget.check)
        budget.check()
        # The reservation is durable before the only optimization call.
        options = protocol["solver"]["options"]
        assert protocol["solver"]["calls"] == 1 and protocol["solver"]["method"] == "highs-ds"
        inp.write_json(out / "SOLVER_REQUESTED.json",{"ordinal":1,"method":"highs-ds","options":options,
            "supplied_matrix_sha256":runio.file_hash(out / "LP_SUPPLIED.private.npz"),
            "cpu_before":budget.cpu(),"wall_before":budget.wall(),"completion_claimed":False})
        phase = "one_linprog_call"
        solver_calls = 1
        before_cpu,before_wall = budget.cpu(),budget.wall()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            answer = linprog(objective,A_ub=matrix,b_ub=rhs,bounds=bounds,method="highs-ds",options=options)
        solver_summary = {"status":int(answer.status),"success":bool(answer.success),"message":str(answer.message),
            "nit":int(answer.nit),"objective":None if answer.fun is None else float(answer.fun),
            "warnings":[str(w.message) for w in caught],"cpu_seconds":budget.cpu()-before_cpu,
            "wall_seconds":budget.wall()-before_wall,"numerical_status_is_not_exact_certificate":True}
        arrays = {}
        for name in ("x","slack","con"):
            value = getattr(answer,name,None)
            if value is not None:
                arrays[name] = np.asarray(value,dtype="<f8")
        for group in ("ineqlin","eqlin","lower","upper"):
            result = getattr(answer,group,None)
            if result is not None:
                for name in ("residual","marginals"):
                    value = result.get(name)
                    if value is not None:
                        arrays[group+"_"+name] = np.asarray(value,dtype="<f8")
        lp.save_arrays(out / "SOLVER_RETURNED.private.npz",**arrays)
        inp.write_json(out / "SOLVER_RESULT.json",solver_summary)
        with np.load(out / "LP_SUPPLIED.private.npz",allow_pickle=False) as supplied:
            for name,actual in (("coefficients",matrix.data),("columns",matrix.indices),
                    ("pointers",matrix.indptr),("rhs",rhs),("objective",objective),
                    ("state_index",state),("row_kind",kind),("row_sign",sign)):
                assert supplied[name].tobytes() == actual.tobytes(),"supplied LP arrays changed"
        budget.check()
        if answer.x is None:
            status = "NUMERICAL_NO_ENDPOINT_UNPROVEN"
        else:
            x = np.asarray(answer.x,dtype="<f8")
            if x.shape != (98,) or not np.isfinite(x).all() or not np.all(np.abs(x[:49]) <= 8):
                status = "ONE_ENDPOINT_FAILED_FINITE_OR_BOX_GATE"
            else:
                phase = "exact_one_endpoint_residuals_and_serialization"
                residuals = lp.exact_residuals(data,x,rhs,state,kind,sign,original_belief,out,budget.check)
                parameter,candidate = pg.materialize(data,x[:49],out)
                assert parameter["radius_word"] == pm.words([radius])
                status = "ONE_CANDIDATE_READY_FOR_FULL_NATIVE_QUALIFICATION"
        budget.check()
    except BaseException as exception:
        error = repr(exception)
        status = "PROPOSAL_INCOMPLETE"
        inp.write_json(out / "ERROR.json",{"phase":phase,"error":error,"traceback":traceback.format_exc()})
    finally:
        changes,runtime_changes,input_changes,resources = runio.final_checks(root,out,captured,protocol,records,budget)
        if changes or runtime_changes or input_changes:
            status = "SOURCE_RUNTIME_OR_INPUT_CHANGED"
        elif not resources["passed"]:
            status = "PROPOSAL_RESOURCE_BUDGET_FAILED"
        result = {"schema":"hepta.original4324.belief-actions.proposal-result.v1","status":status,
            "phase":phase,"error":error,"solver_calls":solver_calls,"actual_requests":0,
            "model_calls":0,"owner_calls":0,"new_worlds":0,"candidate":candidate,
            "construction":construction,"solver":solver_summary,"exact_residuals":residuals,
            "parameter_gates":parameter,"representation_diagnostic":diagnostic,
            "source_changes":changes,"runtime_changes":runtime_changes,"input_changes":input_changes,
            "resource_gate":resources,"process_cleanup_unresolved":budget.cleanup_unresolved,
            "source_seal_sha256":runio.file_hash(root / "SOURCE_SEAL.json"),
            "reused_original131_trace_states":59256,"NDU_status":"Unpriced",
            "numerical_infeasibility_is_not_a_Farkas_certificate":True}
        inp.write_json(out / "RESULT.json",result)
        runio.final_manifest(out)
        print(json.dumps({"status":status,"solver_calls":solver_calls,"model_calls":0,
            "candidate":candidate is not None,"error":error,"cpu_seconds":resources["cpu_seconds"],
            "wall_seconds":resources["wall_seconds"]}))
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
