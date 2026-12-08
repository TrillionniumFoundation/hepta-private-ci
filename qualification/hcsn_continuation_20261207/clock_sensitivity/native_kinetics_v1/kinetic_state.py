"""Three-axis complete-state carry under one fixed kinetic epoch; research only."""
import json
import time

import numpy as np

from kinetic_clock import Backend, KineticClock, PERIOD_NS, static_stamp
from kinetic_step import CreditAxis, step as numerical_step
from kinetic_state_values import bits_equal, digest, observe, records, slow_step, validate
from positive_taylor import admission as original_rate_admission

SCHEMA = "hepta.complete-native-kinetic-state.v1"
AXES = tuple(CreditAxis)


def empty_state_cost():
    # Owner-level explicit instrumentation, not every NumPy allocation/check.
    # All nested kernel work remains included in whole step/CPU timers.
    return {name: 0 for name in ("construct_seconds", "construct_cpu_seconds", "step_attempts",
        "completed_steps", "kernel_attempts", "kernel_returns", "kernel_seconds", "kernel_cpu_seconds",
        "probability_transition_stage_bound", "probability_completed_kernel_stages", "ordinary_proposal_stage_bound", "step_seconds", "step_cpu_seconds",
        "admission_calls", "array_hash_bytes", "finite_positions", "read_attempts", "read_returns",
        "read_seconds", "read_cpu_seconds", "readout_matmuls", "copied_bytes", "export_bytes", "failures",
        "advance_attempts", "advance_seconds", "advance_cpu_seconds")}


