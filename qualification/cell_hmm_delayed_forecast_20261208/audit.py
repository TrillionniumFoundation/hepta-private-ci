"""Exact source-frame counts, argument visibility, and retained optimizer arrays."""
from contextlib import contextmanager
from pathlib import Path
import sys
import time

import numpy as np

import diag_trace as trace
from hepta_pred1 import models as candidate
from original_pred1 import models as original
import optimizer_transition as transition
from records import canonical, dump_state, packed, sha, write_json

PRIMARY = ("__init__", "initial_state", "_step", "_head", "observe", "predict_from_state",
           "forward", "predict_proba", "_coarsened_loss_and_gradient", "loss_and_grads",
           "fit_step", "_apply_gradients", "save", "load", "parameter_count")


class SourceAudit:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.sources = {str(Path(original.__file__).resolve()): "original",
                        str(Path(candidate.__file__).resolve()): "candidate"}
        self.counts = {prefix + "." + name: {"attempted": 0, "returned": 0, "exceptions": 0}
                       for prefix, cls in (("original", original.Model), ("candidate", candidate.Model))
                       for name in (*PRIMARY, "sigmoid", "softmax")
                       if name in ("sigmoid", "softmax") or hasattr(cls, name)}
        self.all_frames, self.aux, self.active, self.exception_frames = {}, {}, {}, set()
        self.aux_codes = {id(function.__code__): name for name, function in (
            ("trace.identity", trace.identity), ("trace.canonical", trace.canonical),
            ("trace.digest", trace.digest), ("transition.identity", transition.transition_identity))}
        for name in ("__init__", "advance", "snapshot", "freeze_terminal", "teach", "_current", "_ticket_data"):
            self.aux_codes[id(getattr(trace.DiagonalDerivativeTrace, name).__code__)] = "trace.lifecycle." + name
        for name in ("h", "e", "ordinal"):
            self.aux_codes[id(getattr(trace.DiagonalDerivativeTrace, name).fget.__code__)] = "trace.lifecycle." + name
        for name in ("__init__", "stage"):
            self.aux_codes[id(getattr(transition.ResearchCandidateTransition, name).__code__)] = "consumer." + name
        self.context, self.scopes, self.transitions, self.exceptions = None, [], [], []
        self.gradient_count, self.checkpoint_saved_bytes, self.checkpoint_loaded_bytes = 0, 0, 0
        self.gradient_events = []

    def start(self):
        sys.settrace(self.dispatch)

    def stop(self):
        sys.settrace(None)

    def dispatch(self, frame, event, value):
        if event != "call":
            return None
        prefix = self.sources.get(frame.f_code.co_filename)
        auxiliary = self.aux_codes.get(id(frame.f_code))
        if prefix is None and auxiliary is None:
            return None
        frame.f_trace_lines = False
        frame.f_trace_opcodes = False
        self.callback(frame, event, value)
        return self.callback

    def callback(self, frame, event, value):
        prefix = self.sources.get(frame.f_code.co_filename)
        auxiliary = self.aux_codes.get(id(frame.f_code))
        name, key = frame.f_code.co_name, None
        if prefix is not None:
            qualified = frame.f_code.co_qualname
            if qualified == "Model." + name or qualified in ("sigmoid", "softmax"):
                key = prefix + "." + name
            full = prefix + ":" + qualified + ":" + str(frame.f_code.co_firstlineno)
            counter = self.all_frames.setdefault(full, {"attempted": 0, "returned": 0, "exceptions": 0})
        else:
            counter = self.aux.setdefault(auxiliary, {"attempted": 0, "returned": 0, "exceptions": 0,
                                                    "input_bytes": 0, "output_bytes": 0, "inclusive_wall_s": 0.0})
        if event == "call":
            counter["attempted"] += 1
            if key is not None:
                self.counts[key]["attempted"] += 1
            self.active[id(frame)] = {"started": time.perf_counter()}
            if auxiliary == "trace.digest":
                counter["input_bytes"] += len(frame.f_locals["value"])
            if prefix is not None:
                assert self.context is not None, "Unscoped source call"
                if name == "_step" and key is not None:
                    history = self.context["history"]
                    ordinal = self.context["steps_seen"]
                    assert history is not None and ordinal < history.shape[1]
                    np.testing.assert_array_equal(frame.f_locals["x"], history[:, ordinal])
                    self.context["steps_seen"] += 1
                    self.context["state_rows_processed"] += len(history)
                if name == "_coarsened_loss_and_gradient" and key is not None:
                    allowed = self.context["allowed"]
                    assert allowed is not None, "Unreleased target reached source loss"
                    np.testing.assert_array_equal(frame.f_locals["allowed_mask"], allowed)
                    np.testing.assert_array_equal(frame.f_locals["sample_weights"], np.ones(len(allowed)))
                if name == "_head" and key is not None:
                    action = frame.f_locals["action"]
                    assert action.ndim == 2 and action.shape[1] == 1
                    np.testing.assert_array_equal(action, np.zeros_like(action))
                    self.context["head_rows_processed"] += len(action)
                if name in ("fit_step", "_apply_gradients") and key is not None:
                    assert self.context["phase"] == "update"
                inline = key == "original.fit_step"
                helper = key == "candidate._apply_gradients"
                if inline or helper:
                    index = len(self.transitions)
                    model = frame.f_locals["self"]
                    row = {"index": index, "source": key, "scope": self.context["label"],
                           "before": model.steps, "completed": False}
                    dump_state(self.directory / ("transition-" + str(index) + "-before.npz"), model)
                    if helper:
                        np.savez_compressed(self.directory / ("transition-" + str(index) + "-gradients.npz"), **frame.f_locals["grads"])
                    self.transitions.append(row)
                    self.active[id(frame)]["transition"] = row
        elif event == "exception":
            counter["exceptions"] += 1
            if key is not None:
                self.counts[key]["exceptions"] += 1
            self.exception_frames.add(id(frame))
            self.exceptions.append({"function": key or auxiliary or full, "type": value[0].__name__, "message": str(value[1])})
        elif event == "return":
            active = self.active.pop(id(frame))
            normal = id(frame) not in self.exception_frames
            self.exception_frames.discard(id(frame))
            counter["returned"] += int(normal)
            if key is not None:
                self.counts[key]["returned"] += int(normal)
            if auxiliary is not None:
                counter["inclusive_wall_s"] += time.perf_counter() - active["started"]
                if auxiliary == "trace.canonical" and normal:
                    counter["output_bytes"] += len(value)
            if "transition" in active:
                row = active["transition"]
                row.update(after=frame.f_locals["self"].steps, completed=normal and value is not None)
                dump_state(self.directory / ("transition-" + str(row["index"]) + "-after.npz"), frame.f_locals["self"])
            if key == "original.loss_and_grads" and normal:
                filename = "bptt-gradient-" + str(self.gradient_count) + ".npz"
                np.savez_compressed(self.directory / filename, **value[1])
                self.gradient_events.append({"scope": self.context["label"], "file": filename})
                self.gradient_count += 1
            if key is not None and normal and name in ("save", "load"):
                size = Path(frame.f_locals["path"]).stat().st_size
                if name == "save":
                    self.checkpoint_saved_bytes += size
                else:
                    self.checkpoint_loaded_bytes += size
        return self.callback

    @contextmanager
    def scope(self, label, phase, history=None, allowed=None):
        assert self.context is None
        self.context = {"label": label, "phase": phase, "history": history, "allowed": allowed,
                        "steps_seen": 0, "state_rows_processed": 0, "head_rows_processed": 0,
                        "completed": False}
        started = time.perf_counter()
        try:
            yield
            assert self.context["steps_seen"] == (0 if history is None else history.shape[1])
            self.context["completed"] = True
        finally:
            row = {key: value for key, value in self.context.items() if key not in ("history", "allowed")}
            row.update(wall_s=time.perf_counter()-started,
                       history_sha256=None if history is None else sha(canonical(packed(history))),
                       target_sha256=None if allowed is None else sha(canonical(packed(allowed))))
            self.scopes.append(row)
            self.context = None

    def attempts(self):
        return sum(row["attempted"] for row in self.counts.values())

    def finish(self):
        report = {"source_calls": self.counts, "all_source_python_frames": self.all_frames,
                  "auxiliary_calls": self.aux, "source_exceptions": self.exceptions,
                  "scopes": self.scopes, "physical_transitions": self.transitions,
                  "source_bptt_gradient_arrays": self.gradient_count,
                  "source_bptt_gradient_events": self.gradient_events,
                  "checkpoint_saved_payload_bytes": self.checkpoint_saved_bytes,
                  "checkpoint_loaded_payload_bytes": self.checkpoint_loaded_bytes,
                  "source_hash_payload_bytes": self.aux.get("trace.identity", {}).get("attempted", 0) * Path(candidate.__file__).stat().st_size,
                  "scope": "Payload/hash bytes, not OS disk I/O; auxiliary durations are inclusive and must not be summed. All source Python frames counted, primary operator expectations separate."}
        write_json(self.directory / "audit.json", report)
        return report
