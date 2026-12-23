"""Attempt-level identity, timing and failure preservation around both public operators."""
import time
import traceback
import torch
from forward_ledger import need
from pinned_inputs import model_identity
from directed_path import attempt as directed
from full_row import attempt as full
from row_evidence import validate_tables
from row_metrics import evaluate
from witness_compare import compare


def execute(kind, model, arms, spec, checkpoint, io, work, name, record, operation):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    record.update(spec=dict(spec), complete=False, outer_failures=[], outer_restore_observed=None,
                  entry_observer_binding_equal=None, observer_recovery_required=False)
    owned, previous = "linear" in vars(model), vars(model).get("linear")
    primary, result, prepared = None, None, None
    equal = lambda: (("linear" in vars(model) and vars(model)["linear"] is previous)
                     if owned else "linear" not in vars(model))
    try:
        checkpoint()
        with torch.inference_mode():
            prepared = arms(spec["arm"] if kind == "witness" else "baseline")
            record["prepared_identity"] = prepared
            result = operation()
        record["identity_after_operation"] = model_identity(model)
        need(record["identity_after_operation"] == prepared, "attempt_model_unchanged")
        checkpoint()
    except BaseException as error:
        primary = error
        record["outer_failures"].append(traceback.format_exc())
    finally:
        record["operation_phase_complete"] = record.get("complete") is True
        record["entry_observer_binding_equal"] = equal()
        if not equal():
            record["observer_recovery_required"] = True
            try:
                if owned:
                    model.linear = previous
                elif "linear" in vars(model):
                    del model.linear
                raise RuntimeError("unexpected_observer_binding_recovered")
            except BaseException as error:
                record["outer_failures"].append(traceback.format_exc())
                if primary is None:
                    primary = error
        try:
            with torch.inference_mode():
                restored = arms("baseline")
            need(restored == arms.original and equal(), "outer_original_restored")
            record["restored_identity"] = restored
            record["outer_restore_observed"] = True
        except BaseException as error:
            record["outer_restore_observed"] = False
            record["outer_failures"].append(traceback.format_exc())
            if primary is None:
                primary = error
        record.update(attempt_wall_ns=time.perf_counter_ns() - wall, attempt_cpu_ns=time.process_time_ns() - cpu,
                      complete=primary is None and result is not None and record["operation_phase_complete"]
                      and record["outer_restore_observed"] is True)
        try:
            work.add(kind, record)
            io.append(name, record)
        except BaseException as error:
            record["outer_failures"].append(traceback.format_exc())
            record["complete"] = False
            if primary is None:
                primary = error
    if primary is not None:
        raise primary
    need(record["complete"], "complete_outer_attempt")
    return result


def live(model, x, spec, arms, checkpoint, io, work, record):
    def operation():
        image = directed(model, x, spec, checkpoint, record)
        need(validate_tables(record["nodes"]) == len(record["nodes"]), "directed_saved_table_layout")
        return image
    return execute("witness", model, arms, spec, checkpoint, io, work, "WITNESSES.jsonl.gz", record, operation)


def audit(model, x, spec, arms, checkpoint, io, work, name, record, arrays, saved, target, label, witnesses):
    def operation():
        registry = full(model, x, spec, arms, checkpoint, record, arrays)
        record["physical_audit_complete"] = record["complete"]
        need(validate_tables(record["nodes"]) == 261, "complete_saved_table_layout")
        measured = evaluate(arrays, registry, saved, spec["input_index"] % 32, target, label, record, checkpoint)
        measured["input_index"] = spec["input_index"]
        record["witness_comparisons"] = []
        if spec["input_index"] == 0:
            for witness in witnesses:
                record["witness_comparisons"].append(compare(witness, arrays, record, witness["spec"]["arm"]))
            need(len(record["witness_comparisons"]) == 10, "all_seed_witness_comparisons")
        return measured
    return execute("audit", model, arms, spec, checkpoint, io, work, name, record, operation)
