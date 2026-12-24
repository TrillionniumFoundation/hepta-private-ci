"""Source only: complete saved-data cost preparation; no model, reverse, LP or endpoint call."""
from pathlib import Path
import time
import traceback
from baseline_adapter import model_roles,rows,pin_only
from bounded_npz import read_json,read_pinned,selected,integers
from exact_cost import ROWS,need,number,record,anchored_gradient
from preparation_io import Work,COUNTERS

SEEDS=(7103,8207,9301)


def execute(config,pins,output,checkpoint):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    work=Work(lambda event:output.append("WORK_EVENTS.jsonl.gz",event))
    completed,models,first,observed_inputs=[],{},None,{}
    root,old=Path(config["baseline_root"]),Path(config["old_frozen_root"])
    need(config["schema"]=="hepta.hard-mac.cost-input-paths.v1"
         and pins["schema"]=="hepta.root-law-bias.hard-mac.source-input-bindings.v1"
         and set(config["models"])==set(map(str,SEEDS)), "fixed_preparation_contract")
    reservation=work.reserve(dict(stage="all_saved_cost_inputs",seeds=list(SEEDS),rows=1536,
        anchors=15360,coordinate_terms=983040,model_calls=0,reverse_API_calls=0,
        registered_caps=dict(COUNTERS)))
    try:
        data_pin=pin_only(pins["data"])
        data=read_pinned(config["data_path"],data_pin,work,checkpoint)
        values,evidence=selected(data,{"x.npy","id.npy","target.npy","label.npy"},
            {"id.npy":("<i8",(ROWS,))},work,checkpoint)
        ids=integers(values["id.npy"])
        need(len(ids)==len(set(ids))==ROWS, "all_training_identifiers")
        observed_inputs[config["data_path"]]=data_pin
        output.json("INPUT_ORDER.json",dict(ids=ids,indices=list(range(ROWS)),data=data_pin,
                    selected_members=evidence,labels_or_targets_decoded=False))
        for seed in SEEDS:
            checkpoint()
            label=str(seed)
            summary_name="science/"+label+"/k0/SUMMARY.json"
            summary=read_json(root/summary_name,pins["baseline_files"][summary_name],work,checkpoint)
            need(summary["seed"]==seed and summary["rows"]==ROWS and summary["input_ids"]==ids,
                 "baseline_k0_full_training_identity")
            observed_inputs[str(root/summary_name)]=pins["baseline_files"][summary_name]
            model=model_roles(seed,root,pins,config["models"][label],work,checkpoint)
            models[label]=model
            observed_inputs[str(root/("science/"+label+"/k0/MODEL_ROLES.json"))]=pins["baseline_files"][
                "science/"+label+"/k0/MODEL_ROLES.json"]
            for role in ("actor","generator","checkpoint"):
                observed_inputs[config["models"][label][role]]=pin_only(pins["original_models"][label][role])
            certificate_name="fixed_directions/CERTIFICATE_"+label+".json"
            certificate=read_json(old/certificate_name,pins["fixed_gradient_certificates"][label],
                                  work,checkpoint,65536)
            observed_inputs[str(old/certificate_name)]=pins["fixed_gradient_certificates"][label]
            need(certificate["schema"]=="hepta.interior-guard-patch.seed-certificate.v1"
                 and certificate["seed"]==seed and certificate["input"]["seed"]==seed
                 and certificate["input"]["original_bias_hex"]==model["original_bias_hex"],
                 "original_saved_gradient_and_bias_roles")
            gradients=certificate["input"]["gradients"]
            need(type(gradients) is list and len(gradients)==3
                 and all(type(row) is list and len(row)==64 for row in gradients),
                 "three_full_saved_gradients")
            for vector in gradients:
                for value in vector:
                    number(value)
            def source_rows():
                for row in rows(seed,root,pins,ids,work,checkpoint,
                        lambda event:output.append(label+"/VOLUME_INPUTS.jsonl.gz",event)):
                    output.append(label+"/SOURCE_ROWS.jsonl.gz",row)
                    yield row
            work.bump("gradient_calls_attempted",1)
            gradient,gradient_work=anchored_gradient(source_rows(),model["alpha_image_hex"],
                model["scale_image_hex"],
                lambda event:output.append(label+"/PROBABILITY_ANCHORS.jsonl.gz",dict(seed=seed,**event)),
                work.bump)
            work.bump("gradient_calls_returned",1)
            for start in range(0,ROWS,32):
                name="science/"+label+"/k0/ARRAYS_"+str(start).zfill(3)+".npz"
                observed_inputs[str(root/name)]=pins["baseline_files"][name]
            result=dict(schema="hepta.hard-mac.saved-cost-vector.v1",seed=seed,rows=ROWS,
                cost_gradient=[record(value) for value in gradient],gradients=gradients,
                original_bias_hex=model["original_bias_hex"],model_roles=model,
                original_gradient_source=pins["fixed_gradient_certificates"][label],
                cost_reference="saved dyadic anchored two-action sigmoid reference",
                gradient_work=gradient_work,actual_qplus_gradient_claimed=False,
                upstream_reverse_API_calls=4608,new_reverse_API_calls=0,
                new_LP_calls=0,new_endpoint_calls=0,complete=True)
            output.json("COST_"+label+".json",result)
            completed.append(seed)
        need(completed==list(SEEDS) and work.actual["gradient_coordinate_terms_attempted"]==
             work.actual["gradient_coordinate_terms_returned"]==983040
             and work.actual["probability_anchor_roundings_attempted"]==
             work.actual["probability_anchor_roundings_returned"]==
             work.actual["anchor_records_returned"]==15360
             and work.actual["baseline_volumes_completed"]==48
             and work.actual["saved_rows_yielded"]==1536, "all_rows_terms_and_every_anchor_saved")
        for path,pin in observed_inputs.items():
            read_pinned(path,pin,work,checkpoint)
        work.complete(reservation)
    except BaseException as error:
        first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        try:
            output.close()
        except BaseException as error:
            if first is None:
                first=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    passed=first is None and completed==list(SEEDS) and not output.errors
    return dict(schema="hepta.hard-mac.cost-preparation-result.v1",passed=passed,failure=first,
        completed_seeds=completed,observed_input_pins=observed_inputs,work=work.report(),
        io_before_result=output.report(),wall_before_result_ns=time.perf_counter_ns()-wall,
        cpu_before_result_ns=time.process_time_ns()-cpu,
        new_model_calls=0,new_reverse_API_calls=0,new_LP_calls=0,new_endpoint_calls=0,
        all_15360_anchor_errors_retained=passed,actual_qplus_gradient_claimed=False,
        upstream_reverse_API_calls=4608,holdout_read=False,production_adopted=False)
