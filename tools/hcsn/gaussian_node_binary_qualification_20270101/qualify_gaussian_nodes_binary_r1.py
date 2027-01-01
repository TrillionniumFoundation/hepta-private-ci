"""One frozen numerical comparison; no training, resampling, native or owner use.

This file is authored for review. Running it imports and executes both declared
F64 algorithms. The caller must freeze the complete execution envelope first.
"""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile

SCHEMA = "hepta.gaussian-node-filter.fixed-panel-binary-trace-qualification.r1"
HORIZON = 64
SHAPES = ((1, 1, 1, 1), (2, 1, 1, 3), (2, 2, 2, 2))
PATTERNS = (("constant", 0), ("constant", 1),
            ("alternating", 0), ("alternating", 1))
CHECKPOINTS = (1, 2, 7, 8, 16, 32, 64)
SUMMARY_FIELDS = ("posterior_plus", "posterior_p_mean", "posterior_h_mean",
                  "covariance_p_sign", "covariance_h_sign", "covariance_p_h")
SCALAR_FIELDS = SUMMARY_FIELDS + ("evidence", "step_evidence", "step_forecast_plus")
ABS_TOLERANCE = Fraction(2, 10**12)
EVIDENCE_REL_TOLERANCE = Fraction(2, 10**11)
RAW_TRACE_LIMIT = 128 * 1024**2
BINARY_TRACE_LIMIT = 26 * 1024**2
STATIC_BINARY_BOUND = 25496920
SIDECAR_LIMIT = 4 * 1024**2
ARCHIVE_LIMIT = 30 * 1024**2
WALL_TRIGGER_SECONDS = 240
CPU_SOFT_SECONDS = 180
CPU_HARD_SECONDS = 190
ADDRESS_SPACE_BYTES = 1024**3
INPUTS = {
    "trace_binary_codec.py": (8462, "8f58101ec2a0c3fc6bc1a4e46865e95207805d073b8a7e1107d3ee62d21ae783"),
    "trace_json_bridge.py": (5175, "61656f16a7d59af3922170474b3461598ca88b53228eba28e71f40e141a37639"),
    "gaussian_node_filter.py": (8586, "ee08c2a7604660a0cb55d7a1e54ef82661ecb57fc611ca877fd41670384adc94"),
    "direct_complement_count.py": (8536, "64945fb20917eb5d0002d26be492daa289032bd854ee0621c93f17d1f2434d99"),
    "REFERENCE_WITH_NEXT_R0.json": (58786, "9d68781969a58884231144b39c67c9086c728283ba02c16c0a8c4c89e0366e3e"),
    "RULE_h13_lower_n33.json": (920701, "d5406372beef07c409e8a812022ea1a86576eb9bc33514f8dfc04e9856dc6b84"),
    "RULE_p21_upper_n33.json": (900163, "c700ae71af7494640e8e9f1d7c6169bdb28c53a1fcaab4f1d8aa4be62d749e37"),
    "RULE_symmetric22_lower_n33.json": (896585, "93fe40f7b2a12b3fce59cb38a3216e91ac5bbfc38012cc9a07c920f3270ccfa9"),
    "RULE_symmetric22_upper_n33.json": (899751, "ef7e470140940fdf76528cfa003a4609c7712d7b6c3d84c87cd54c41928fd52c"),
    "RULE_uniform_lower_n33.json": (848561, "961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1"),
    "RULE_uniform_upper_n33.json": (852046, "b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1"),
}
RULE_PAIRS = {
    (1, 1, 1, 1): ("RULE_uniform_upper_n33.json", "RULE_uniform_lower_n33.json"),
    (2, 1, 1, 3): ("RULE_p21_upper_n33.json", "RULE_h13_lower_n33.json"),
    (2, 2, 2, 2): ("RULE_symmetric22_upper_n33.json", "RULE_symmetric22_lower_n33.json"),
}


class BudgetExceeded(BaseException):
    pass


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def fraction_pair(value):
    return [str(value.numerator), str(value.denominator)]


def state_wire(state):
    return {"model_id": state.model_id, "cursor": state.cursor,
            "masses_hex": [x.hex() for x in state.masses]}


def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()