class KineticState:
    @classmethod
    def from_cut(cls, cut, context_id, theta, capture, load_cost, cost):
        began, cpu = time.perf_counter(), time.process_time()
        try:
            original = cut.context(context_id, capture, load_cost)
            payloads = cut.original_payloads(load_cost)
            prefix = cut.event_prefix(capture, load_cost)
            self = cls()
            self._origin_meta = json.loads(json.dumps(original.meta))
            self._origin = {name: value.copy() for name, value in original.a.items()}
            cost["copied_bytes"] += sum(value.nbytes for value in self._origin.values())
            self._origin_documents = {name: payloads[name] for name in ("ANCHOR.json", "capsule/CONTRACT.json", "capsule/MANIFEST.json")}
            self._backend = Backend.TANH if original.backend == "tanh" else Backend(original.backend)
            self._a, self._model, self._params = original.a, original.model, original.params
            self._tracks = tuple(original.meta["tracks"])
            self._factor, self._tick = original.meta["input_factor"], original.tick
            self._step_ns = PERIOD_NS // self._factor
            self._clock = KineticClock.create(self._backend, self._model, self._step_ns, theta, original_rate_admission)
            self._clock_record = self._clock.record()
            for name, value in self._clock.arrays.items():
                self._a["kinetic.clock." + name] = value
            for track in self._tracks:
                old = self._a["eligibility." + track]
                self._a["eligibility." + track] = np.concatenate((old, np.zeros((1, *old.shape[1:]))), axis=0)
                if not bits_equal(self._a["eligibility." + track][:2], self._origin["eligibility." + track]):
                    raise ArithmeticError("old recurrent eligibility was not carried exactly")
            self._direction_zero = np.zeros_like(self._params["recurrent"])
            self._direction_zero.setflags(write=False)
            self._a["kinetic.direction_zero"] = self._direction_zero
            self._history = prefix
            self._history_digest = digest(records({"history": prefix}, cost))
            self._meta = {"schema": SCHEMA, "original_context": self._origin_meta,
                "backend": self._backend.value, "clock": self._clock_record,
                "credit_axes": [axis.value for axis in AXES], "cut_tick": self._tick,
                "cut_physical_time_ns": self._tick * self._step_ns,
                "cut_input_prefix": records({"prefix": prefix}, cost)["prefix"],
                "new_axis_initialization": "zero derivative conditional on this complete carried cut",
                "readout_schema": "full-aligned-226-plus-original-legacy26.v1",
                "authority": "UNANCHORED", "native_adoption": False}
            self._metadata_digest = digest(self._meta)
            self._shapes = {name: (value.dtype.str, value.shape) for name, value in self._a.items()}
            cost["array_hash_bytes"] += sum(value.nbytes for name, value in self._a.items() if not name.startswith(("fast.", "eligibility.", "slow.")))
            self._static = static_stamp(self._meta, self._a)
            self._failed = None
            for name, value in self._origin.items():
                if name.startswith(("fast.", "slow.")) and not bits_equal(self._a[name], value):
                    raise ArithmeticError("fast/slow/refractory carry changed the cut")
                value.setflags(write=False)
            self._admit(cost)
            capture.update({"kinetic_cut__" + name: value for name, value in self._a.items()})
            return self
        finally:
            cost["construct_seconds"] += time.perf_counter() - began
            cost["construct_cpu_seconds"] += time.process_time() - cpu

    @property
    def tick(self):
        return self._tick

    def _admit(self, cost):
        cost["admission_calls"] += 1
        if self._failed is not None:
            raise RuntimeError("failed kinetic context cannot resume: " + self._failed)
        if digest(self._meta) != self._metadata_digest or self._clock.record() != self._clock_record:
            raise ValueError("kinetic coordinates, axis or clock record changed")
        if (self._backend.value != self._meta["backend"] or self._clock.backend is not self._backend
                or self._clock.step_ns != self._step_ns or self._factor != self._origin_meta["input_factor"]
                or self._tracks != tuple(self._origin_meta["tracks"]) or self._step_ns * self._factor != PERIOD_NS):
            raise ValueError("actual backend/tracks/physical clock differs from the stamp")
        if set(self._clock.arrays) != set(self._clock_record["clock_arrays"]):
            raise ValueError("clock array dictionary was rebound")
        for name, value in self._clock.arrays.items():
            if value is not self._a["kinetic.clock." + name]:
                raise ValueError("clock no longer uses the stamped array")
        if (self._model.dt != self._step_ns / 1_000_000_000 or self._model.dtype != np.dtype(np.float64)
                or self._model.t is not np.float64 or self._model.state_size != self._origin_meta["state_size"]
                or self._model.delay != 2 * self._factor
                or self._model.arm != ("hcsn" if self._backend is Backend.HCSN else "tanh")):
            raise ValueError("actual model clock or precision changed")
        if self._direction_zero is not self._a["kinetic.direction_zero"]:
            raise ValueError("conditional parameter direction was rebound")
        for name in ("features", "gain", "threshold"):
            if "model." + name in self._a and getattr(self._model, name) is not self._a["model." + name]:
                raise ValueError("model no longer uses stamped geometry")
        if set(self._model.geo) != {name[4:] for name in self._a if name.startswith("geo.")}:
            raise ValueError("actual geometry roster changed")
        if any(value is not self._a["geo." + name] for name, value in self._model.geo.items()):
            raise ValueError("model geometry array was rebound")
        if set(self._params) != {"input", "bias", "recurrent"} or any(value is not self._a["params." + name] for name, value in self._params.items()):
            raise ValueError("kernel parameters no longer use stamped arrays")
        cost["array_hash_bytes"] += sum(value.nbytes for name, value in self._a.items() if not name.startswith(("fast.", "eligibility.", "slow.")))
        if static_stamp(self._meta, self._a) != self._static:
            raise ArithmeticError("full static parameter/clock bytes changed")
        validate(self._a, self._shapes, self._backend, self._tracks, cost)
        if type(self._tick) is not int or self._tick < self._meta["cut_tick"] or self._tick > (2**63 - 1) // self._step_ns:
            raise ValueError("checked physical tick extent")
        if self._history.shape != (4, (self._tick + self._factor - 1) // self._factor, 5):
            raise ValueError("complete consumed physical input extent")
        if digest(records({"history": self._history}, cost)) != self._history_digest:
            raise ValueError("consumed input prefix changed")

    def step(self, raw, capture, cost):
        began, cpu = time.perf_counter(), time.process_time()
        cost["step_attempts"] += 1
        try:
            self._admit(cost)
            capture.update({"before_step__" + name: value for name, value in self._a.items()})
            if not isinstance(raw, np.ndarray) or raw.dtype != np.float64 or raw.shape != (4, 5):
                raise ValueError("exact public input dtype/shape required")
            cost["finite_positions"] += raw.size
            if not np.isfinite(raw).all() or np.any(raw[:, 4] != 0):
                raise ValueError("exact finite public input and read-only query channel required")
            frame = self._tick // self._factor
            if frame < self._history.shape[1]:
                if not bits_equal(raw, self._history[:, frame]):
                    raise ValueError("fine substep changed a previously consumed physical frame")
                history = self._history
            elif frame == self._history.shape[1]:
                history = np.concatenate((self._history, raw[:, None, :]), axis=1)
                cost["copied_bytes"] += history.nbytes
            else:
                raise ValueError("input history contains a gap")
            capture["proposed_input_history"] = history
            pending = dict(self._a)
            for track in self._tracks:
                x = raw.copy()
                if track == "matched":
                    x[:, [0, 2]] = 0.0
                x[:, 0] *= x[:, 1]
                x[:, 2] *= x[:, 3]
                if self._backend is Backend.LINEAR:
                    x[:, [1, 3]] = 0.0
                state, credit = self._a["fast." + track], self._a["eligibility." + track]
                updated, forward = [], None
                for number, axis in enumerate(AXES):
                    direction = self._a["params.basis"][number] if number < 2 else self._direction_zero
                    start, start_cpu = time.perf_counter(), time.process_time()
                    cost["kernel_attempts"] += 1
                    if self._backend is Backend.HCSN:
                        cost["probability_transition_stage_bound"] += self._clock.half_substeps + 3 * self._clock.full_substeps
                    else:
                        cost["ordinary_proposal_stage_bound"] += 2
                    try:
                        value, tangent = numerical_step(self._model, self._params, x, state, credit[number], direction, self._clock, axis)
                        cost["kernel_returns"] += 1
                        capture["returned__" + track + "__" + axis.value + "__state"] = value
                        capture["returned__" + track + "__" + axis.value + "__eligibility"] = tangent
                    finally:
                        cost["kernel_seconds"] += time.perf_counter() - start
                        cost["kernel_cpu_seconds"] += time.process_time() - start_cpu
                    if self._backend is Backend.HCSN:
                        cost["probability_completed_kernel_stages"] += self._clock.half_substeps + 3 * self._clock.full_substeps
                    if forward is not None and not bits_equal(value, forward):
                        raise ArithmeticError("credit axis changed the actual forward state")
                    forward = value
                    updated.append(tangent)
                pending["fast." + track], pending["eligibility." + track] = forward, np.asarray(updated)
            pending.update(slow_step(self._a, raw, self._model.dt))
            capture.update({"candidate_step__" + name: value for name, value in pending.items()})
            validate(pending, self._shapes, self._backend, self._tracks, cost)
            self._a, self._history = pending, history
            self._tick += 1
            self._history_digest = digest(records({"history": history}, cost))
            self._admit(cost)
            cost["completed_steps"] += 1
        except BaseException as error:
            self._failed = type(error).__name__ + ": " + str(error)
            cost["failures"] += 1
            raise
        finally:
            cost["step_seconds"] += time.perf_counter() - began
            cost["step_cpu_seconds"] += time.process_time() - cpu

    def advance(self, raw, end_tick, capture, cost):
        began, cpu = time.perf_counter(), time.process_time()
        cost["advance_attempts"] += 1
        try:
            self._admit(cost)
            if (not isinstance(raw, np.ndarray) or raw.dtype != np.float64 or raw.ndim != 3
                    or raw.shape[0] != 4 or raw.shape[2] != 5 or raw.shape[1] > 104
                    or type(end_tick) is not int or end_tick < self._tick or end_tick > raw.shape[1] * self._factor):
                raise ValueError("declared finite TRAIN request clock/extent")
            cost["finite_positions"] += raw.size
            if not np.isfinite(raw).all():
                raise ValueError("nonfinite complete input request")
            used = self._history.shape[1]
            if not bits_equal(raw[:, :used], self._history):
                raise ValueError("continuation must preserve the complete consumed prefix")
            while self._tick < end_tick:
                self.step(raw[:, self._tick // self._factor], capture, cost)
            return self.read(capture, cost)
        except BaseException as error:
            if self._failed is None:
                cost["failures"] += 1
            self._failed = type(error).__name__ + ": " + str(error)
            raise
        finally:
            cost["advance_seconds"] += time.perf_counter() - began
            cost["advance_cpu_seconds"] += time.process_time() - cpu

    def read(self, capture, cost):
        began, cpu = time.perf_counter(), time.process_time()
        cost["read_attempts"] += 1
        try:
            self._admit(cost)
            before = records(self._a, cost)
            result = observe(self._a, self._model, self._backend, self._tracks, self._factor, self._tick, self._step_ns, cost)
            capture.update({"read_return__" + name: value for name, value in result.items()})
            cost["read_returns"] += 1
            for value in result.values():
                cost["finite_positions"] += value.size
                if not np.isfinite(value).all():
                    raise ArithmeticError("read returned nonfinite output")
            if records(self._a, cost) != before:
                raise ArithmeticError("read changed complete state")
            self._admit(cost)
            return result
        except BaseException as error:
            self._failed = type(error).__name__ + ": " + str(error)
            cost["failures"] += 1
            raise
        finally:
            cost["read_seconds"] += time.perf_counter() - began
            cost["read_cpu_seconds"] += time.process_time() - cpu

    def snapshot(self, cost, allow_failed=False):
        if not allow_failed:
            self._admit(cost)
        observed_origin = records(self._origin, cost)
        if not allow_failed and observed_origin != self._origin_meta["arrays"]:
            raise ValueError("complete original cut bytes were rebound")
        arrays = {"origin." + name: value.copy() for name, value in self._origin.items()}
        arrays.update({"current." + name: value.copy() for name, value in self._a.items()})
        arrays["input.history"] = self._history.copy()
        cost["export_bytes"] += sum(value.nbytes for value in arrays.values())
        metadata = {"state_contract": self._meta, "tick": self._tick, "static_stamp": self._static,
            "history_digest": self._history_digest, "failed": self._failed,
            "observed_origin_records": observed_origin,
            "qualifying_complete_state": self._failed is None and not allow_failed,
            "native_authority": "UNANCHORED", "original_documents": dict(self._origin_documents)}
        return metadata, arrays
