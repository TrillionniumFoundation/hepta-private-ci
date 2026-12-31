"""SOURCE_ONLY: complete private values and small JSON projections; no replay."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import io
import math
import torch
from composite_refinement import CompositeState, KINDS
from training_models import tensor_identity


def plain(value):
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("finite JSON scalar")
        return value
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is torch.Tensor:
        if value.numel() > 1024 or not bool(torch.isfinite(value).all()):
            raise ValueError("large/nonfinite Tensor must use complete private bytes")
        return {"shape": list(value.shape), "dtype": str(value.dtype),
                "values": value.detach().cpu().tolist(), **tensor_identity(value)}
    if is_dataclass(value):
        return {f.name: plain(getattr(value, f.name)) for f in fields(value)}
    if type(value) in (list, tuple):
        return [plain(v) for v in value]
    if type(value) is dict:
        if all(type(k) is str for k in value):
            return {k: plain(v) for k, v in value.items()}
        return [{"key": plain(k), "value": plain(v)} for k, v in value.items()]
    raise ValueError("explicit retained type: " + type(value).__name__)


def detached(value):
    if type(value) is torch.Tensor:
        if value.device.type != "cpu" or not bool(torch.isfinite(value).all()):
            raise ValueError("finite CPU private value")
        return value.detach().clone()
    if is_dataclass(value):
        return {f.name: detached(getattr(value, f.name)) for f in fields(value)}
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is dict:
        if all(type(k) is str for k in value):
            return {k: detached(v) for k, v in value.items()}
        return [{"key": detached(k), "value": detached(v)} for k, v in value.items()]
    if type(value) in (list, tuple):
        return tuple(detached(v) for v in value)
    if value is None or type(value) in (str, bool, int, float):
        if type(value) is float and not math.isfinite(value):
            raise ValueError("finite private scalar")
        return value
    raise ValueError("explicit private-tree type")


def tensor_bytes(value):
    target = io.BytesIO()
    primary = None
    try:
        torch.save(detached(value), target)
        return target.getvalue()
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            target.close()
        except BaseException:
            if primary is None:
                raise


def prefix_payload(table, baseline_graphs, comparator):
    if table.journal["status"] != "COMPLETE":
        raise ValueError("save prefix before consuming its graph")
    return {
        "schema": "hepta.constructed-joint.private-prefix.v1",
        "ordinal": table.metadata["ordinal"],
        "contexts": {k: table.streams[k].context for k in KINDS},
        "nodes": table.nodes, "baseline_graphs": baseline_graphs,
        "deterministic_comparator": comparator,
    }


def gradient_registry(gradient):
    if (type(gradient) is not dict or len(gradient) != 42
            or not all(type(k) is str for k in gradient)):
        raise ValueError("40 active body/head tensors and two joint-gate tensors")
    result = {}
    for name, value in gradient.items():
        if (type(value) is not torch.Tensor or value.dtype != torch.float64
                or value.device.type != "cpu" or not bool(torch.isfinite(value).all())):
            raise ValueError("complete finite f64 gradient registry")
        result[name] = tensor_identity(value)
    return result


def equal_tree(a, b):
    if type(a) is torch.Tensor and type(b) is torch.Tensor:
        return (a.dtype == b.dtype and a.device == b.device
                and a.shape == b.shape and torch.equal(a, b))
    if type(a) in (list, tuple) and type(b) in (list, tuple):
        return len(a) == len(b) and all(equal_tree(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def live_snapshot(live, table):
    state = live.state
    comparisons, actual = {}, {}
    for kind, step in (("image", state.image_steps), ("speech", state.speech_steps)):
        source = table.nodes[kind][step]
        output = live.current_outputs[kind]
        states = live.streams[kind].states
        comparisons[kind] = {
            "output_equal": equal_tree(output, source["reconstruction"]),
            "state_equal": equal_tree(states, source["states"]),
            "context_equal": equal_tree(live.streams[kind].context,
                                       table.streams[kind].context),
            "prefix": step,
        }
        actual[kind] = {"reconstruction": output.detach().clone(),
                        "states": detached(states),
                        "context": live.streams[kind].context.detach().clone()}
    # Read saved nodes directly. BACKWARD_CONSUMED must not re-enter _ready APIs.
    row = {"state": plain(state), "comparisons": comparisons, "values": actual}
    if not all(v for c in comparisons.values()
               for k, v in c.items() if k.endswith("_equal")):
        error = ArithmeticError("fresh selected-only live path differs from saved prefix")
        error.retained_live_snapshot = row
        raise error
    return row


def trace_work(records):
    if type(records) is not list:
        raise ValueError("complete original Trace records")
    return {
        phase + "_" + suffix: sum(
            r.get("phase") == phase and (suffix == "started" or r.get("status") == "SUCCEEDED")
            for r in records
        )
        for phase in ("forward", "backward") for suffix in ("started", "completed")
    } | {"scalar_iterations": sum(r.get("scalar_iterations", 0) for r in records)}


def model_work(table, live):
    events = [e for a in table.journal.get("attempts", []) for e in a["events"]]
    if live is not None:
        events += [e for rows in live.journal.get("stream_events", {}).values() for e in rows]
    complete = [e for e in events if e.get("status") == "SUCCEEDED"]
    return {"model_api_started": len(events), "model_api_completed": len(complete),
            "dense_macs_completed": sum(e["declared_dense_macs_for_completed_call"]
                                        for e in complete),
            "failed_model_work_unknown": any(
                e.get("failed_model_kernel_work_unknown", False) for e in events)}


class Aggregate:
    def __init__(self):
        self.values = None
        self.ordinals = []
        self.context_values = []

    def add(self, ordinal, value, gradient):
        if ordinal != len(self.ordinals):
            raise ValueError("fixed full conditional mean accumulation order")
        registry = gradient_registry(gradient)
        if self.values is None:
            self.values = {n: g.clone() / 64 for n, g in gradient.items()}
        else:
            if set(self.values) != set(gradient):
                raise ValueError("same complete parameter registry")
            for name, g in gradient.items():
                self.values[name].add_(g / 64)
        self.ordinals.append(ordinal)
        self.context_values.append(float(value))
        return registry

    def private(self):
        if self.values is None:
            return None
        return {"schema": "hepta.constructed-joint.aggregate-gradient.v1",
                "denominator": 64, "contributing_ordinals": tuple(self.ordinals),
                "complete_conditional_objective": len(self.ordinals) == 64,
                "gradient": self.values,
                "individual_vectors_available": False,
                "not_reconstructible_from_individual_hashes": True}

    def summary(self):
        return {"contributing_ordinals": list(self.ordinals), "denominator": 64,
                "mean_of_conditional_values": sum(self.context_values) / 64,
                "complete_64_context_mean": len(self.ordinals) == 64,
                "gradient_registry": None if self.values is None
                    else gradient_registry(self.values)}
