"""Independent saved-evidence audit; no Torch/model/oracle imports or forwards."""
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import time

ROOT=Path(__file__).resolve().parent
HERE=ROOT/"hx_boundary_network"
RESULT_SHA="fbf6711754915e9b4a57d28d79c285794ddf56da288b384451344f08de8c52df"
MANIFEST_SHA="1d5dd49199c1b93991588e8e94730c90573805add08ba5d28c3132e5e43bc18c"
GATES={"network_gradient":(2e-6,2e-4,1e-6,False),
       "threshold":(1e-10,None,None,True),
       "block_value":(3e-8,3e-6,1e-7,False),
       "block_gradient":(2e-8,2e-6,1e-8,False)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def D(value):
    return Decimal.from_float(value) if isinstance(value,float) else Decimal(value)


def flatten(value):
    if isinstance(value,list):
        return [item for part in value for item in flatten(part)]
    return [value]


def near(actual,saved,relative="3e-13",absolute="1e-72"):
    expected=D(saved)
    assert abs(actual-expected) <= D(relative)*max(abs(actual),abs(expected))+D(absolute),(actual,expected)


def trace_key(row):
    return (row["block"],row["z"],row["g_e"],row["g_n"],row["disable_feedback"])


def audit():
    started=time.monotonic()
    assert sha(HERE/"result_v1.json")==RESULT_SHA
    assert sha(HERE/"SOURCE_MANIFEST.json")==MANIFEST_SHA
    r=json.loads((HERE/"result_v1.json").read_text())
    manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    roster=json.loads((HERE/"cases.json").read_text())
    sidecar=json.loads((HERE/"result_v1_summary.json").read_text())
    assert manifest["source_sha256"]==r["source_sha256"] and len(manifest["source_sha256"])==25
    for name,expected in manifest["source_sha256"].items():
        assert sha(ROOT/name)==expected,name
    assert r["expected_manifest_sha256"]==MANIFEST_SHA
    assert sidecar=={**r["summary"],"result_sha256":RESULT_SHA,"manifest_sha256":MANIFEST_SHA}
    assert r["versions"]["torch"]=="2.15.0+cpu" and r["versions"]["torch_cuda_build"] is None
    assert r["torch_num_threads"]==1
    assert r["trainable_parameter_count"]==26
    assert r["inputs"]==roster["inputs"]
    shapes={"gain_logits":[4,2],"input_layer.weight":[2,2],"input_layer.bias":[2],
            "hidden_layer.weight":[2,2],"hidden_layer.bias":[2],"readout.weight":[2,2],"readout.bias":[2]}
    assert r["trainable_parameter_shapes"]==shapes
    params=[]; coordinates=[]
    for name,shape in shapes.items():
        values=flatten(r["initial_parameters"][name])
        assert len(values)==math.prod(shape)
        params.extend(values)
        coordinates.extend(name+"["+str(j)+"]" for j in range(len(values)))
    coordinates.extend("input["+str(j)+"]" for j in range(8))
    assert len(params)==26 and r["coordinates"]==coordinates
    assert r["initial_parameters"]["gain_logits"]==[roster["initial_raw_gains"]]*4
    for name,key in (("input_layer.weight","input_weight"),("hidden_layer.weight","hidden_weight"),
                     ("readout.weight","readout_weight"),("readout.bias","readout_bias")):
        assert r["initial_parameters"][name]==roster["affine"][key]
    bounds={b["name"]:b for b in r["block_bounds"]}
    assert set(bounds)=={c["name"] for c in roster["cells"]}
    for j,spec in enumerate(roster["cells"]):
        b=bounds[spec["name"]]
        assert b["c_min"]==-roster["window_span_fraction"]*spec["span"]
        assert b["c_max"]==roster["window_span_fraction"]*spec["span"]
        assert b["observation"]==spec["x"]
        assert b["c_max"]<spec["x"] and b["c_max"]<spec["reset_gap"]
        bias_name="input_layer.bias" if j<2 else "hidden_layer.bias"
        offset_name="input_bias_offsets" if j<2 else "hidden_bias_offsets"
        assert r["initial_parameters"][bias_name][j%2]==b["center"]+roster["affine"][offset_name][j%2]

    analytic=r["full_autograd_jacobian"]
    assert len(analytic)==8 and all(len(row)==34 for row in analytic)
    assert len(r["output"])==4 and all(len(row)==2 for row in r["output"])
    steps=roster["finite_difference_base_steps"]
    assert steps==[3e-4,1e-4,3e-5]
    assert len(r["finite_difference_progress"])==3
    all_coordinates=params+flatten(r["inputs"])
    rebuilt={}
    for expected_step,progress in zip(steps,r["finite_difference_progress"]):
        assert progress["base_step"]==expected_step and progress["completed"] is True
        assert len(progress["completed_columns"])==34
        matrix=[[None]*34 for _ in range(8)]
        for j,column in enumerate(progress["completed_columns"]):
            assert column["column"]==j and column["coordinate"]==coordinates[j]
            assert column["phase"]=="completed" and column["original"]==all_coordinates[j]
            step=expected_step*max(1.,abs(all_coordinates[j]))
            assert column["scaled_step"]==step
            assert len(column["plus"])==len(column["minus"])==len(column["derivative"])==8
            for out in range(8):
                # Match the two binary64 arithmetic operations of the saved
                # difference quotient; no model is evaluated here.
                derivative=(column["plus"][out]-column["minus"][out])/(2*step)
                assert derivative==column["derivative"][out]
                matrix[out][j]=derivative
        assert matrix==progress["matrix"]==r["finite_difference_jacobians"][str(expected_step)]
        rebuilt[expected_step]=matrix

    metrics=[]
    assert len(r["checks"])==912 and len(r["network_gradient_rows"])==816
    expected_numeric_identities=[]
    for step in steps:
        for out in range(8):
            for col,coordinate in enumerate(coordinates):
                expected_numeric_identities.append((out,col,coordinate,step))
    for i,(out,col,coordinate,step) in enumerate(expected_numeric_identities):
        mapping=r["network_gradient_rows"][i]
        identity={"output_index":out,"coordinate":coordinate,"base_step":step}
        assert mapping=={**identity,"check":i}
        check=r["checks"][i]
        assert check["gate"]=="network_gradient" and check["identity"]==identity
        assert check["actual"]==analytic[out][col]
        near(D(check["reference_80digit"]),rebuilt[step][out][col],relative="3e-77",absolute="1e-90")
    for i,check in enumerate(r["checks"]):
        limit,relative_limit,floor,absolute_gate=GATES[check["gate"]]
        assert check["primary_limit"]==limit and check["relative_limit"]==relative_limit
        assert check["absolute_gate"]==absolute_gate
        actual,reference=D(check["actual"]),D(check["reference_80digit"])
        absolute=abs(actual-reference)
        normalized=absolute/(1+abs(reference))
        relative=None if reference==0 else absolute/abs(reference)
        applied=relative_limit is not None and abs(reference)>=D(floor)
        passed=(actual.is_finite() and reference.is_finite()
                and (absolute if absolute_gate else normalized)<=D(limit)
                and (not applied or relative<=D(relative_limit)))
        assert check["passed"]==passed is True
        assert check["relative_gate_applied"]==applied
        near(absolute,check["absolute_error"]);near(normalized,check["normalized_error"])
        if relative is None:
            assert check["relative_error"] is None
        else:
            near(relative,check["relative_error"])
        metrics.append({"index":i,"gate":check["gate"],"identity":check["identity"],
                        "absolute":str(absolute),"normalized":str(normalized),
                        "relative":None if relative is None else str(relative),"relative_applied":applied})

    expected_blocks=Counter((s["name"],o) for s in roster["cells"] for o in roster["oracle_logit_offsets"])
    assert Counter((b["block"],b["center_offset"]) for b in r["independent_block_rows"])==expected_blocks
    assert len(r["independent_block_rows"])==12
    trace_map={trace_key(t):t for t in r["all_solved_block_traces"]}
    assert len(trace_map)==len(r["all_solved_block_traces"])==1102
    used_blocks=set()
    for j,block in enumerate(r["independent_block_rows"]):
        base=816+8*j
        assert block["checks"]==list(range(base,base+8))
        assert block["z"]==bounds[block["block"]]["center"]+block["center_offset"]
        actual=block["actual"]
        trace=trace_map[trace_key(actual)]
        assert all(trace[k]==v for k,v in actual.items())
        labels=["block threshold","block cost","block value","block risk","block message",
                "block message derivative z","block message derivative g_E","block message derivative g_N"]
        values=[actual[k] for k in ("threshold","cost","value","risk","message","message_z","message_ge","message_gn")]
        for k in range(8):
            c=r["checks"][base+k]
            assert c["label"]==labels[k] and c["actual"]==values[k]
            assert c["identity"]=={"block":block["block"],"center_offset":block["center_offset"]}
            assert c["gate"]==("threshold" if k==0 else "block_value" if k<5 else "block_gradient")
        for k,derivative in enumerate(block["oracle_derivatives"]):
            assert derivative["coordinate"]==("z","g_E","g_N")[k]
            assert derivative["reference_80digit"]==r["checks"][base+5+k]["reference_80digit"]
            original=(block["z"],block["g_E"],block["g_N"])[k]
            near(D("1e-18")*max(D(1),abs(D(original))),derivative["step_80digit"],relative="1e-28")
        used_blocks.update(block["checks"])
    assert used_blocks==set(range(816,912))
    assert len(r["independent_high_precision_bounds"])==4
    assert Counter(p["block"] for p in r["independent_high_precision_bounds"])==Counter(bounds.keys())
    for item in r["independent_high_precision_bounds"]:
        vals={k:D(v) for k,v in item["values_80digit"].items()}
        assert all(v.is_finite() and v>0 for v in vals.values())
        assert vals["q_bound"]<D(".4") and item["q_below_point_four"] is True

    invariants=0
    for row in r["all_solved_block_traces"]:
        b=bounds[row["block"]]
        assert row["q_bound"]==b["kappa_lip"]*(row["g_e"]*b["n_max"]+row["g_n"]*b["m_n"])
        gk=0. if row["disable_feedback"] else row["kappa_prime"]*(-row["g_e"]*row["risk"]-row["g_n"]*row["risk_cost_derivative"])
        assert row["g_k"]==gk and row["implicit_denominator"]==1-gk
        residual=abs(row["cost"]-row["mapped_cost"])/(1+abs(row["cost"]))
        assert row["feedback_residual_normalized"]==residual
        checks={"root_strict_window":b["c_min"]<row["threshold"]<b["c_max"],
                "cost_strict_window":b["k_low"]<row["cost"]<b["k_high"],
                "active_margin":row["active_gap"]>=b["observation"]-b["c_max"]>0,
                "q_lower_bound":row["q_derivative"]>=b["q_min"]*(1-1e-10),
                "gain_budget":row["q_bound"]<=.4+1e-12,
                "actual_gain_slope":abs(gk)<=row["q_bound"]+1e-10,
                "implicit_denominator":row["implicit_denominator"]>=1-row["q_bound"]-1e-10,
                "feedback_residual":residual<=1e-10,
                "sigmoid_argument":abs(row["argument"])<=30}
        assert row["invariant_checks"]==checks and all(checks.values()) and row["invariants_passed"] is True
        assert row["active_gap"]==b["observation"]-row["threshold"]
        argument=row["z"] if row["disable_feedback"] else row["z"]+row["g_e"]*row["value"]-row["g_n"]*row["risk"]
        assert argument==row["argument"]
        assert row["message_z"]==row["wrong_message_z_omitting_denominator"]/row["implicit_denominator"]
        assert row["message_ge"]==(0. if row["disable_feedback"] else row["message_z"]*row["value"])
        assert row["message_gn"]==(0. if row["disable_feedback"] else -row["message_z"]*row["risk"])
        assert row["iterations"]>0 and row["function_calls"]>=row["iterations"]
        invariants+=len(checks)
    assert invariants==9918 and all(not rows for rows in r["failed_solve_attempts"].values())

    negative=r["negative_controls"]
    omit=negative["omitted_implicit_denominator"]
    assert omit["forward_identical"] is True
    # The wrong-forward output is not separately stored. Its equality is
    # therefore a retained run assertion plus a source-level forward identity,
    # not an independently rebuilt raw output comparison in this audit.
    middle=steps[1]
    assert omit["reference_step"]==middle and omit["required_above"]==1e-4 and omit["block_required_above"]==1e-3
    wrong_errors=[[abs(a-b)/(1+abs(b)) for a,b in zip(ar,br)]
                  for ar,br in zip(omit["wrong_jacobian"],rebuilt[middle])]
    assert wrong_errors==omit["normalized_discrepancies"]
    wrong_max=max(flatten(wrong_errors))
    assert wrong_max==omit["maximum_normalized_discrepancy"] and wrong_max>1e-4
    assert len(omit["independent_block_rows"])==12
    block_gaps=[]
    for wrong,block in zip(omit["independent_block_rows"],r["independent_block_rows"]):
        assert wrong["block"]==block["block"] and wrong["center_offset"]==block["center_offset"]
        assert wrong["wrong_derivative"]==block["actual"]["wrong_message_z_omitting_denominator"]
        assert wrong["reference_80digit"]==block["oracle_derivatives"][0]["reference_80digit"]
        ref=D(wrong["reference_80digit"])
        gap=abs(D(wrong["wrong_derivative"])-ref)/abs(ref)
        near(gap,wrong["relative_separation"]);block_gaps.append(gap)
    near(max(block_gaps),omit["maximum_block_relative_discrepancy"])
    assert max(block_gaps)>D("1e-3")
    disabled=negative["disabled_feedback"]
    disabled_errors=[[abs(a-b)/(1+abs(b)) for a,b in zip(ar,br)]
                     for ar,br in zip(disabled["output"],r["output"])]
    assert disabled_errors==disabled["normalized_discrepancies"]
    disabled_max=max(flatten(disabled_errors))
    assert disabled["required_above"]==1e-4 and disabled_max==disabled["maximum_normalized_discrepancy"] and disabled_max>1e-4

    labels=("float32","non_CPU_meta","nonfinite_input","negative_gain","over_budget_gain",
            "observation_at_window","saturated_argument","double_backward")
    assert tuple(c["label"] for c in r["rejection_checks"])==labels
    for refusal in r["rejection_checks"]:
        assert refusal["passed"] is True and refusal["reason"]
        assert refusal["exception_type"]==("RuntimeError" if refusal["label"]=="double_backward" else "BoundaryNetworkDomainError")
    cross=[]
    for out in range(8):
        for inp in range(8):
            if out//2!=inp//2:
                assert analytic[out][26+inp]==0.
                assert all(rebuilt[step][out][26+inp]==0. for step in steps)
                cross.append((out,inp))
    assert len(cross)==48
    gain_column_maxima={coordinates[j]:max(abs(analytic[out][j]) for out in range(8)) for j in range(8)}
    assert all(v>0 for v in gain_column_maxima.values())
    parameter_column_maxima={coordinates[j]:max(abs(analytic[out][j]) for out in range(8)) for j in range(26)}
    assert all(v>0 for v in parameter_column_maxima.values())

    maxima={gate:max((m for m in metrics if m["gate"]==gate),key=lambda m:D(m["normalized"])) for gate in GATES}
    absolute_maxima={gate:max((m for m in metrics if m["gate"]==gate),key=lambda m:D(m["absolute"])) for gate in GATES}
    relative_maxima={gate:max((m for m in metrics if m["gate"]==gate and m["relative"] is not None),
                             key=lambda m:D(m["relative"]),default=None) for gate in GATES}
    summary=r["summary"]
    for gate in GATES:
        near(D(maxima[gate]["normalized"]),summary["maximum_normalized_error_by_gate"][gate])
        applied=[D(m["relative"]) for m in metrics if m["gate"]==gate and m["relative_applied"]]
        near(max(applied,default=D(0)),summary["maximum_gated_relative_error_by_gate"][gate])
    assert summary["numeric_checks"]==912 and summary["network_gradient_comparisons"]==816
    assert summary["solved_block_trace_count"]==1102 and summary["trace_invariant_checks"]==9918
    assert summary["trace_invariant_failures"]==summary["failed_numeric_checks"]==0
    assert summary["rejections_passed"]==summary["rejections"]==8 and summary["independent_block_cases"]==12
    assert r["failed_check_indices"]==[] and r["passed"] is True and summary["passed"] is True
    assert r["higher_order_autograd_supported"] is r["financial_or_population_gradients_qualified"] is r["dataset_quality_or_training_speed_claim"] is False
    for field,aggregation,tracefield in (("maximum_feedback_residual",max,"feedback_residual_normalized"),
                                        ("maximum_q_bound",max,"q_bound"),
                                        ("minimum_implicit_denominator",min,"implicit_denominator")):
        assert summary[field]==aggregation(t[tracefield] for t in r["all_solved_block_traces"])
    assert summary["maximum_actual_abs_g_k"]==max(abs(t["g_k"]) for t in r["all_solved_block_traces"])
    return {
        "schema":"hepta.hcsn.independent-boundary-network-evidence-audit.v1",
        "result_sha256":RESULT_SHA,"manifest_sha256":MANIFEST_SHA,"all_25_source_pins_verified":True,
        "parameter_count":26,"raw_gain_coordinates":8,"input_coordinates":8,"output_coordinates":8,
        "raw_finite_difference_columns_rebuilt":102,"network_gradient_checks_recomputed":816,
        "all_numeric_checks_recomputed":912,"independent_block_cases":12,
        "saved_unique_solve_traces":1102,"trace_invariants_recomputed":9918,"refusals_verified":8,
        "cross_sample_exact_zero_jacobian_entries":48,"corresponding_fd_zeros_across_three_steps":144,
        "all_26_parameter_columns_have_nonzero_observed_sensitivity":True,
        "raw_gain_column_max_abs_derivatives":gain_column_maxima,
        "maxima_normalized":maxima,"maxima_absolute":absolute_maxima,"maxima_relative_including_below_floor":relative_maxima,
        "negative_control_recomputed_gaps":{"network_derivative":wrong_max,"block_relative":str(max(block_gaps)),"disabled_output":disabled_max},
        "negative_control_wrong_forward_identity_evidence":"Retained true run flag plus source identity; raw wrong-forward output was not separately stored",
        "original_wall_seconds":r["wall_seconds"],"audit_wall_seconds":time.monotonic()-started,
        "candidate_imports":0,"oracle_imports":0,"torch_imports":0,"new_model_forwards":0,"new_fits":0,
        "scope":"First-order active-branch stationary four-cell F64 CPU graph; no optimizer update, phase crossing, physical-parameter training or performance benchmark",
    }


if __name__=="__main__":
    with localcontext() as context:
        context.prec=110
        report=audit()
    path=ROOT/"hx_boundary_network_independent_audit.json"
    with path.open("x") as handle:
        json.dump(report,handle,indent=2,allow_nan=False);handle.write("\n")
    print(json.dumps({k:v for k,v in report.items() if not k.startswith("maxima_")},indent=2))
