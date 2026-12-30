"""One fixed sample per modality, exact initialization, and all predeclared work."""
import json
import torch
from model_data import batch, construct
from qualified_context_io import snapshot, snapshot_equal, restore
from structured_cases import SEEDS, PROFILE, AUXILIARY, EXPECTED
from structured_context_stream import ContextHead
from structured_common import checked_row
from structured_prefixes import original_reference, structured_prefixes
from structured_gradients import identity_gradients, fixed_head_differences
from structured_lifecycle import continuation_and_reset, focused_mutation_rejections

def actual_auxiliary(ev,kind):
    episodes = [row for row in ev.episodes if row["kind"]==kind]
    backward = [row for row in ev.backward if row["kind"]==kind]
    return dict(ev.auxiliary[kind],streams=ev.stream_counts[kind],
        advance_input_checks=ev.meter.advance_counts[kind],
        backward_entries=len(backward),
        backward_completed=sum(row["status"]=="SUCCEEDED" for row in backward),
        stream_attempt_rows=sum(len(row["attempts"]) for row in episodes),
        appended_failed_rows=sum(event["status"]=="FAILED" for row in episodes for event in row["attempts"]))

def run_modality(ev,kind,loaded,modules,types,source_sha):
    ev.emit(kind+".construct")
    model, metadata = construct(kind,loaded,modules,types)
    head = ContextHead(kind,SEEDS[kind]).eval()
    raw,target,lengths = checked_row(kind,batch(kind,loaded))
    old_input = raw.detach().clone().requires_grad_(True)
    new_input = raw.detach().clone().requires_grad_(True)
    saved = snapshot(model,head)
    config_before = json.dumps(model.configuration,sort_keys=True,allow_nan=False)
    report = dict(kind=kind, scope="fixed_train_sample_identity_and_gradient_qualification",
        sample=PROFILE[kind], original=metadata, initialization=head.initialization,
        head_parameters=sum(p.numel() for p in head.parameters()),
        head_trainable_parameters=sum(p.numel() for p in head.parameters() if p.requires_grad),
        optimization_updates=0, scalar_root_calls=0)
    ev.live[kind+".report"] = report
    ev.meter.attach(kind,model,head)
    name = kind+".baseline.pt"
    ev.private_stage(name,dict(snapshot=saved,input=raw,target=target,lengths=lengths,
        metadata_json=json.dumps(report,sort_keys=True,allow_nan=False)))
    ev.flush_private(name)
    primary_error = None
    try:
        reference = original_reference(ev,kind,model,old_input,lengths)
        stream,decoded,prefix = structured_prefixes(ev,kind,model,head,new_input,lengths,source_sha,reference)
        report["prefix_identity"] = prefix
        gradients,head_gradients = identity_gradients(ev,kind,model,head,old_input,new_input,target,
                                                      lengths,reference,stream,decoded)
        report["gradient_identity"] = gradients
        report["head_finite_differences"] = fixed_head_differences(ev,kind,model,head,raw,target,
                                                                 lengths,source_sha,head_gradients)
        report["continuation_and_reset"] = continuation_and_reset(ev,kind,model,head,raw,lengths,
                                                source_sha,reference["result"]["reconstruction"].detach())
        report["focused_rejections"] = focused_mutation_rejections(ev,kind,model,head,raw,lengths,source_sha)
        report["pre_restore_parameter_values_flags_grads_rng_equal"] = snapshot_equal(model,head,saved)
    except BaseException as error:
        primary_error = error
        raise
    finally:
        try:
            restore(model,head,saved)
            report["exact_original_values_flags_grads_rng_restored"] = snapshot_equal(model,head,saved)
            report["configuration_unchanged"] = config_before==json.dumps(model.configuration,sort_keys=True,allow_nan=False)
            report["restore_does_not_reset_parameter_version_counters"] = True
        except BaseException as error:
            ev.retention_errors.append(dict(stage=kind+".restore",type=type(error).__name__,error=str(error)[:512]))
            if primary_error is None:
                raise
    report["physical_meter"] = dict(ev.meter.by_kind[kind])
    report["auxiliary"] = actual_auxiliary(ev,kind)
    report["fixed_meter_passed"] = report["physical_meter"]==EXPECTED[kind] and report["auxiliary"]==AUXILIARY[kind]
    report["functional_identity_passed"] = all((report["prefix_identity"]["passed"],
        report["gradient_identity"]["identity_passed"],report["continuation_and_reset"]["passed"],
        report["focused_rejections"]["passed"],report["fixed_meter_passed"],
        report["pre_restore_parameter_values_flags_grads_rng_equal"],
        report["exact_original_values_flags_grads_rng_restored"],report["configuration_unchanged"]))
    report["head_signal_and_fd_passed"] = (report["gradient_identity"]["head_signal_resolved"]
                                          and report["head_finite_differences"]["passed"])
    report["passed"] = report["functional_identity_passed"] and report["head_signal_and_fd_passed"]
    ev.write_json(kind+".QUALIFICATION.json",report)
    ev.completed.append(kind)
    ev.emit(kind+".completed",dict(passed=report["passed"],
        functional_identity_passed=report["functional_identity_passed"],
        head_signal_and_fd_passed=report["head_signal_and_fd_passed"]))
    return report
