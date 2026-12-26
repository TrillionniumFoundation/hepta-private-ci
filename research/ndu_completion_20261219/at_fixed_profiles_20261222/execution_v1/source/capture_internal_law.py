"""One additional capture pass for exactly baseline/mean/full; existing model and owner.
Returns arrays to the existing bounded output layer; this module performs no file I/O.
"""
import time
import numpy as np
import torch
from common import require, tensor_data
from train import check_outcome, parameter_identity
from training_shape import fixed_training_model
from rescore_arrays import pin
import law_full_metrics as fm

ORDER = ("initial_baseline", "mean600", "full_root600")
TABLE = ("metrics", "root_moment_eta5", "quality", "pixel", "macs", "utility", "route_mass")
SHAPES = dict(p0=(10,), pt=(10, 10), pit=(10, 10), a0=(10, 3), at=(10, 10, 3), ai=(10, 3),
              leaf_mass=(320,), leaf_quality=(320,), leaf_pixel=(320,),
              leaf_exp=(320,), leaf_argument=(320,))
COPY_CAP = 128 * 1024 * 1024


def new_capture_work():
    return dict(attempted=[], completed=[], phase="not_started", full_score_calls=[],
        full_summary_contexts=0, copy_reserved=0, copy_returned=0, cost_check_elements=0,
        identity_reserved=0, identity_returned=0, first_error=None,
        endpoints={}, updates=0, reverse_calls=0, random_draws=0, root_log_calls=0)


def copy_array(value, work, shape, kind):
    dtype = np.dtype("<f8") if kind == "float" else np.dtype("<i8")
    require(type(value) is np.ndarray and value.dtype == dtype and value.shape == shape,
            "Exact captured array layout")
    size = value.nbytes
    require(work["copy_reserved"] + size <= COPY_CAP, "Finite snapshot copy budget")
    work["copy_reserved"] += size
    result = value.copy(order="C")
    work["copy_returned"] += result.nbytes
    return result


def concatenate(parts, work):
    size = sum(part.nbytes for part in parts)
    require(work["copy_reserved"] + size <= COPY_CAP, "Finite concatenation budget")
    work["copy_reserved"] += size
    result = np.concatenate(parts)
    work["copy_returned"] += result.nbytes
    return result


def model_identity(model, work):
    require(fixed_training_model(model) == {"parameters": 18, "buffers": 3, "modules": 2}
            and all(not m._forward_hooks and not m._forward_pre_hooks and not m._backward_hooks
                    for m in model.modules()), "Original complete model without hooks")
    require(work["identity_reserved"] + 119864 <= 719184, "Six complete model identity observations")
    work["identity_reserved"] += 119864
    parameters = parameter_identity(model)
    buffers = {name: pin(value.detach().numpy()) for name, value in model.named_buffers()}
    work["identity_returned"] += 119864
    return parameters, buffers


