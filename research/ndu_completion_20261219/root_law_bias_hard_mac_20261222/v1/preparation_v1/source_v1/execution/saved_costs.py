"""Independent full saved-cost verification; algebra recheck CPU is a separate parent scope."""
from pathlib import Path
from baseline_adapter import model_roles,rows,pin_only
from bounded_npz import read_json,read_pinned,selected,integers
from exact_cost import need,number,record,anchored_gradient
from preparation_io import Work,COUNTERS
from saved_streams import records,finish,strict_work

SEEDS=(7103,8207,9301)


def verify(gate,worker,config,pins,result,checkpoint):
    work=Work(lambda event:None)
    root,old=Path(config["baseline_root"]),Path(config["old_frozen_root"])
    observed={}
    data_pin=pin_only(pins["data"])
    raw=read_pinned(config["data_path"],data_pin,work,checkpoint)
    values,evidence=selected(raw,{"x.npy","id.npy","target.npy","label.npy"},
        {"id.npy":("<i8",(512,))},work,checkpoint)
    ids=integers(values["id.npy"])
    need(len(ids)==len(set(ids))==512,"complete_parent_training_IDs")
    observed[config["data_path"]]=data_pin
    need(gate.read_json(worker/"INPUT_ORDER.json")==dict(ids=ids,indices=list(range(512)),
        data=data_pin,selected_members=evidence,labels_or_targets_decoded=False),"full_saved_input_order")
    checked=[]
    for seed in SEEDS:
        checkpoint()
        label=str(seed)
        summary_name="science/"+label+"/k0/SUMMARY.json"
        summary=read_json(root/summary_name,pins["baseline_files"][summary_name],work,checkpoint)
        need(summary["seed"]==seed and summary["rows"]==512 and summary["input_ids"]==ids,
             "all_saved_baseline_summary_IDs")
        observed[str(root/summary_name)]=pins["baseline_files"][summary_name]
        model=model_roles(seed,root,pins,config["models"][label],work,checkpoint)
        name="science/"+label+"/k0/MODEL_ROLES.json"
        observed[str(root/name)]=pins["baseline_files"][name]
        for role in ("actor","generator","checkpoint"):
            observed[config["models"][label][role]]=pin_only(pins["original_models"][label][role])
        name="fixed_directions/CERTIFICATE_"+label+".json"
        certificate=read_json(old/name,pins["fixed_gradient_certificates"][label],work,checkpoint,65536)
        observed[str(old/name)]=pins["fixed_gradient_certificates"][label]
        need(certificate["schema"]=="hepta.interior-guard-patch.seed-certificate.v1"
             and certificate["seed"]==certificate["input"]["seed"]==seed
             and certificate["input"]["original_bias_hex"]==model["original_bias_hex"],
             "all_original_saved_gradient_roles")
        gradients=certificate["input"]["gradients"]
        need(type(gradients) is list and len(gradients)==3
             and all(type(v) is list and len(v)==64 for v in gradients),"saved_gradient_layout")
        for vector in gradients:
            for value in vector:
                number(value)
        row_records=records(worker/label/"SOURCE_ROWS.jsonl.gz",512,checkpoint)
        anchors=records(worker/label/"PROBABILITY_ANCHORS.jsonl.gz",5120,checkpoint)
        volumes=records(worker/label/"VOLUME_INPUTS.jsonl.gz",16,checkpoint)
        def volume(event):
            need(next(volumes)==event,"every_saved_volume_identity")
        def source_rows():
            for row in rows(seed,root,pins,ids,work,checkpoint,volume):
                need(next(row_records)==row,"every_saved_source_row")
                yield row
        def anchor(event):
            need(next(anchors)==dict(seed=seed,**event),"every_exact_anchor_and_signed_error")
        work.bump("gradient_calls_attempted",1)
        gradient,gradient_work=anchored_gradient(source_rows(),model["alpha_image_hex"],
            model["scale_image_hex"],anchor,work.bump)
        work.bump("gradient_calls_returned",1)
        for stream in (row_records,anchors,volumes):
            finish(stream)
        for start in range(0,512,32):
            name="science/"+label+"/k0/ARRAYS_"+str(start).zfill(3)+".npz"
            observed[str(root/name)]=pins["baseline_files"][name]
        expected=dict(schema="hepta.hard-mac.saved-cost-vector.v1",seed=seed,rows=512,
            cost_gradient=[record(v) for v in gradient],gradients=gradients,
            original_bias_hex=model["original_bias_hex"],model_roles=model,
            original_gradient_source=pins["fixed_gradient_certificates"][label],
            cost_reference="saved dyadic anchored two-action sigmoid reference",
            gradient_work=gradient_work,actual_qplus_gradient_claimed=False,
            upstream_reverse_API_calls=4608,new_reverse_API_calls=0,new_LP_calls=0,
            new_endpoint_calls=0,complete=True)
        need(gate.read_json(worker/("COST_"+label+".json"))==expected,"entire_saved_cost_certificate")
        checked.append(seed)
    expected=dict.fromkeys(COUNTERS,0)
    expected.update(input_file_read_attempts=134,input_file_read_returned=134,
        input_bytes_read=2*sum(pin["bytes"] for pin in observed.values()),
        NPZ_open_attempts=55,NPZ_open_returned=55,NPY_member_read_attempts=397,
        NPY_member_read_returned=397,
        NPY_uncompressed_bytes_read=work.actual["NPY_uncompressed_bytes_read"],
        saved_rows_yielded=1536,baseline_volumes_completed=48,
        gradient_calls_attempted=3,gradient_calls_returned=3,
        gradient_coordinate_terms_attempted=983040,gradient_coordinate_terms_returned=983040,
        probability_anchor_roundings_attempted=15360,probability_anchor_roundings_returned=15360,
        anchor_records_returned=15360)
    reservations=strict_work(result,expected)
    need(len(observed)==67 and result["observed_input_pins"]==observed
         and result["completed_seeds"]==checked==list(SEEDS)
         and result["all_15360_anchor_errors_retained"] is True,"complete_saved_cost_inputs_and_outputs")
    declared=dict(stage="all_saved_cost_inputs",seeds=list(SEEDS),rows=1536,
        anchors=15360,coordinate_terms=983040,model_calls=0,reverse_API_calls=0,
        registered_caps=dict(COUNTERS))
    reservation=dict(index=0,declared=declared,complete=True,
        observed_before=dict.fromkeys(COUNTERS,0),observed_after=expected)
    need(reservations==[reservation],"one_complete_prework_cost_reservation")
    stream=records(worker/"WORK_EVENTS.jsonl.gz",2,checkpoint)
    before={k:v for k,v in reservation.items() if k!="observed_after"}
    before["complete"]=False
    need(next(stream)==dict(event="reservation_before_work",**before)
         and next(stream)==dict(event="reservation_closed",**reservation),"exact_cost_reservation_events")
    finish(stream)
    need(all(result[k]==0 for k in ("new_model_calls","new_reverse_API_calls",
         "new_LP_calls","new_endpoint_calls")) and result["actual_qplus_gradient_claimed"] is False,
         "cost_preparation_scope")
    expected_files={"START.json","INPUT_ORDER.json","WORK_EVENTS.jsonl.gz","RESULT.json",
                    "DRIVER_RESULT.json","MANIFEST.json"}
    for seed in SEEDS:
        label=str(seed)
        expected_files.add("COST_"+label+".json")
        expected_files.update(label+"/"+name+".jsonl.gz" for name in
            ("SOURCE_ROWS","PROBABILITY_ANCHORS","VOLUME_INPUTS"))
    need(set(gate.inventory(worker))==expected_files,"exact_cost_output_inventory")
    return dict(checked_seeds=checked,rows=1536,anchors=15360,
        parent_saved_reference_vector_recomputations=3,parent_work=work.report(),
        new_model_calls=0,new_reverse_API_calls=0,
        scope="Full saved algebra verification; parent CPU/read bytes are additional measured work.")
