"""Enclose even A's pre-try validation, sampler construction and observer install."""
import time
import traceback

from selected_path import run_path


def attempt_path(model, inputs, spec, attempt):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    attempt.update(request=dict(spec), complete=False, path={}, error=None,
                   path_called=False, binding_after_call_observed=None, binding_recovery_attempted=False)
    owned, previous = "linear" in vars(model), vars(model).get("linear")
    error, output = None, None
    try:
        attempt["path_called"] = True
        _, output = run_path(model, inputs, spec["seed"], spec["input_id"], spec["arm"],
                             attempt["path"], witness=spec["witness"])
        attempt["returned_image"] = True
    except BaseException as caught:
        error = caught
        attempt["error"] = dict(type=type(caught).__name__, message=str(caught),
                                traceback="".join(traceback.format_exception(caught)))
    finally:
        preserved = ("linear" in vars(model) and vars(model)["linear"] is previous) if owned else "linear" not in vars(model)
        attempt["binding_after_call_observed"] = preserved
        attempt["path_internal_restore_observation"] = attempt["path"].get("observer_restored")
        if not preserved:
            attempt["binding_recovery_attempted"] = True
            try:
                if owned:
                    model.linear = previous
                else:
                    del model.linear
                attempt["binding_recovery_succeeded"] = (("linear" in vars(model) and vars(model)["linear"] is previous)
                                                        if owned else "linear" not in vars(model))
            except BaseException as caught:
                attempt["binding_recovery_error"] = dict(type=type(caught).__name__, message=str(caught))
        attempt.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu,
                       complete=error is None and preserved and attempt["path"].get("complete") is True)
    if error is not None:
        raise error
    if not attempt["complete"]:
        raise RuntimeError("path_binding_or_completion_failed")
    return output
