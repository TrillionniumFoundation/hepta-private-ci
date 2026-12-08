"""Data retention and source-call accounting for the frozen transition campaign."""
import copy
import json
from pathlib import Path
import sys

import numpy as np
from original_pred1.models import Model as OriginalModel

import diag_trace as trace
from optimizer_transition import Model, ResearchCandidateTransition, transition_identity

METHODS = ("__init__", "initial_state", "_step", "_head", "_coarsened_loss_and_gradient",
           "forward", "loss_and_grads", "fit_step", "_apply_gradients", "save", "load")


class SourceCalls:
    def __init__(self, directory):
        self.directory, self.label = Path(directory), "unlabelled"
        self.codes, self.counts, self.gradient_events = {}, {}, []
        self.optimizer_events, self.optimizer_frames = [], {}
        self.exception_frames = set()
        self.exception_log = []
        for prefix, cls in (("original", OriginalModel), ("candidate", Model)):
            for name in METHODS:
                if not hasattr(cls, name):
                    continue
                method = getattr(cls, name)
                key = prefix + "." + name
                self.codes[id(getattr(method, "__func__", method).__code__)] = key
                self.counts[key] = {"attempted": 0, "returned": 0, "nonnull_returned": 0,
                                    "return_events": 0, "exception_events": 0,
                                    "returns_after_exception": 0}

    def dispatch(self, frame, event, value):
        if event != "call" or id(frame.f_code) not in self.codes:
            return None
        frame.f_trace_lines = False
        frame.f_trace_opcodes = False
        self.callback(frame, event, value)
        return self.callback

    def callback(self, frame, event, value):
        key = self.codes.get(id(frame.f_code))
        if key is None:
            return
        if event == "call":
            self.counts[key]["attempted"] += 1
            if key.endswith("._apply_gradients"):
                index = len(self.optimizer_events)
                model = frame.f_locals["self"]
                dump_state(self.directory / ("optimizer-" + str(index) + "-before.npz"), model)
                row = {"index": index, "label": self.label, "before": model.steps,
                       "loss_hex": float(frame.f_locals["loss"]).hex(),
                       "rate_hex": float(frame.f_locals["lr"]).hex(),
                       "cap_hex": float(frame.f_locals["clip"]).hex(),
                       "gradient_order": list(frame.f_locals["grads"]), "completed": False}
                np.savez(self.directory / ("optimizer-" + str(index) + "-gradients.npz"),
                         **{k: v.copy() for k, v in frame.f_locals["grads"].items()})
                self.optimizer_frames[id(frame)] = row
                self.optimizer_events.append(row)
        elif event == "exception":
            self.counts[key]["exception_events"] += 1
            self.exception_frames.add(id(frame))
            self.exception_log.append({"method": key, "label": self.label,
                                       "type": value[0].__name__, "message": str(value[1]),
                                       "line": frame.f_lineno})
        elif event == "return":
            self.counts[key]["return_events"] += 1
            normal = id(frame) not in self.exception_frames
            self.exception_frames.discard(id(frame))
            self.counts[key]["returned"] += int(normal)
            self.counts[key]["nonnull_returned"] += int(normal and value is not None)
            self.counts[key]["returns_after_exception"] += int(not normal)
            if key.endswith(".loss_and_grads") and value is not None:
                loss, grads = value
                name = "source-gradient-" + str(len(self.gradient_events)) + ".npz"
                np.savez(self.directory / name, **{k: v.copy() for k, v in grads.items()})
                self.gradient_events.append({"method": key, "label": self.label, "file": name,
                                             "loss_hex": float(loss).hex()})
            if key.endswith("._apply_gradients"):
                row = self.optimizer_frames.pop(id(frame))
                model = frame.f_locals["self"]
                row.update(after=model.steps, completed=normal and value is not None)
                dump_state(self.directory / ("optimizer-" + str(row["index"]) + "-after.npz"), model)
        return self.callback

    def start(self):
        sys.settrace(self.dispatch)

    def stop(self):
        sys.settrace(None)

    def attempts(self):
        return sum(value["attempted"] for value in self.counts.values())


def fixture(cls, source):
    config = json.loads((source / "fixtures/INPUT_PROVENANCE.json").read_text())
    model = cls(**config["config"])
    with np.load(source / "fixtures/nonzero-adam.npz", allow_pickle=False) as stored:
        for group, prefix in (("params", "p_"), ("m", "m_"), ("v", "v_")):
            for key in getattr(model, group):
                getattr(model, group)[key] = stored[prefix + key].copy()
    model.steps = config["steps"]
    return model


def raw_state(model):
    return {"config": model.config, "steps_type": type(model.steps).__name__,
            "steps_repr": repr(model.steps),
            "groups": {group: {key: trace.packed(value) for key, value in getattr(model, group).items()}
                       for group in ("params", "m", "v")}}


def dump_state(path, model):
    payload = {prefix + key: value.copy()
               for group, prefix in (("params", "p_"), ("m", "m_"), ("v", "v_"))
               for key, value in getattr(model, group).items()}
    np.savez(path, **payload, steps=np.array(model.steps))
    path.with_suffix(".json").write_bytes(trace.canonical(raw_state(model)))


def objective(case, action, allowed, weights):
    body = {"allowed": trace.packed(allowed), "weights": trace.packed(weights)}
    return {"evidence_id": "optimizer-transition:" + case + ":recorded-class0",
            "loss": trace.LOSS,
            "action_digest": trace.digest(trace.canonical(trace.packed(action))),
            "body_digest": trace.digest(trace.canonical(body))}


def teacher(model, case, history, action, allowed, weights):
    binding = objective(case, action, allowed, weights)
    stream = trace.DiagonalDerivativeTrace(model, trace.identity(model)[0], case, [case + ":row0"])
    for ordinal in range(history.shape[1]):
        stream.advance(case, ordinal, [case + ":row0"], history[:, ordinal])
    running = stream.snapshot()
    ticket = stream.freeze_terminal(binding, action)
    target = {"evidence_id": binding["evidence_id"], "allowed": allowed, "weights": weights}
    return stream, running, ticket, binding, target


def session(model, raw, ticket, binding, history, rate, cap, *, mode="FixedCheckpoint",
            parent_ticket=None, expected_parent=None):
    return ResearchCandidateTransition(
        model, transition_identity(model)[0] if expected_parent is None else expected_parent,
        trace.digest(raw), ticket, binding, learning_rate=rate, gradient_cap=cap,
        provenance={"mode": mode,
                    "history_digest": trace.digest(trace.canonical(trace.packed(history))),
                    "parent_ticket_digest": ticket if parent_ticket is None else parent_ticket})


def output_model(template, record):
    model = copy.deepcopy(template)
    for group, values in record["output"]["groups"].items():
        for key, value in values.items():
            getattr(model, group)[key] = trace.unpacked(value, model.params[key].shape)
    model.steps = record["output"]["steps"]
    return model


def compare_state(left, right, atol, rtol, *, exact=False):
    assert left.steps == right.steps
    worst = 0.0
    for group in ("params", "m", "v"):
        assert list(getattr(left, group)) == list(getattr(right, group))
        for key, value in getattr(left, group).items():
            other = getattr(right, group)[key]
            assert value.dtype == other.dtype and value.shape == other.shape
            if exact:
                assert value.tobytes() == other.tobytes()
            else:
                np.testing.assert_allclose(value, other, atol=atol, rtol=rtol)
            worst = max(worst, float(np.max(np.abs(value - other))))
    return worst

