"""Bounded numerical-environment qualification of unchanged author functions."""
import hashlib
import os
import sys
import time
import traceback

from binding import atomic_json


def comparison(a, b, torch):
    assert isinstance(a, torch.Tensor) and isinstance(b, torch.Tensor)
    same_shape = a.shape == b.shape and a.dtype == b.dtype
    if not same_shape:
        return {"same_shape_and_dtype": False, "left_shape": list(a.shape), "right_shape": list(b.shape)}
    x = a.detach().cpu().contiguous(); y = b.detach().cpu().contiguous()
    difference = x.double() - y.double()
    return {"same_shape_and_dtype": True, "shape": list(x.shape), "dtype": str(x.dtype),
            "byte_equal": x.numpy().tobytes() == y.numpy().tobytes(),
            "left_sha256": hashlib.sha256(x.numpy().tobytes()).hexdigest(),
            "right_sha256": hashlib.sha256(y.numpy().tobytes()).hexdigest(),
            "different_elements": int((x != y).sum()),
            "max_absolute_difference": float(difference.abs().max()) if difference.numel() else 0.,
            "difference_Frobenius": float(difference.norm())}


def one_mode(threads, state, images, labels, row, fixed, m, torch):
    affinity_before = sorted(os.sched_getaffinity(0))
    torch.set_num_threads(threads)
    snapshots = {}; events = []
    paths = {m.__file__, m.baselines.__file__}
    original_trace = sys.gettrace()
    assert original_trace is None, "UNEXPECTED_PREEXISTING_TRACE"
    def capture(frame, event, arg):
        if frame.f_code.co_filename not in paths or frame.f_code.co_name not in {"directions", "candidates"}:
            return None
        if event in {"return", "exception"}:
            snapshots[frame.f_code.co_name] = dict(frame.f_locals)
            if event == "exception":
                events.append({"function": frame.f_code.co_name, "line": frame.f_lineno,
                               "type": arg[0].__name__, "message": str(arg[1])})
        return capture
    wall = time.perf_counter(); cpu = time.process_time()
    result = {"requested_threads": threads, "CPU_affinity_before": affinity_before,
              "source_parameter_updates": 0, "test_or_validation_evaluations": 0}
    try:
        sys.settrace(capture)
        m.directions(state, images, labels, row, fixed)
        result["original_function_succeeded"] = True
    except AssertionError as error:
        result["original_function_succeeded"] = False
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc(limit=8)}
    finally:
        sys.settrace(original_trace)
    result.update(CPU_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
                  threads_after_original_call=torch.get_num_threads(), exception_events=events,
                  CPU_affinity_after=sorted(os.sched_getaffinity(0)))
    assert result["CPU_affinity_before"] == result["CPU_affinity_after"] and len(affinity_before) == 1
    direction = snapshots.get("directions", {})
    baseline = snapshots.get("candidates", {})
    shared = {}
    for key in ["H", "logits", "residual", "gram", "ridge"]:
        if key in direction and key in baseline:
            shared[key] = comparison(direction[key], baseline[key], torch)
    result["intermediate_comparison"] = shared
    full = direction.get("full", {})
    expected = direction.get("expected", {})
    result["final_weights"] = {}
    for method in ["ridge", "pinv"]:
        if method in full and method in expected:
            result["final_weights"][method] = comparison(
                state[m.WEIGHT] + full[method], expected[method][m.WEIGHT], torch)
    return result


def qualify_thread_modes(state, images, labels, row, fixed, m, torch, destination):
    start_wall = time.perf_counter(); start_cpu = time.process_time()
    before = {key: value.detach().cpu().contiguous().numpy().tobytes() for key, value in state.items()}
    record = {"schema": "heptatrader.wsp.diagnosis_repair.thread_qualification.v1",
              "protocol": "Fixed modes 1 then2; mode2 is required because unchanged original baseline explicitly sets2.",
              "original_function_bodies_changed": False, "modes": [], "qualified": False,
              "validation_or_test_used": False, "optimizer_updates": 0,
              "original_directions_invocations": 0, "failure": None}
    try:
        for threads in [1, 2]:
            record["original_directions_invocations"] += 1
            record["modes"].append(one_mode(threads, state, images, labels, row, fixed, m, torch))
            atomic_json(destination, record)
        required = record["modes"][1]
        assert required["original_function_succeeded"], "AUTHOR_TWO_THREAD_EQUALITY_FAILED"
        assert set(required["final_weights"]) == {"ridge", "pinv"}
        assert all(item["byte_equal"] for item in required["final_weights"].values()), "TWO_THREAD_WEIGHT_BYTES_DIFFER"
        assert all(value.detach().cpu().contiguous().numpy().tobytes() == before[key] for key, value in state.items()), "QUALIFICATION_MUTATED_SOURCE"
        record["qualified"] = True
    except BaseException as error:
        record["failure"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        torch.set_num_threads(1)
        record.update(CPU_seconds=time.process_time()-start_cpu,
                      wall_seconds=time.perf_counter()-start_wall,
                      validation_or_test_scoring_performed=False,
                      extra_original_direction_invocations=record["original_directions_invocations"])
        atomic_json(destination, record)
    return record