class CappedFile:
    def __init__(self, path, limit, guard):
        self.file = path.open("xb")
        self.limit = limit
        self.guard = guard
        self.name = str(path)

    def write(self, data):
        self.guard()
        if self.file.tell() + len(data) > self.limit:
            raise BudgetExceeded("artifact byte limit")
        return self.file.write(data)

    def tell(self):
        return self.file.tell()

    def seek(self, offset, whence=0):
        return self.file.seek(offset, whence)

    def seekable(self):
        return True

    def flush(self):
        self.file.flush()

    def close(self):
        if not self.file.closed:
            self.file.flush()
            os.fsync(self.file.fileno())
            self.file.close()


class Qualification:
    def __init__(self, source, output):
        self.started = time.monotonic()
        self.cpu_started = time.process_time()
        self.deadline = self.started + WALL_TRIGGER_SECONDS
        self.source = source
        self.output = output
        self.owned_output = False
        self.trace = None
        self.trace_file = None
        self.codec = None
        self.trace_bridge = None
        self.raw_trace_bytes = 0
        self.raw_trace_digest = hashlib.sha256()
        self.sidecar_bytes = 0
        self.state_records = 0
        self.state_slots = {"gaussian": 0, "direct_complement": 0}
        self.comparisons = []
        self.rejections = []
        self.flows = []
        self.model_identities = []
        self.timings = {name: {"wall_ns": 0, "cpu_ns": 0, "calls": 0}
                        for name in ("construction", "initialization", "forward",
                                     "summary", "forecast", "serialization", "rejections")}
        self.completed_steps = {"gaussian": 0, "direct_complement": 0}
        self.completed_forecasts = 0
        self.completed_constructors = 0
        self.module_imports = 0
        self.codec_imports = 0
        self.rejection_attempts = 0
        self.input_bytes = {}

    def guard(self):
        if time.monotonic() > self.deadline:
            raise BudgetExceeded("numerical qualification wall trigger")

    def timed(self, category, function):
        self.guard()
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            return function()
        finally:
            row = self.timings[category]
            row["wall_ns"] += time.perf_counter_ns() - wall
            row["cpu_ns"] += time.process_time_ns() - cpu
            row["calls"] += 1

    def save(self, name, value):
        self.guard()
        data = encoded(value)
        require(self.sidecar_bytes + len(data) <= SIDECAR_LIMIT, "sidecar byte cap")
        with (self.output / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        self.sidecar_bytes += len(data)
        self.guard()
        return {"path": name, "bytes": len(data), "sha256": digest_bytes(data)}

    def check_inputs(self, retain=False):
        rows = []
        for name, (size, expected) in INPUTS.items():
            self.guard()
            path = self.source / name
            require(path.is_file() and not path.is_symlink(), "ordinary frozen input required: " + name)
            with path.open("rb") as stream:
                data = stream.read(size + 1)
            require(len(data) == size and digest_bytes(data) == expected,
                    "frozen input identity differs: " + name)
            if retain:
                self.input_bytes[name] = data
            rows.append({"path": name, "bytes": size, "sha256": expected})
        return rows

    def import_module(self, name, path, *, algorithm=True):
        require(name not in sys.modules, "qualification module name already in use")
        spec = importlib.util.spec_from_file_location(name, path)
        require(spec is not None and spec.loader is not None, "source loader missing")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        if algorithm:
            self.module_imports += 1
        else:
            self.codec_imports += 1
        spec.loader.exec_module(module)
        return module

    def record_state(self, algorithm, flow, state, step_data):
        def write():
            masses = state.masses
            expected = 2178 if algorithm == "gaussian" else (
                2 if state.cursor == 0 else 2 * state.cursor * (state.cursor + 1))
            require(len(masses) == expected, "returned state shape differs")
            require(all(type(x) is float and math.isfinite(x) and 0 <= x <= 1
                        for x in masses), "returned state slot domain differs")
            header = {"algorithm": algorithm, "flow": flow, "cursor": state.cursor,
                      "model_id": state.model_id, "state_entries": len(masses),
                      "mass_sum_hex": math.fsum(masses).hex(), "step": step_data}
            require(len(encoded(header)) <= 2016, "state record header cap with slot-key reserve")
            wire = dict(header, masses_hex=[x.hex() for x in masses])
            data = encoded(wire)
            require(len(data) <= 2048 + 26 * len(masses), "static state-record byte bound")
            require(self.raw_trace_bytes + len(data) <= RAW_TRACE_LIMIT, "raw state trace cap")
            self.trace.append(self.trace_bridge.frame_from_original_json(data, self.state_records))
            self.raw_trace_digest.update(data)
            self.raw_trace_bytes += len(data)
            self.state_records += 1
            self.state_slots[algorithm] += len(masses)
        self.timed("serialization", write)

    def compare(self, algorithm, flow, cursor, field, actual, exact):
        require(type(actual) is float and math.isfinite(actual), "nonfinite comparison value")
        value = Fraction.from_float(actual)
        error = abs(value - exact)
        relative = error / abs(exact) if exact else None
        limit = (abs(exact) * EVIDENCE_REL_TOLERANCE if field == "evidence"
                 else ABS_TOLERANCE)
        self.comparisons.append({"algorithm": algorithm, "flow": flow, "cursor": cursor,
                                 "field": field, "actual_hex": actual.hex(),
                                 "exact": fraction_pair(exact), "absolute_error": fraction_pair(error),
                                 "relative_error": None if relative is None else fraction_pair(relative),
                                 "limit": fraction_pair(limit), "accepted": error <= limit,
                                 "gate": "relative" if field == "evidence" else "absolute"})

    def measured(self, category, function):
        self.guard()
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            value = function()
        finally:
            interval = {"wall_ns": time.perf_counter_ns() - wall,
                        "cpu_ns": time.process_time_ns() - cpu}
            total = self.timings[category]
            total["wall_ns"] += interval["wall_ns"]
            total["cpu_ns"] += interval["cpu_ns"]
            total["calls"] += 1
        return value, interval

    def reference(self):
        record = json.loads(self.input_bytes["REFERENCE_WITH_NEXT_R0.json"])
        require(record["schema"] == "hepta.gaussian-node.saved-exact-reference-with-next.r0",
                "saved reference schema differs")
        require(record["original_gzip_sha256"] ==
                "18831bbf9e424d970d756c3d20cc3fdb6ccba138746d85bf8e3f72e3f9d3ab7d"
                and record["original_gzip_bytes"] == 5865351
                and record["original_records"] == 140, "original saved reference differs")
        require(record["candidate_calls"] == 0 and record["candidate_imports"] == 0
                and record["new_observation_streams"] == 0, "reference provenance differs")
        require(tuple(map(tuple, record["selected_shapes"])) == SHAPES
                and len(record["rows"]) == 84 and len(record["next_after_64"]) == 12,
                "frozen reference panel differs")
        rows, future = {}, {}
        for row in record["rows"]:
            key = tuple(row["shapes"]), row["pattern"], row["first"], row["cursor"]
            require(key not in rows and set(row["exact_scalars"]) == set(SCALAR_FIELDS),
                    "duplicate or incomplete exact snapshot")
            rows[key] = {name: Fraction(int(pair[0]), int(pair[1]))
                         for name, pair in row["exact_scalars"].items()}
        expected = {(shape, pattern, first, t) for shape in SHAPES
                    for pattern, first in PATTERNS for t in CHECKPOINTS}
        require(set(rows) == expected, "exact checkpoint identity set differs")
        for row in record["next_after_64"]:
            key = tuple(row["shapes"]), row["pattern"], row["first"]
            require(key not in future and row["cursor"] == 64,
                    "duplicate or wrong next-forecast snapshot")
            pair = row["next_forecast_plus"]
            future[key] = Fraction(int(pair[0]), int(pair[1]))
        require(set(future) == {(shape, pattern, first) for shape in SHAPES
                               for pattern, first in PATTERNS}, "next-forecast identity set differs")
        return rows, future

    def reject(self, name, function, state=None):
        self.guard()
        self.rejection_attempts += 1
        before = None if state is None else digest_bytes(encoded(state_wire(state)))
        error = None
        accepted = False
        try:
            self.timed("rejections", function)
        except ValueError as failure:
            accepted = True
            error = {"type": type(failure).__name__, "message": str(failure)}
        except Exception as failure:
            error = {"type": type(failure).__name__, "message": str(failure)}
        after = None if state is None else digest_bytes(encoded(state_wire(state)))
        self.rejections.append({"name": name, "required_exception": "ValueError",
                                "observed": error, "original_state_before_sha256": before,
                                "original_state_after_sha256": after,
                                "original_state_unchanged": before == after,
                                "accepted": accepted and before == after})

    def create_models(self, gaussian, direct):
        result = {}
        for index, shapes in enumerate(SHAPES):
            p_name, h_name = RULE_PAIRS[shapes]
            p_raw, h_raw = self.input_bytes[p_name], self.input_bytes[h_name]
            constructors = {
                "gaussian": lambda: gaussian.GaussianNodeBayes(p_raw, h_raw, horizon=64),
                "direct_complement": lambda: direct.ContinuousCountBayes(
                    horizon=64, p_alpha=shapes[0], p_beta=shapes[1],
                    h_alpha=shapes[2], h_beta=shapes[3]),
            }
            models = {}
            order = ("gaussian", "direct_complement") if index % 2 == 0 else (
                "direct_complement", "gaussian")
            for role in order:
                model, timing = self.measured("construction", constructors[role])
                self.completed_constructors += 1
                models[role] = model
                row = {"algorithm": role, "shapes": list(shapes),
                       "model_id": model.identity, "config": model.config,
                       "construction": timing}
                if role == "gaussian":
                    require(model.shapes == shapes and model.grid_size == 1089,
                            "Gaussian prior or grid differs")
                    row["literal_joint_weight_sum_f64_hex"] = model.literal_joint_weight_sum_f64.hex()
                self.model_identities.append(row)
            result[shapes] = models
        return result

    def run_flow(self, flow_index, shapes, pattern, first, models, exact, future):
        flow = {"index": flow_index, "shapes": list(shapes), "pattern": pattern, "first": first}
        states, evidence = {}, {"gaussian": 1.0, "direct_complement": 1.0}
        for role in ("gaussian", "direct_complement"):
            states[role], timing = self.measured("initialization", models[role].initial)
            require(states[role].cursor == 0, "initial cursor differs")
            self.record_state(role, flow, states[role], {"initialization": timing})
        counters = {role: 0 for role in states}
        flow_timing = {role: {"forward_wall_ns": 0, "forward_cpu_ns": 0,
                             "summary_wall_ns": 0, "summary_cpu_ns": 0} for role in states}
        for t in range(1, HORIZON + 1):
            self.guard()
            bit = first if pattern == "constant" else first ^ ((t - 1) % 2)
            observation = 1 if bit else -1
            order = ("gaussian", "direct_complement") if (flow_index + t) % 2 == 0 else (
                "direct_complement", "gaussian")
            pending = {}
            for role in order:
                previous = states[role]
                before = (previous.model_id, previous.cursor, previous.masses)
                step, timing = self.measured("forward", lambda: models[role].step(observation, previous))
                self.completed_steps[role] += 1
                require(before == (previous.model_id, previous.cursor, previous.masses),
                        "forward call mutated its input state")
                require(step.state.cursor == t and step.state.model_id == models[role].identity,
                        "returned cursor or model differs")
                states[role] = step.state
                evidence[role] *= step.evidence
                require(math.isfinite(evidence[role]) and 0 < evidence[role] <= 1,
                        "cumulative evidence is not a positive finite F64")
                work_count = (step.transition_contributions if role == "gaussian"
                              else step.evaluated_branches)
                counters[role] += work_count
                flow_timing[role]["forward_wall_ns"] += timing["wall_ns"]
                flow_timing[role]["forward_cpu_ns"] += timing["cpu_ns"]
                pending[role] = (step, timing, work_count)
            serial_rows = {}
            for role in order:
                step, forward_timing, work_count = pending[role]
                summary, timing = self.measured("summary", lambda: models[role].summary(states[role]))
                require(summary["cursor"] == t
                        and summary["state_entries"] == len(states[role].masses)
                        and summary["owner_origin_authenticated"] is False
                        and summary["physical_deadline_authenticated"] is False,
                        "summary cursor/shape/authority semantics differ")
                flow_timing[role]["summary_wall_ns"] += timing["wall_ns"]
                flow_timing[role]["summary_cpu_ns"] += timing["cpu_ns"]
                scalars = {name: summary[name] for name in SUMMARY_FIELDS}
                scalars.update(evidence=evidence[role], step_evidence=step.evidence,
                               step_forecast_plus=step.forecast_plus)
                if t in CHECKPOINTS:
                    for name in SCALAR_FIELDS:
                        self.compare(role, flow, t, name, scalars[name],
                                     exact[(shapes, pattern, first, t)][name])
                serial_rows[role] = {"observation": observation, "forward_order": list(order),
                                     "scalars_hex": {name: scalars[name].hex() for name in SCALAR_FIELDS},
                                     "forward": forward_timing, "summary": timing,
                                     "returned_work_counter": work_count,
                                     "work_counter_kind": "transition_contributions" if role == "gaussian"
                                     else "evaluated_branches"}
            for role in order:
                self.record_state(role, flow, states[role], serial_rows[role])
        forecast_before = (states["gaussian"].model_id, states["gaussian"].cursor,
                           states["gaussian"].masses)
        forecast, timing = self.measured("forecast", lambda: models["gaussian"].forecast_plus(states["gaussian"]))
        self.completed_forecasts += 1
        require(forecast_before == (states["gaussian"].model_id, states["gaussian"].cursor,
                                    states["gaussian"].masses), "forecast changed its input state")
        self.compare("gaussian", flow, 64, "next_forecast_plus", forecast,
                     future[(shapes, pattern, first)])
        for role in ("gaussian", "direct_complement"):
            self.reject("exhausted_" + str(flow_index) + "_" + role,
                        lambda: models[role].step(1, states[role]), states[role])
        self.flows.append({"flow": flow, "steps_per_algorithm": 64,
                           "counter_totals": counters, "timings": flow_timing,
                           "next_forecast_plus_hex": forecast.hex(), "next_forecast_timing": timing,
                           "next_forecast_did_not_append_observation": True,
                           "cumulative_evidence_hex": {role: value.hex() for role, value in evidence.items()}})

    def boundary_rejections(self, gaussian, direct, model_sets):
        models = model_sets[SHAPES[0]]
        foreign = model_sets[SHAPES[1]]
        initial = {role: self.timed("initialization", model.initial)
                   for role, model in models.items()}
        for role in ("gaussian", "direct_complement"):
            state = initial[role]
            for label, value in (("zero", 0), ("bool", True), ("float", 1.0), ("outside", 2)):
                self.reject(role + "_observation_" + label,
                            lambda: models[role].step(value, state), state)
            wrong = self.timed("initialization", foreign[role].initial)
            self.reject(role + "_foreign_model", lambda: models[role].step(1, wrong), wrong)
            module = gaussian if role == "gaussian" else direct
            invalid_nan = module.State(state.model_id, 0, (float("nan"),) + state.masses[1:])
            self.reject(role + "_nan_step", lambda: models[role].step(1, invalid_nan), invalid_nan)
            invalid_inf = module.State(state.model_id, 0, (float("inf"),) + state.masses[1:])
            self.reject(role + "_infinite_summary", lambda: models[role].summary(invalid_inf), invalid_inf)
        state = initial["gaussian"]
        invalid_negative_inf = gaussian.State(state.model_id, 0, (float("-inf"),) + state.masses[1:])
        self.reject("gaussian_negative_infinite_forecast",
                    lambda: models["gaussian"].forecast_plus(invalid_negative_inf), invalid_negative_inf)
        p_name, h_name = RULE_PAIRS[SHAPES[0]]
        p_raw, h_raw = self.input_bytes[p_name], self.input_bytes[h_name]
        for label, horizon in (("zero", 0), ("above64", 65), ("bool", True)):
            self.reject("gaussian_horizon_" + label,
                        lambda: gaussian.GaussianNodeBayes(p_raw, h_raw, horizon=horizon))
            self.reject("direct_complement_horizon_" + label,
                        lambda: direct.ContinuousCountBayes(horizon=horizon))
        for label, invalid_p in (("mutable", bytearray(p_raw)),
                                 ("changed_byte", bytes([p_raw[0] ^ 1]) + p_raw[1:]),
                                 ("wrong_axis", h_raw)):
            self.reject("gaussian_rule_" + label,
                        lambda: gaussian.GaussianNodeBayes(invalid_p, h_raw, horizon=64))
        require(len(self.rejections) == 48, "frozen rejection case count differs")
        require(len({row["name"] for row in self.rejections}) == 48,
                "rejection identity duplicated")

    def close_trace(self):
        if self.trace is not None:
            self.trace.finish()
            self.trace = None
        if self.trace_file is not None:
            self.trace_file.close()
            self.trace_file = None
        self.guard()
        path = self.output / "STATES.f64b"
        require(path.stat().st_size <= BINARY_TRACE_LIMIT, "saved binary trace cap")
        stored = path.read_bytes()
        total = 0
        digest = hashlib.sha256()
        records = 0
        slots = {"gaussian": 0, "direct_complement": 0}
        for ordinal, frame in enumerate(self.codec.iter_trace(stored)):
            self.guard()
            original_json = self.trace_bridge.original_json_from_frame(frame, ordinal)
            total += len(original_json)
            require(total <= RAW_TRACE_LIMIT, "reconstructed original JSON trace cap")
            digest.update(original_json)
            records += 1
            algorithm = "direct_complement" if frame.sparse else "gaussian"
            slots[algorithm] += len(frame.words)
        require(total == self.raw_trace_bytes
                and digest.hexdigest() == self.raw_trace_digest.hexdigest(),
                "complete saved trace differs from serialized original states")
        require(records == self.state_records == 1560 and slots == self.state_slots,
                "complete binary frame and original slot totals")
        require(len(stored) <= STATIC_BINARY_BOUND < BINARY_TRACE_LIMIT,
                "proved fixed-panel binary bound")
        return {"path": path.name, "bytes": len(stored), "sha256": digest_bytes(stored),
                "reconstructed_jsonl_bytes": total, "reconstructed_jsonl_sha256": digest.hexdigest(),
                "complete_binary_footer_and_original_stream_readback": True,
                "all_original_value_bits_preserved": True,
                "static_binary_bound_bytes": STATIC_BINARY_BOUND,
                "state_records": self.state_records, "slots_by_algorithm": self.state_slots}

    def make_archive(self):
        self.guard()
        names = ("RUN_INTENT.json", "SOURCE_GUARDS.json", "STATES.f64b",
                 "COMPARISONS.json", "REJECTIONS.json", "RUN_SUMMARY.json", "NUMERICAL_RESULT.json")
        members = []
        for name in names:
            self.guard()
            data = (self.output / name).read_bytes()
            members.append({"path": name, "bytes": len(data), "sha256": digest_bytes(data)})
        self.save("ARCHIVE_MANIFEST.json", {"schema": SCHEMA + ".archive-members",
                                           "members": members, "includes_manifest_itself": False})
        all_names = names + ("ARCHIVE_MANIFEST.json",)
        destination = self.output / "GAUSSIAN_NODE_BINARY_QUALIFICATION_R1.zip"
        capped = CappedFile(destination, ARCHIVE_LIMIT, self.guard)
        try:
            with zipfile.ZipFile(capped, "w", compression=zipfile.ZIP_STORED,
                                 allowZip64=False) as archive:
                for name in all_names:
                    self.guard()
                    archive.write(self.output / name, name, compress_type=zipfile.ZIP_STORED)
        finally:
            capped.close()
        with zipfile.ZipFile(destination, "r") as archive:
            require(sorted(archive.namelist()) == sorted(all_names)
                    and len(archive.namelist()) == len(all_names), "archive member identity set differs")
            for name in all_names:
                self.guard()
                actual = archive.read(name)
                original = (self.output / name).read_bytes()
                require(actual == original, "archive member full byte readback differs")
        data = destination.read_bytes()
        require(len(data) <= ARCHIVE_LIMIT, "final archive cap")
        self.guard()
        return {"path": destination.name, "bytes": len(data), "sha256": digest_bytes(data),
                "members": len(all_names), "complete_crc_and_member_bytes_verified": True}

    def counters(self):
        return {"module_import_attempts": self.module_imports,
                "codec_import_attempts": self.codec_imports,
                "completed_model_constructors": self.completed_constructors,
                "forward_attempts": self.timings["forward"]["calls"],
                "completed_steps": dict(self.completed_steps),
                "completed_next_forecasts": self.completed_forecasts,
                "rejection_attempts": self.rejection_attempts,
                "recorded_rejections": len(self.rejections),
                "scalar_comparisons": len(self.comparisons),
                "state_records": self.state_records, "state_slots": dict(self.state_slots),
                "new_random_trajectories": 0, "training_updates": 0,
                "native_calls": 0, "owner_operations": 0, "external_model_calls": 0}

    def run(self):
        self.guard()
        require(self.source.is_dir() and not self.source.is_symlink(), "ordinary input directory required")
        before = self.check_inputs(retain=True)
        exact, future = self.reference()
        driver_path = Path(__file__).resolve()
        driver_bytes = driver_path.read_bytes()
        require(len(driver_bytes) <= 1024**2, "bounded driver source required")
        driver_pin = {"bytes": len(driver_bytes), "sha256": digest_bytes(driver_bytes)}
        self.output.mkdir(mode=0o700)
        self.owned_output = True
        fs = os.statvfs(self.output)
        require(fs.f_bavail * fs.f_frsize >= 256 * 1024**2, "minimum free artifact space")
        intent = {"schema": SCHEMA, "status": "intent_before_candidate_import",
                  "inputs": before, "driver": driver_pin,
                  "shapes": SHAPES, "patterns": PATTERNS, "horizon": HORIZON,
                  "checkpoints": CHECKPOINTS, "fields": SCALAR_FIELDS,
                  "positive_steps_per_algorithm": 768,
                  "checkpoint_comparisons_per_algorithm": 756,
                  "extra_gaussian_next_forecasts": 12, "rejection_cases": 48,
                  "absolute_tolerance": fraction_pair(ABS_TOLERANCE),
                  "cumulative_evidence_relative_tolerance": fraction_pair(EVIDENCE_REL_TOLERANCE),
                  "relative_error_for_other_fields": "recorded without an additional gate",
                  "state_trace": {"records": 1560, "slots": 3895344,
                                  "static_jsonl_byte_upper_bound": 104473824,
                                  "raw_limit_bytes": RAW_TRACE_LIMIT,
                                  "binary_limit_bytes": BINARY_TRACE_LIMIT,
                                  "static_binary_upper_bound_bytes": STATIC_BINARY_BOUND,
                                  "sidecar_limit_bytes": SIDECAR_LIMIT,
                                  "zip_limit_bytes": ARCHIVE_LIMIT,
                                  "trace_fit_independent_of_compression": True,
                                  "full_jsonl_reconstruction_digest_required": True},
                  "budget": {"wall_trigger_seconds": WALL_TRIGGER_SECONDS,
                             "required_external_wall_seconds": 300,
                             "cpu_soft_seconds": CPU_SOFT_SECONDS,
                             "cpu_hard_seconds": CPU_HARD_SECONDS,
                             "address_space_bytes": ADDRESS_SPACE_BYTES},
                  "selection": "Old fixed structural panel; no new holdout or random samples.",
                  "scope": "F64 numerical agreement and structural refusal only; no authenticated owner history.",
                  "execution_at_intent": self.counters()}
        self.save("RUN_INTENT.json", intent)
        directory_fd = os.open(self.output, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        self.guard()
        sys.dont_write_bytecode = True
        self.codec = self.import_module("trace_binary_codec", self.source / "trace_binary_codec.py", algorithm=False)
        self.trace_bridge = self.import_module("trace_json_bridge", self.source / "trace_json_bridge.py", algorithm=False)
        gaussian = self.import_module("_hepta_gaussian_qualification_r0", self.source / "gaussian_node_filter.py")
        direct = self.import_module("_hepta_direct_complement_qualification_r0", self.source / "direct_complement_count.py")
        models = self.create_models(gaussian, direct)
        self.trace_file = CappedFile(self.output / "STATES.f64b", BINARY_TRACE_LIMIT, self.guard)
        self.trace = self.codec.TraceWriter(self.trace_file, 1560, 3895344)
        flow_index = 0
        for shapes in SHAPES:
            for pattern, first in PATTERNS:
                self.run_flow(flow_index, shapes, pattern, first, models[shapes], exact, future)
                flow_index += 1
        self.boundary_rejections(gaussian, direct, models)
        trace_receipt = self.timed("serialization", self.close_trace)
        after = self.check_inputs()
        require(before == after and driver_path.read_bytes() == driver_bytes,
                "original inputs or driver changed during qualification")
        self.save("SOURCE_GUARDS.json", {"inputs_before": before, "inputs_after": after,
                                         "driver_before": driver_pin, "driver_after": driver_pin,
                                         "complete_bytes_unchanged": True})
        self.save("COMPARISONS.json", {"schema": SCHEMA + ".comparisons", "rows": self.comparisons})
        self.save("REJECTIONS.json", {"schema": SCHEMA + ".rejections", "rows": self.rejections})
        counts = self.counters()
        shape_accept = (counts["module_import_attempts"] == 2
                        and counts["codec_import_attempts"] == 2
                        and counts["completed_model_constructors"] == 6
                        and counts["forward_attempts"] == 1536
                        and counts["completed_steps"] == {"gaussian": 768, "direct_complement": 768}
                        and counts["completed_next_forecasts"] == 12
                        and counts["rejection_attempts"] == 48
                        and counts["recorded_rejections"] == 48
                        and counts["scalar_comparisons"] == 1524
                        and counts["state_records"] == 1560
                        and counts["state_slots"] == {"gaussian": 1698840, "direct_complement": 2196504})
        numerical_accept = all(row["accepted"] for row in self.comparisons)
        refusal_accept = all(row["accepted"] for row in self.rejections)
        summary = {"schema": SCHEMA + ".summary", "counts": counts,
                   "models": self.model_identities, "flows": self.flows,
                   "timings": self.timings, "trace": trace_receipt,
                   "timing_interpretation": "Single observations, alternating forward order; no speed superiority test.",
                   "construction_includes": "Gaussian rule decoding and direct-complement exact ratio tables respectively.",
                   "serialization_excluded_from_forward_and_summary": True,
                   "shape_accept": shape_accept, "numerical_accept": numerical_accept,
                   "refusal_accept": refusal_accept,
                   "elapsed_seconds_before_archive": time.monotonic() - self.started,
                   "process_cpu_seconds_before_archive": time.process_time() - self.cpu_started}
        self.save("RUN_SUMMARY.json", summary)
        require(shape_accept and numerical_accept and refusal_accept,
                "frozen numerical, structural refusal or complete-shape gate failed")
        self.save("NUMERICAL_RESULT.json", {"schema": SCHEMA + ".numerical-result",
                                            "accepted": True, "counts": counts,
                                            "source_guards_passed": True,
                                            "complete_original_state_custody": trace_receipt,
                                            "requires_archive_custody_and_authoritative_outer_zero": True})
        archive, archive_timing = self.measured("serialization", self.make_archive)
        result = {"schema": SCHEMA + ".result", "status": "passed_fixed_numerical_panel",
                  "counts": counts, "archive": archive, "archive_custody_timing": archive_timing,
                  "elapsed_seconds_before_result_publication": time.monotonic() - self.started,
                  "process_cpu_seconds_before_result_publication": time.process_time() - self.cpu_started,
                  "timings_through_archive": self.timings,
                  "requires_authoritative_outer_zero_and_no_failure": True,
                  "scope": "This panel does not authenticate owner state, arbitrary histories, general Bayes or RSI."}
        self.save("RESULT.json", result)
        directory_fd = os.open(self.output, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        self.guard()
        return result


def stop_signal(number, _frame):
    raise BudgetExceeded("qualification termination trigger signal " + str(number))


def failure_custody(qualification, error):
    # The external 300-second supervisor covers failure cleanup. A failure never
    # becomes a new numerical attempt, even if a partial RESULT already exists.
    signal.setitimer(signal.ITIMER_REAL, 0)
    cleanup = []
    # Do not manufacture a complete footer for a partial numerical trace.
    # The raw file is flushed below; the partial original bytes remain evidence.
    qualification.trace = None
    if qualification.trace_file is not None:
        try:
            qualification.trace_file.close()
        except BaseException as close_error:
            cleanup.append({"resource": "trace_file", "error": repr(close_error)})
        qualification.trace_file = None
    failure = {"schema": SCHEMA + ".failure", "accepted": False,
               "error_type": type(error).__name__, "error": str(error),
               "traceback": traceback.format_exc(), "cleanup": cleanup,
               "counts": qualification.counters(),
               "elapsed_seconds_before_failure_custody": time.monotonic() - qualification.started,
               "no_automatic_retry": True}
    if qualification.owned_output:
        try:
            data = encoded(failure)
            require(len(data) <= 256 * 1024, "failure sidecar bound")
            require(qualification.sidecar_bytes + len(data) <= SIDECAR_LIMIT,
                    "aggregate failure sidecar bound")
            with (qualification.output / "FAILURE.json").open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            qualification.sidecar_bytes += len(data)
            directory_fd = os.open(qualification.output, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except BaseException as custody_error:
            failure["failure_custody_error"] = repr(custody_error)
    print(json.dumps({"accepted": False, "error_type": failure["error_type"],
                      "error": failure["error"], "counts": failure["counts"],
                      "failure_custody_error": failure.get("failure_custody_error")},
                     sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SOFT_SECONDS, CPU_HARD_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE_BYTES, ADDRESS_SPACE_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024**2, 32 * 1024**2))
    qualification = Qualification(args.source_dir.absolute(), args.output_dir.absolute())
    for number in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT):
        signal.signal(number, stop_signal)
    signal.setitimer(signal.ITIMER_REAL, WALL_TRIGGER_SECONDS)
    try:
        result = qualification.run()
        print(json.dumps({"accepted": True, "counts": result["counts"],
                          "archive": result["archive"],
                          "elapsed_seconds": time.monotonic() - qualification.started},
                         sort_keys=True), flush=True)
        qualification.guard()
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0
    except BaseException as error:
        failure_custody(qualification, error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())