@torch.no_grad()
def capture_policy(name, model, data, expected_parameters, expected_buffers, deadline, work):
    require(len(work["attempted"]) < len(ORDER) and name == ORDER[len(work["attempted"])]
            and work["first_error"] is None, "Fixed one-pass three-policy order")
    require(data["id"].dtype == data["label"].dtype == np.dtype("<i8")
            and data["id"].shape == data["label"].shape == (1078,), "Original P1078 identities")
    work["attempted"].append(name)
    record = dict(parameter_before=None, parameter_after=None, buffers_before=None,
                  buffers_after=None, complete=False, failure=None)
    work["endpoints"][name] = record
    try:
        record["parameter_before"], record["buffers_before"] = model_identity(model, work)
        require(record["parameter_before"] == expected_parameters
                and record["buffers_before"] == expected_buffers, "Frozen endpoint parameters and buffers")
        collected, snapshot = {key: [] for key in TABLE}, {key: [] for key in SHAPES}
        costs = None
        for offset in range(0, 1078, 64):
            require(time.monotonic() < deadline, "Deadline before fixed capture batch")
            count = min(64, 1078 - offset)
            row = dict(phase=name, offset=offset, contexts=count, returned=False, work=fm.new_work())
            require(len(work["full_score_calls"]) < 51, "At most 51 paid full trees")
            work["full_score_calls"].append(row)
            work["phase"] = name + ":" + str(offset)
            result = fm.full_metrics(model, *tensor_data(data, slice(offset, offset + count)),
                work=row["work"], forward_mac_limit=646432 * count, capture_law_snapshot=True)
            captured = result.pop("law_snapshot")
            # Original check_outcome accepts Tensor values only; remove the new container first.
            check_outcome(result)
            require(set(captured) == set(SHAPES) | {"leaf_cost"}, "Complete reused intermediate set")
            for key in TABLE:
                value = result[key].detach().numpy()
                shape = (count, 4) if key == "metrics" else ((count, 5) if key == "route_mass" else (count,))
                collected[key].append(copy_array(value, work, shape, "float"))
            for key, shape in SHAPES.items():
                value = captured[key].detach().numpy()
                snapshot[key].append(copy_array(value, work, (count,) + shape, "float"))
            current_cost = captured["leaf_cost"].detach().numpy()
            work["cost_check_elements"] += 320
            require(work["cost_check_elements"] <= 51 * 320, "Fixed cost-buffer checks")
            require(current_cost.dtype == np.dtype("<f8") and current_cost.shape == (320,)
                    and np.array_equal(current_cost, np.repeat(
                        np.asarray([6080, 9568, 14496, 11296, 14496], dtype="<f8"),
                        [10, 100, 100, 10, 100])), "Original linear-MAC cost buffer")
            if costs is None:
                costs = copy_array(current_cost, work, (320,), "float")
            else:
                require(np.array_equal(current_cost, costs), "Cost buffer unchanged within capture")
            row["returned"] = True
        table = {key: concatenate(parts, work) for key, parts in collected.items()}
        saved = {key: concatenate(parts, work) for key, parts in snapshot.items()}
        table["id"] = copy_array(data["id"], work, (1078,), "int")
        saved["id"] = copy_array(data["id"], work, (1078,), "int")
        saved["label"] = copy_array(data["label"], work, (1078,), "int")
        saved["leaf_cost"] = costs
        record["parameter_after"], record["buffers_after"] = model_identity(model, work)
        require(record["parameter_after"] == record["parameter_before"]
                and record["buffers_after"] == record["buffers_before"]
                and all(p.grad is None for p in model.parameters()), "No endpoint update or reverse")
        work["full_summary_contexts"] += 1078
        record["complete"] = True
        work["completed"].append(name)
        return table, saved
    except BaseException as error:
        record["failure"] = dict(type=type(error).__name__, message=str(error)[:1000])
        work["first_error"] = record["failure"]
        raise


def finish_capture(work):
    require(tuple(work["attempted"]) == tuple(work["completed"]) == ORDER
            and work["first_error"] is None and len(work["full_score_calls"]) == 51
            and work["full_summary_contexts"] == 3234, "Complete three-policy capture")
    fields = ("linear_attempted_mac", "linear_returned_mac",
              "moment_exp_attempted_elements", "moment_exp_returned_elements",
              "metric_scalar_attempted", "metric_scalar_returned")
    totals = {key: sum(row["work"][key] for row in work["full_score_calls"]) for key in fields}
    require(totals == dict(zip(fields, [2090561088, 2090561088, 1034880, 1034880,
                                      112585392, 112585392]))
            and all(row["returned"] and row["work"]["completed"] and row["work"]["first_error"] is None
                    for row in work["full_score_calls"])
            and work["copy_reserved"] == work["copy_returned"] <= COPY_CAP
            and work["identity_reserved"] == work["identity_returned"] == 719184
            and work["cost_check_elements"] == 16320,
            "Exact paid model work and finite capture copies")
    return totals
