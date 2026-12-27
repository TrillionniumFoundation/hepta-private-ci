"""Execute the predeclared synthetic credit study inside a bounded child."""
import json
import math
from pathlib import Path
import random
import resource
import statistics
import sys
import time
from credit_model import forward,gradient,terminal_loss,exact_checks
from native_updates import NativeUpdates,S

ROOT=Path(__file__).resolve().parent

def save(path,value):
    with path.open("x") as out:
        json.dump(value,out,sort_keys=True,indent=2,allow_nan=False)
        out.write("\n")

def episodes(rng,count,horizon,teacher):
    result=[]
    for _ in range(count):
        controls=[(rng.uniform(-1,1),rng.uniform(-1,1)) for _ in range(horizon)]
        result.append({"controls":controls,"target":forward(teacher,controls)[-1]})
    return result

def score(theta,data):
    return sum(terminal_loss(forward(theta,row["controls"])[-1],row["target"]) for row in data)/len(data)

def fit(seed,method,data,p,native,curve):
    raw=[0,0]
    start_wall,start_cpu=time.perf_counter(),time.process_time()
    direction_errors=0
    actual_ascent_directions=0
    relative_errors=[]
    max_exact_error=0.0
    for iteration in range(p["iterations"]):
        theta=tuple(value/S for value in raw)
        gradients=[];references=[];losses=[]
        for row in data:
            loss,g,ref=gradient(theta,row["controls"],row["target"],method)
            if method=="exact_adjoint":
                error=max(abs(g[i]-ref[i]) for i in range(2))
                max_exact_error=max(max_exact_error,error)
                if error>1e-10*(1+max(map(abs,ref))):
                    raise AssertionError("Adjoint differs from independent full sensitivity")
            losses.append(loss);gradients.append(g);references.append(ref)
        g=[sum(x[i] for x in gradients)/len(data) for i in range(2)]
        ref=[sum(x[i] for x in references)/len(data) for i in range(2)]
        dot=sum(g[i]*ref[i] for i in range(2))
        relative=math.sqrt(sum((g[i]-ref[i])**2 for i in range(2)))/(1e-12+math.sqrt(sum(x*x for x in ref)))
        relative_errors.append(relative)
        direction_errors+=dot<0
        delta=[native.delta(value) for value in g]
        bound=p["parameter_bound_q32"]
        updated=[max(-bound,min(bound,raw[i]+delta[i])) for i in range(2)]
        actual_dot=sum(ref[i]*(updated[i]-raw[i])/S for i in range(2))
        actual_ascent_directions+=actual_dot>0
        curve.write(json.dumps({"seed":seed,"method":method,"iteration":iteration,
             "parameters_q32":raw,"training_loss_before_update":sum(losses)/len(losses),
             "gradient":g,"reference_gradient":ref,"gradient_dot_reference":dot,
             "relative_gradient_error":relative,"native_delta_q32":delta,
             "next_parameters_q32":updated,"reference_dot_actual_update":actual_dot},
             sort_keys=True,allow_nan=False)+"\n")
        raw=updated
    final=tuple(value/S for value in raw)
    training_loss=score(final,data)
    steps=p["iterations"]*len(data)*p["horizon"]
    return {"seed":seed,"method":method,"parameters_q32":raw,"parameters":final,
        "training_loss":training_loss,"gradient_direction_errors":direction_errors,
        "actual_first_order_ascent_directions":actual_ascent_directions,
        "mean_relative_gradient_error":statistics.mean(relative_errors),
        "maximum_adjoint_reference_error":max_exact_error if method=="exact_adjoint" else None,
        "logical_steps":{"forward_training":steps,"final_training_score":len(data)*p["horizon"],
          "reference_sensitivity":steps,"method_adjoint":steps if method in ("exact_adjoint","shared_broadcast") else 0,
          "method_diagonal_eligibility":steps if method=="diagonal_eligibility" else 0,
          "native_updates":2*p["iterations"]},
        "cpu_seconds_including_reference":time.process_time()-start_cpu,
        "wall_seconds_including_reference":time.perf_counter()-start_wall}

