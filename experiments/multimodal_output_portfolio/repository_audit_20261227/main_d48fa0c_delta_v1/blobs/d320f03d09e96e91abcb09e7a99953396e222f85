"""One convex minimum-L2 Q proposal over the frozen actual-B17 action constraints.

The absolute-value auxiliaries are eliminated exactly: u=abs(delta) satisfies
all 294 auxiliary rows. The same 3584 action inequalities remain. Numerical
solver status, exact stored action checks, budget, and full Actor evidence are
reported separately. No budget increase or additional solver attempt.
"""
import argparse
import copy
import gzip
import hashlib
import importlib.util
import json
import math
import os
import resource
import signal
import struct
import sys
import time
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

TARGET = "0000:physical:324"
SUPPORT_SHA = "ff3c4ae8d16b3292ce050f06a830b61e9ddf7fd46a9e9bae95da447761b1fdc0"
PRIOR_PINS = {
    "ACTUAL_B17_CONSTRAINT_ROWS.private.json.gz": (704227, "a7ceb6b4603d4e38b38b27e13a3197ebd7e3ea913a8fff66f39a5608ae5a60b2"),
    "ACTUAL_CONSTRAINTS_META.private.json.gz": (53462, "ebb60676618ecba6c2dc07b99a063ff94a20c9ba7856426f1601e1a02b61b838"),
    "PROPOSAL.private.json": (7653, "8329940ec2e620f1ccae4c6dced0589132f35c0956ae70817e1350157302bcfe"),
    "LP_RESULT.public.json": (1042, "57676a28a78141e0e9db53e97620470e345241d5f920438115a5b10745d20fae"),
    "REFERENCE_TRAIN_PMF.private.json.gz": (18864, "f03d10c6c87e99cac8faa7d771e2ea45d0bc39381556e3b718796cc2ab44a355"),
    "REFERENCE_EXACT_METRICS.private.json": (80514, "550180f2ff795f8c05c29fc5bd42bfae80abcb2ff9b4ec17512bd55f93f66c4a"),
    "FROZEN_BINDING.private.json": (4367, "57e132410b04dbef3dbbbcc55fa218934910f0ed0cded55c1a4633a8978894f2"),
}
MAX_ITER = 200
QP_CPU_LIMIT = 20.
NUMERIC_FEASIBILITY_TOLERANCE = 1e-9


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class QPBudgetExceeded(RuntimeError):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("request", "protocol", "outdir"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    args.outdir.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).read_bytes()
    support_path = Path(__file__).with_name("composition_support.py")
    if hashlib.sha256(support_path.read_bytes()).hexdigest() != SUPPORT_SHA:
        raise ValueError("frozen support")
    c = module("joint_qp_frozen_support", support_path)
    need, pin = c.need, c.pin
    request_raw, protocol_raw = args.request.read_bytes(), args.protocol.read_bytes()
    request, protocol = json.loads(request_raw), json.loads(protocol_raw)
    need(pin(source) == protocol["source"], "QP source freeze")
    need(pin(Path(__file__).with_name("run_qp_with_cost.py").read_bytes()) == protocol["cost_wrapper"],
         "QP wrapper freeze")
    inputs = {}
    def read(role, path):
        path = Path(path)
        data = path.read_bytes()
        inputs[role] = {"path": str(path), **pin(data)}
        return data
    prior = Path(request["joint_L1_output"])
    raw = {name: read("prior/"+name, prior/name) for name in PRIOR_PINS}
    for name, expected in PRIOR_PINS.items():
        c.require_pin(raw[name], expected, name)
    rows = {r["feature_ref"]: r for r in json.loads(gzip.decompress(raw["ACTUAL_B17_CONSTRAINT_ROWS.private.json.gz"]))}
    meta = json.loads(gzip.decompress(raw["ACTUAL_CONSTRAINTS_META.private.json.gz"]))
    proposal = json.loads(raw["PROPOSAL.private.json"])
    refs = {r["world"]: r for r in json.loads(gzip.decompress(raw["REFERENCE_TRAIN_PMF.private.json.gz"]))}
    exact_reference = json.loads(raw["REFERENCE_EXACT_METRICS.private.json"])
    prior_freeze = json.loads(raw["FROZEN_BINDING.private.json"])
    need(len(rows) == 1386 and len(meta) == 3584 and len(refs) == 128, "same frozen row and world axes")
    parent_raw, belief_raw = read("parent", request["parent"]), read("B17", request["B17"])
    c.require_pin(parent_raw, c.PARENT_PIN, "parent")
    need(hashlib.sha256(gzip.decompress(belief_raw)).hexdigest() == c.B_CANONICAL, "fixed B17")
    parent_obj, belief_obj = map(json.loads, (gzip.decompress(parent_raw), gzip.decompress(belief_raw)))
    belief_norm2 = c.norm2(parent_obj, belief_obj)
    need(str(belief_norm2) == prior_freeze["B17_delta_norm_squared"], "same fixed belief budget")
    shared, source_root = Path(request["shared_tools"]), Path(request["source_root"])
    for name, expected in c.HELPER_PINS.items():
        c.require_pin(read("helper/"+name, shared/name), expected, name)
    c.require_pin(read("actor_loader", source_root/"actor_loader.py"), c.LOADER_PIN, "Actor loader")
    c.require_pin(read("source_graph", source_root/"reference/source_graph.py"), c.GRAPH_PIN, "graph")
    archive_raw = read("archive", request["archive"])
    c.require_pin(archive_raw, c.ARCHIVE_PIN, "TRAIN archive")
    for name in ("legacy_task.py", "joint_task.py", "joint_deploy.py", "graph.py"):
        read("original_source/"+name, source_root/"reference"/name)
    freeze = {"schema": "hepta.wsp.fixed-B17-Q-minimum-L2-freeze.v1", "frozen_unix_ns": time.time_ns(),
              "source": pin(source), "protocol": pin(protocol_raw), "inputs": inputs.copy(),
              "actual_action_rows": 3584, "eliminated_auxiliary_rows": 294,
              "original_constraints_preserved": 3878, "total_squared_norm_budget": "1",
              "belief_squared_norm": str(belief_norm2), "remaining_Q_squared_budget": str(1-belief_norm2),
              "QP_attempts": 1, "QP_max_iterations": MAX_ITER, "QP_CPU_limit_seconds": QP_CPU_LIMIT,
              "whole_child_CPU_soft_hard_limits_seconds": [30, 35], "candidate_status_before_solve": "absent"}
    freeze_pin = c.save(args.outdir/"FROZEN_BINDING.private.json", freeze)
    c.save(args.outdir/"PROTOCOL.public.json", protocol)

    def whole_cpu_limit(_signum, _frame):
        raise QPBudgetExceeded("whole child 30 CPU second limit")
    signal.signal(signal.SIGXCPU, whole_cpu_limit)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    import numpy as np
    import scipy
    from scipy.optimize import minimize

    features = {key: tuple(F(x) for x in struct.unpack("<49d", bytes.fromhex(row["hidden49_f64le_hex"])))
                for key, row in rows.items()}
    scores = {key: tuple(F(struct.unpack("<d",bytes.fromhex(word))[0]) for word in row["actual_B17_q6_f64le_hex"])
              for key, row in rows.items()}
    desired = {key: row["actual_B17_action"] for key, row in rows.items()}
    desired[TARGET] = 4
    exact_terms, exact_rhs = [], []
    A = np.zeros((len(meta),147))
    b = np.empty(len(meta))
    for i, row in enumerate(meta):
        key, target, other = row["feature_ref"], row["target"], row["competitor"]
        need(target == desired[key] and rows[key]["mask"][target] and rows[key]["mask"][other], "same actual action row")
        need(scores[key][target]-scores[key][other] == F(row["actual_B17_gap"]), "same actual B17 gap")
        rhs = F(row["actual_B17_gap"])-F(row["required_margin"])
        terms = []
        if other in (1,2,3):
            terms += [((other-1)*49+j, value) for j,value in enumerate(features[key]) if value]
            A[i,(other-1)*49:other*49] += [float(x) for x in features[key]]
        if target in (1,2,3):
            terms += [((target-1)*49+j, -value) for j,value in enumerate(features[key]) if value]
            A[i,(target-1)*49:target*49] -= [float(x) for x in features[key]]
        exact_terms.append(terms)
        exact_rhs.append(rhs)
        b[i] = float(rhs)
    matrix_pin = {"A_row_major_F64le": pin(np.asarray(A,dtype="<f8").tobytes()),
                  "b_F64le": pin(np.asarray(b,dtype="<f8").tobytes())}
    x0 = np.asarray(proposal["LP_solution_F64"][:147])
    need(x0.shape == (147,) and np.all(np.isfinite(x0)), "fixed LP warm start")
    negative_A = -A
    iteration_rows, last_x = [], x0.copy()
    qp_start, qp_wall = time.process_time(), time.perf_counter()
    exception = None
    answer = None
    def check_cpu():
        if time.process_time()-qp_start > QP_CPU_LIMIT:
            raise QPBudgetExceeded("QP 20 CPU second limit")
    def objective(x):
        check_cpu()
        return .5*float(np.dot(x,x))
    def gradient(x):
        check_cpu()
        return x
    def inequality(x):
        check_cpu()
        return b-A@x
    def jacobian(_x):
        check_cpu()
        return negative_A
    def callback(x):
        nonlocal last_x
        last_x = np.array(x, copy=True)
        row = {"iteration": len(iteration_rows)+1, "norm_squared": float(np.dot(x,x)),
               "maximum_inequality_violation": float(np.maximum(A@x-b,0).max()),
               "QP_CPU_seconds": time.process_time()-qp_start}
        iteration_rows.append(row)
        with (args.outdir/"ITERATIONS.private.jsonl").open("ab") as handle:
            handle.write(c.canonical(row));handle.flush();os.fsync(handle.fileno())
        check_cpu()
    try:
        answer = minimize(objective, x0, jac=gradient, method="SLSQP",
                          constraints=[{"type":"ineq","fun":inequality,"jac":jacobian}],
                          callback=callback, options={"maxiter":MAX_ITER,"ftol":1e-12,"disp":False})
        point = np.asarray(answer.x)
    except QPBudgetExceeded as exc:
        exception = {"type":type(exc).__name(),"message":str(exc)}
        point = last_x
    qp_cpu = time.process_time()-qp_start
    qp_record = {"QP_attempts":1,"method":"SLSQP on convex quadratic objective and fixed linear inequalities",
                 "max_iterations":MAX_ITER,"CPU_limit_seconds":QP_CPU_LIMIT,
                 "solver_success":bool(answer.success) if answer is not None else False,
                 "solver_status":int(answer.status) if answer is not None else None,
                 "solver_message":str(answer.message) if answer is not None else None,
                 "solver_iterations":int(answer.nit) if answer is not None else len(iteration_rows),
                 "CPU_seconds":qp_cpu,"wall_seconds":time.perf_counter()-qp_wall,
                 "exception":exception,"matrix":matrix_pin,
                 "exact_optimality_claimed":False,"candidate_selection":"single returned point, or last recorded callback on CPU limit"}
    multipliers = getattr(answer,"multipliers",None) if answer is not None else None
    dual = {"available":False,"proved_original_margin_constraints_infeasible_in_budget":False,
            "scope":"exact weak lower bound for frozen reserve-margin affine constraints, not an obstruction for arbitrary full-Actor edits"}
    if multipliers is not None and len(multipliers) == len(meta) and np.all(np.isfinite(multipliers)):
        weights = [F(max(0.,float(value))) for value in multipliers]
        residual = [F() for _ in range(147)]
        rhs_dot = F()
        support = []
        for i, weight in enumerate(weights):
            if not weight:
                continue
            rhs_dot += weight*exact_rhs[i]
            for j, value in exact_terms[i]:
                residual[j] += weight*value
            support.append({"row":i,"nonnegative_weight":str(weight)})
        lower = -2*rhs_dot-sum((x*x for x in residual),F())
        dual.update({"available":True,"nonnegative_weights_verified":True,
                     "exact_Q_squared_norm_lower_bound":str(lower),
                     "exact_total_squared_norm_lower_bound":str(lower+belief_norm2),
                     "Q_squared_norm_lower_bound_display":float(lower),
                     "proved_original_margin_constraints_infeasible_in_budget":lower+belief_norm2>1,
                     "support":support})
    c.save(args.outdir/"DUAL_BOUND.private.json",dual)
    need(point.shape == (147,) and np.all(np.isfinite(point)), "finite returned Q point")
    old = np.asarray([parent_obj["network"]["w2"][i]+[parent_obj["network"]["b2"][i]] for i in range(3)])
    stored = np.asarray(old+point.reshape(3,49),dtype="<f8")
    delta = [[F(float(stored[i,j]))-F(float(old[i,j])) for j in range(49)] for i in range(3)]
    flat = [value for row in delta for value in row]
    qnorm = sum((value*value for value in flat),F())
    total_norm = qnorm+belief_norm2
    candidate = copy.deepcopy(belief_obj)
    for i in range(3):
        candidate["network"]["w2"][i] = stored[i,:48].tolist()
        candidate["network"]["b2"][i] = float(stored[i,48])
    need(c.norm2(parent_obj,candidate) == total_norm,"stored total norm identity")
    reserve_violations = []
    worst_slack = None
    for i, terms in enumerate(exact_terms):
        slack = exact_rhs[i]-sum((value*flat[j] for j,value in terms),F())
        worst_slack = slack if worst_slack is None else min(worst_slack,slack)
        if slack < 0:
            reserve_violations.append({"row":i,"slack":str(slack)})
    affine_actions = []
    for key,row in rows.items():
        adjusted = list(scores[key])
        for i in range(3):
            adjusted[i+1] += sum((value*h for value,h in zip(delta[i],features[key])),F())
        chosen = min((j for j,ok in enumerate(row["mask"]) if ok),key=lambda j:(-adjusted[j],j))
        if chosen != desired[key]:
            affine_actions.append({"feature_ref":key,"expected":desired[key],"actual":chosen})
    stored_float = np.asarray([float(value) for value in flat])
    numeric_violation = float(np.maximum(A@stored_float-b,0).max())
    numerical_constraints_passed = numeric_violation <= NUMERIC_FEASIBILITY_TOLERANCE
    admission = total_norm <= 1 and numerical_constraints_passed and not affine_actions
    candidate_pin = c.packed_save(args.outdir/"CANDIDATE.private.json.gz",candidate)
    candidate_canonical = hashlib.sha256(c.canonical(candidate)).hexdigest()
    admission_record = {
        "schema":"hepta.wsp.fixed-B17-QP-stored-admission.v1",
        "stored_Q_norm_squared":str(qnorm),"fixed_B17_norm_squared":str(belief_norm2),
        "stored_total_norm_squared":str(total_norm),"stored_total_L2_display":math.sqrt(float(total_norm)),
        "original_budget_passed":total_norm<=1,"changed_Q_F64_words":sum(value!=0 for value in flat),
        "changed_total_F64_words":c.changed_words(parent_obj,candidate),
        "maximum_float_inequality_violation":numeric_violation,
        "predeclared_numeric_tolerance":NUMERIC_FEASIBILITY_TOLERANCE,
        "numerical_constraints_passed":numerical_constraints_passed,
        "exact_stored_affine_action_violations":affine_actions,
        "exact_planning_reserve_violation_count":len(reserve_violations),
        "minimum_exact_planning_reserve_slack":str(worst_slack),
        "exact_reserve_violations_do_not_claim_exact_strong_feasibility":True,
        "all_294_eliminated_auxiliary_rows_satisfied_with_u_abs_delta":True,
        "admitted_for_actual_Actor_validation":admission,
        "candidate_checkpoint":candidate_pin,"candidate_canonical_json_sha256":candidate_canonical}
    c.save(args.outdir/"STORED_ADMISSION.public.json",admission_record)
    c.save(args.outdir/"QP_RESULT.public.json",qp_record)
    c.save(args.outdir/"PROPOSAL.private.json",{"returned_delta_F64":point.tolist(),
                                             "stored_Q_3x49_F64le_hex":stored.tobytes().hex(),
                                             "stored_exact_delta":[str(value) for value in flat],
                                             "planning_reserve_violations":reserve_violations})
    candidate_frozen_ns = time.time_ns()
    c.save(args.outdir/"CANDIDATE_FROZEN.public.json",{
        "candidate":candidate_pin,"canonical_json_sha256":candidate_canonical,
        "frozen_unix_ns":candidate_frozen_ns,"admitted_for_actual_validation":admission,
        "source":pin(source),"total_budget":"1"})

    counts = Counter()
    validation = {"performed":False,"reason":"stored budget/numerical/action admission failed",
                  "actual_policy_realizes_reference":False,"TRAIN_four_metric_condition_passed":False}
    saved = []
    if admission:
        import io,zipfile
        sys.path.insert(0,str(shared))
        v = module("QP_original_pmf",shared/"verify_actor_and_pmf.py")
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
            hits=[name for name in z.namelist() if name.endswith("reference/ORIGINAL_INPUT_INDEX.private.json")]
            need(len(hits)==1,"original input index")
            index=json.loads(z.read(hits[0]))
        loader=module("QP_original_actor_loader",source_root/"actor_loader.py")
        Policy,legal,argmax,receipt=loader.load(np,{name:(source_root/"reference"/name).read_bytes() for name in loader.PINS},counts)
        policy=Policy(candidate)
        graphmod=module("QP_original_source_graph",source_root/"reference/source_graph.py")
        pooled=defaultdict(F);violations=[];new_states=[];pmf_mismatches=[];belief_mismatches=[];changed=[];outputs=[]
        for number in range(128):
            world=f"{number:04d}"
            wp=Path(request["train_root"])/"worlds"/(world+".json.gz")
            npz=Path(request["train_root"])/"worlds"/(world+".npz")
            wr,nr=read("TRAIN/"+world+"/world",wp),read("TRAIN/"+world+"/actions",npz)
            need(pin(wr)==index["train_members"]["phases/train/worlds/"+world+".json.gz"],"original world")
            need(pin(nr)==index["train_members"]["phases/train/worlds/"+world+".npz"],"original actions")
            obj=graphmod.strict_json(gzip.decompress(wr))
            actions=graphmod.read_actions(nr,len(obj["states"]),counts)
            graph=graphmod.parse_world(obj,actions,counts)
            dyn=c.DynamicActions("joint_QP",policy,obj["public"],obj["states"],obj["masks"],legal,argmax,counts)
            keys=sorted(key for key in rows if key.startswith(world+":"))
            for key in keys:
                i=int(key.split(":")[-1]);prediction,chosen=dyn.prediction(i,"constraint_validation")
                qwords=[c.f64hex(x) for x in prediction["q"]]
                if qwords[4:]!=rows[key]["actual_B17_q6_f64le_hex"][4:] or c.f64hex(prediction["belief"])!=rows[key]["actual_B17_belief_f64le_hex"]:
                    belief_mismatches.append(key)
                if chosen!=desired[key]:
                    violations.append({"feature_ref":key,"expected":desired[key],"actual":chosen})
                if chosen!=rows[key]["actual_B17_action"]:
                    changed.append({"feature_ref":key,"B17":rows[key]["actual_B17_action"],"candidate":chosen,"tick":obj["states"][i]["tick"]})
            pmf,reached=v.forward(graph,dyn,counts)
            basis={int(key.split(":")[-1]) for key in keys}
            new_states += [f"{world}:physical:{i}" for i in sorted(reached-basis)]
            if pmf!=c.decode_pmf(refs[world]["reference"]):
                pmf_mismatches.append(world)
            for i,(prediction,chosen) in sorted(dyn.cache.items()):
                outputs.append({"feature_ref":f"{world}:physical:{i}","actual_action":chosen,"actual_reached":i in reached,
                                "q6_f64le_hex":[c.f64hex(x) for x in prediction["q"]]})
            saved.append({"world":world,"candidate":v.encode(pmf),"candidate_reached":len(reached),
                          "reference_reached":refs[world]["reference_reached"],"new_candidate_states":sorted(reached-basis)})
            for key,mass in pmf.items():pooled[key]+=mass/128
        metrics=v.metrics(dict(pooled))
        parent_metrics={key:F(value) for key,value in exact_reference["metrics"]["E6"].items()}
        belief_metrics={key:F(value) for key,value in exact_reference["metrics"]["B17"].items()}
        gains=c.improvement(parent_metrics,metrics)
        realized=not (violations or new_states or pmf_mismatches or belief_mismatches)
        validation={"performed":True,"actual_policy_realizes_reference":realized,
                    "actual_action_violations":violations,"new_candidate_states":new_states,
                    "world_PMF_mismatches":pmf_mismatches,"fixed_B17_prediction_mismatches":belief_mismatches,
                    "actual_changes_vs_B17":changed,"metrics":c.exact_dict(metrics),
                    "improvements_vs_E6":c.exact_dict(gains),
                    "improvements_vs_B17":c.exact_dict(c.improvement(belief_metrics,metrics)),
                    "improvements_display":c.display_dict(gains),
                    "TRAIN_four_metric_condition_passed":all(value>=0 for value in gains.values()) and gains["J"]>0,
                    "source_receipt":receipt}
        validation["PMF"]=c.packed_save(args.outdir/"ACTUAL_TRAIN_PMF.private.json.gz",saved)
        validation["actual_output_rows"]=c.packed_save(args.outdir/"ACTUAL_OUTPUT_ROWS.private.json.gz",outputs)
        c.save(args.outdir/"VALIDATION.private.json",validation)
    for entry in inputs.values():
        need(pin(Path(entry["path"]).read_bytes())=={k:entry[k] for k in ("bytes","sha256")},"unchanged input")
    need(pin(Path(__file__).read_bytes())==protocol["source"],"unchanged source")
    c.save(args.outdir/"INPUT_IDENTITIES.private.json",inputs)
    result={"schema":"hepta.wsp.fixed-B17-joint-QP-result.v1","execution_completed":True,
            "source":pin(source),"frozen_binding":freeze_pin,"QP":qp_record,"stored_admission":admission_record,
            "candidate_frozen_unix_ns":candidate_frozen_ns,"actual_validation_performed":validation["performed"],
            "actual_policy_realizes_reference":validation["actual_policy_realizes_reference"],
            "actual_action_violations":validation.get("actual_action_violations"),
            "new_candidate_states":validation.get("new_candidate_states"),
            "world_PMF_mismatches":validation.get("world_PMF_mismatches"),
            "fixed_B17_prediction_mismatches":validation.get("fixed_B17_prediction_mismatches"),
            "actual_changes_vs_B17":validation.get("actual_changes_vs_B17"),
            "improvements_vs_E6_display":validation.get("improvements_display"),
            "TRAIN_four_metric_condition_passed":validation["TRAIN_four_metric_condition_passed"],
            "dual_bound_available":dual["available"],
            "exact_margin_budget_obstruction_proven":dual["proved_original_margin_constraints_infeasible_in_budget"],
            "counts":dict(counts),"fresh_B17_Actor_calls":0,"new_QP_attempts":1,
            "new_holdout_reads":0,"new_training_steps":0,"new_worlds":0,"production_adoption":False,
            "population_quality_proven":False,"original_total_L2_budget_preserved":True,
            "scope":"same frozen actual-B17 TRAIN affine action constraints; one convex-QP proposal and separate full-Actor qualification; no independent holdout",
            "numpy":np.__version__,"scipy":scipy.__version__,"python":sys.version,
            "internal_CPU_seconds":time.process_time()-cpu,"wall_seconds":time.perf_counter()-start}
    c.save(args.outdir/"RESULT.public.json",result)
    print(json.dumps({"completed":True,"solver_success":qp_record["solver_success"],"iterations":qp_record["solver_iterations"],
                      "QP_CPU_seconds":qp_cpu,"admitted":admission,"total_L2":admission_record["stored_total_L2_display"],
                      "numeric_violation":numeric_violation,"affine_action_violations":len(affine_actions),
                      "actual_realized":validation["actual_policy_realizes_reference"],
                      "counts":dict(counts),"improvements":validation.get("improvements_display")},sort_keys=True),flush=True)


if __name__=="__main__":
    main()