def main():
    p=json.loads((ROOT/"PROTOCOL.json").read_text())
    output=Path.cwd()/"results"
    output.mkdir(exist_ok=False)
    save(output/"CHILD_ENVIRONMENT.json", {"python":sys.version,
        "limits":{name:list(resource.getrlimit(getattr(resource,name)))
                  for name in ("RLIMIT_CORE","RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE")}})
    started_wall,started_cpu=time.perf_counter(),time.process_time()
    save(output/"EXACT_CHECKS.json",exact_checks())
    training={};teachers={}
    for seed in p["replicate_seeds"]:
        rng=random.Random(seed)
        teacher=(rng.uniform(-0.65,0.65),rng.uniform(-0.65,0.65))
        teachers[seed]=teacher
        training[seed]=episodes(rng,p["training_episodes"],p["horizon"],teacher)
    save(output/"TRAINING_INPUTS.json",{"teachers":teachers,"episodes":training})
    native=NativeUpdates(p)
    fits=[]
    try:
        with (output/"TRAINING_CURVES.jsonl").open("x") as curve:
            for seed in p["replicate_seeds"]:
                for method in p["learning_methods"]:
                    fits.append(fit(seed,method,training[seed],p,native,curve))
                curve.flush()
        save(output/"FIT_RESULTS.json",fits)
        save(output/"NATIVE_RECEIPT.json",native.receipt())
    finally:
        native.close()
    assessment={seed:episodes(random.Random(seed+p["assessment_seed_offset"]),
                 p["assessment_episodes"],p["horizon"],teachers[seed])
                 for seed in p["replicate_seeds"]}
    save(output/"ASSESSMENT_INPUTS.json",assessment)
    rows=[]
    for seed in p["replicate_seeds"]:
        data=assessment[seed]
        initial_loss=score((0.0,0.0),data)
        teacher_loss=score(teachers[seed],data)
        if teacher_loss!=0:
            raise AssertionError("Teacher identity control differs from own labels")
        row={"seed":seed,"frozen_initial":initial_loss,"teacher_oracle":teacher_loss,"methods":{}}
        for fitted in fits:
            if fitted["seed"]==seed:
                observed=score(fitted["parameters"],data)
                row["methods"][fitted["method"]]={"loss":observed,
                    "loss_minus_frozen_initial":observed-initial_loss,
                    "loss_ratio_to_initial":observed/initial_loss if initial_loss else None}
        rows.append(row)
    summary={}
    for method in p["learning_methods"]:
        values=[row["methods"][method]["loss"] for row in rows]
        differences=[row["methods"][method]["loss_minus_frozen_initial"] for row in rows]
        chosen=[row for row in fits if row["method"]==method]
        summary[method]={"mean_assessment_loss":statistics.mean(values),
            "median_assessment_loss":statistics.median(values),
            "mean_difference_from_initial":statistics.mean(differences),
            "worst_difference_from_initial":max(differences),
            "strictly_improved_streams":sum(value<0 for value in differences),
            "worsened_streams":sum(value>0 for value in differences),
            "equal_streams":sum(value==0 for value in differences),
            "total_gradient_direction_errors":sum(row["gradient_direction_errors"] for row in chosen),
            "total_actual_first_order_ascent_directions":sum(row["actual_first_order_ascent_directions"] for row in chosen),
            "mean_relative_gradient_error":statistics.mean(row["mean_relative_gradient_error"] for row in chosen),
            "training_cpu_seconds_including_reference":sum(row["cpu_seconds_including_reference"] for row in chosen),
            "training_wall_seconds_including_reference":sum(row["wall_seconds_including_reference"] for row in chosen)}
    record={"schema":"hepta.cell.synthetic-credit-T3-results.v1","protocol":p["id"],
        "scope":p["scope"],"source_rows":rows,"methods":summary,
        "mean_frozen_initial_loss":statistics.mean(row["frozen_initial"] for row in rows),
        "native":json.loads((output/"NATIVE_RECEIPT.json").read_text()),
        "all_arms_fit_before_assessment_generation":True,
        "fresh_real_world_confirmation":False,"learned_modulator":False,
        "native_forward_model":False,"new_agentd_acknowledgements":0,
        "equal_arithmetic_budget_claimed":False,
        "total_child_cpu_seconds":time.process_time()-started_cpu,
        "total_child_wall_seconds":time.perf_counter()-started_wall}
    save(output/"RESULT.json",record)
    print(json.dumps({"methods":summary,"native":record["native"],
        "total_child_cpu_seconds":record["total_child_cpu_seconds"],
        "total_child_wall_seconds":record["total_child_wall_seconds"]},indent=2))

if __name__=="__main__":
    main()
