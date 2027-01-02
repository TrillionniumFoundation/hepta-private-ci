"""Finite spectral-edit diagnostics using the original immutable Stem."""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback

sys.dont_write_bytecode = True


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def snapshot(runtime, lock):
    found = set()
    for path in runtime.rglob("*"):
        if path.is_symlink():
            raise ValueError("runtime symlink: " + str(path))
        if path.is_file():
            found.add(path.relative_to(runtime).as_posix())
    if found != set(lock["sources"]):
        raise ValueError("runtime file closure changed")
    result = {}
    for name, pin in lock["sources"].items():
        raw = (runtime / name).read_bytes()
        identity = dict(bytes=len(raw), sha256=sha(raw),
                        git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())
        if identity != pin:
            raise ValueError("runtime source changed: " + name)
        result[name] = identity
    return result


def array_record(value):
    a = np.ascontiguousarray(value)
    raw = a.tobytes()
    return dict(shape=list(a.shape), dtype=a.dtype.str, values=a.tolist(),
                bytes_hex=raw.hex(), sha256=sha(raw))


def state_record(state):
    return dict(core_id=state.core_id, cursor=state.cursor,
                physical_time=state.physical_time, physical_time_hex=float(state.physical_time).hex(),
                receipt=state.receipt, receipt_cursor=state.receipt_cursor,
                **{name: array_record(getattr(state, name))
                   for name in ("boundary", "ready", "memory")})


class Records:
    def __init__(self, output):
        self.output = output
        self.trace = (output / "TRACE.jsonl").open("x", encoding="utf-8")
        self.checks, self.models = [], {}
        self.started = self.completed = 0

    def emit(self, kind, **value):
        self.trace.write(json.dumps(dict(kind=kind, **value), ensure_ascii=False, allow_nan=False) + "\n")
        self.trace.flush()
        os.fsync(self.trace.fileno())

    def check(self, name, condition, **details):
        record = dict(name=name, passed=bool(condition), **details)
        self.checks.append(record)
        self.emit("check", **record)

    def forward(self, label, model, inputs, state, elapsed):
        self.started += 1
        self.emit("forward_start", ordinal=self.started, label=label, model=model.identity,
                  core=model.core_id, elapsed=elapsed, inputs=array_record(inputs), state=state_record(state))
        try:
            result = model.step(inputs, state, elapsed=elapsed)
        except Exception as error:
            self.emit("forward_error", ordinal=self.started, label=label,
                      error_type=type(error).__name__, error=str(error))
            raise
        self.completed += 1
        values, after, features = result
        self.emit("forward_end", ordinal=self.started, label=label, state=state_record(after),
                  outputs=array_record(values), features=array_record(features))
        return result

    def model(self, name, model):
        raw = model.dumps()
        with (self.output / (name + ".model.npz")).open("xb") as stream:
            stream.write(raw)
        self.models[name] = dict(identity=model.identity, core_id=model.core_id,
                                 runtime=model.runtime, bytes=len(raw), sha256=sha(raw))


def clone_profile(stem, parent, rates, weights):
    return stem(parent.config, parent.core, parent.readout, rates, weights,
                encoder=parent.encoder, backend="numpy", parent=parent.identity,
                contract=parent.contract, exact_receipt=parent.exact_receipt)


def spectrum_rows(old, new):
    rows = []
    for a, b in zip(old, new, strict=True):
        a, b = float(a), float(b)
        if a == b:
            rows.append(dict(old=a, new=b, sharp=0., peak_time=None, peak_value=0.))
        else:
            slow, fast = min(a, b), max(a, b)
            ratio = fast / slow
            peak = math.log(ratio) / (fast - slow)
            sharp = (ratio - 1.) * math.exp(-ratio * math.log(ratio) / (ratio - 1.))
            rows.append(dict(old=a, new=b, sharp=sharp, peak_time=peak,
                             peak_value=abs(math.exp(-a * peak) - math.exp(-b * peak))))
    return rows


def paired_panel(module, protocol, records):
    parent = module.Stem.direct("smoke", backend="numpy")
    records.model("panel_parent", parent)
    tol, zeta = protocol["tolerance"], protocol["zeta"]
    diameter = 1. + 2. * zeta
    inputs = np.asarray(protocol["inputs"], dtype=np.float64)
    width = parent.config.width
    count = 0
    for specification in protocol["profiles"]:
        name = specification["name"]
        rates, weights = parent.rates.copy(), parent.memory_weights.copy()
        if specification["rate_operation"] == "multiply":
            rates *= 1.3
        elif specification["rate_operation"] == "divide":
            rates /= 1.3
        if specification["reverse_mix"]:
            weights = weights[::-1].copy()
        if specification["last_weight_increment_power"] is not None:
            weights[-1] += 2. ** specification["last_weight_increment_power"]
        child = clone_profile(module.Stem, parent, rates, weights)
        records.model(name, child)
        records.check(name + ":frozen_core_readout", all(
            parent.core[key].tobytes() == child.core[key].tobytes() for key in parent.core
        ) and parent.readout.tobytes() == child.readout.tobytes())
        deltas = [Fraction(float(b)) - Fraction(float(a))
                  for a, b in zip(parent.memory_weights, child.memory_weights, strict=True)]
        total, l1 = sum(deltas, Fraction(0)), sum(map(abs, deltas), Fraction(0))
        peaks = spectrum_rows(parent.rates, child.rates)
        records.check(name + ":sharp_peak_formula", all(
            abs(row["peak_value"] - row["sharp"]) <= tol for row in peaks))
        records.emit("profile", name=name, rates=array_record(child.rates),
                     weights=array_record(child.memory_weights), sharp_rows=peaks,
                     exact_delta_weight_sum=str(total), exact_delta_weight_l1=str(l1))
        for elapsed in protocol["elapsed"]:
            for level in protocol["memory_levels"]:
                label = name + ":" + str(elapsed) + ":" + str(level)
                states = [replace(model.initial(), memory=module.immutable(
                    np.full((4, len(model.rates)), level))) for model in (parent, child)]
                y0, s0, f0 = records.forward(label + ":parent", parent, inputs, states[0], elapsed)
                y1, s1, f1 = records.forward(label + ":child", child, inputs, states[1], elapsed)
                count += 1
                records.check(label + ":same_renewal", all(
                    getattr(s0, key).tobytes() == getattr(s1, key).tobytes()
                    for key in ("boundary", "ready")))
                other = np.r_[np.arange(width), np.arange(width + 4, width + 7)]
                records.check(label + ":same_other_features", f0[other].tobytes() == f1[other].tobytes())
                if name == "unchanged":
                    records.check(label + ":unchanged_exact", state_record(s0) == state_record(s1)
                                  and y0.tobytes() == y1.tobytes())
                if elapsed == 0:
                    records.check(label + ":zero_elapsed_memory_exact", all(
                        after.memory.tobytes() == before.memory.tobytes()
                        for before, after in zip(states, (s0, s1), strict=True)))
                d0, d1 = np.exp(-parent.rates * elapsed), np.exp(-child.rates * elapsed)
                g0, g1 = -np.expm1(-parent.rates * elapsed), -np.expm1(-child.rates * elapsed)
                drive_error = abs(s1.boundary[-1, :4] - s0.boundary[-1, :4])
                bound = np.minimum(diameter, diameter * abs(d1 - d0)[None, :]
                                   + drive_error[:, None] * np.minimum(g0, g1)[None, :])
                mean_bound = bound @ child.memory_weights + (.5 + zeta) * float(l1) + .5 * float(abs(total))
                output_bound = 2. * abs(parent.readout[:, width:width + 4].astype(np.float64)) @ mean_bound
                mode_error = abs(s1.memory - s0.memory)
                mean_error = abs(f1[width:width + 4] - f0[width:width + 4]) / 2.
                output_error = abs(y1 - y0)
                sharp = np.asarray([row["sharp"] for row in peaks])
                records.check(label + ":mode_bound", np.all(mode_error <= bound + tol))
                records.check(label + ":mixture_bound", np.all(mean_error <= mean_bound + tol))
                records.check(label + ":all_output_bound", np.all(output_error <= output_bound + tol))
                records.check(label + ":any_time_envelope", np.all(abs(d1 - d0) <= sharp + tol))
                records.emit("pair_budget", label=label, mode_error=mode_error.tolist(),
                             mode_bound=bound.tolist(), mean_error=mean_error.tolist(),
                             mean_bound=mean_bound.tolist(), output_error=output_error.tolist(),
                             output_bound=output_bound.tolist(), normalization_residual=float(abs(total)))
    return count


def collision(module, records):
    config = module.HCSNConfig(width=4, layers=1, input_dim=32, dt_min=.05, dt_max=1.,
                              rms_eps=1e-6, initial_boundary=.5, initial_ready=.5)
    core = {row["name"]: np.zeros(row["shape"], dtype=np.float32)
            for row in module.parameter_manifest(config) if not row["name"].startswith("heads.")}
    core["input_projection.weight"][0, 0] = 1.
    core["blocks.0.out.weight"][0, 0] = 1.
    readout = np.zeros((28, 11), dtype=np.float32)
    readout[0, 0], readout[1, 4] = 1., 1.
    parent = module.Stem(config, core, readout, [math.log(2.)], [1.],
                         exact_receipt=False, backend="numpy", contract="spectral-collision-v1")
    edited = {name: value.copy() for name, value in core.items()}
    edited["blocks.0.time.weight"][0, 0] = 1.
    child = module.Stem(config, edited, readout, parent.rates, parent.memory_weights,
                        exact_receipt=False, backend="numpy", parent=parent.identity,
                        contract=parent.contract)
    records.model("collision_parent", parent)
    records.model("collision_child", child)
    changes = [(name, index.tolist(), float(parent.core[name][tuple(index)]),
                float(child.core[name][tuple(index)]))
               for name in parent.core for index in np.argwhere(parent.core[name] != child.core[name])]
    records.check("collision:single_stored_edit",
                  changes == [("blocks.0.time.weight", [0, 0], 0., 1.)], changes=changes)
    first = np.zeros(32)
    first[0] = 1.
    histories = {"H0": [np.zeros(32), np.zeros(32)], "H1": [first, np.zeros(32)]}
    finals = {}
    for model_name, model in (("parent", parent), ("child", child)):
        for history_name, inputs in histories.items():
            state = model.initial()
            for number, value in enumerate(inputs):
                output, state, features = records.forward(
                    "collision:" + model_name + ":" + history_name + ":" + str(number),
                    model, value, state, 1.)
            finals[(model_name, history_name)] = (output, state, features)
    p0, p1 = finals[("parent", "H0")], finals[("parent", "H1")]
    c0, c1 = finals[("child", "H0")], finals[("child", "H1")]
    records.check("collision:parent_full_state_bytes", state_record(p0[1]) == state_record(p1[1]))
    records.check("collision:parent_last_output_features",
                  p0[0].tobytes() == p1[0].tobytes() and p0[2].tobytes() == p1[2].tobytes())
    records.check("collision:child_ready_separates", c1[1].ready[0, 0] > c0[1].ready[0, 0],
                  difference=float(c1[1].ready[0, 0] - c0[1].ready[0, 0]))
    records.check("collision:same_clock_cursor", all(
        state.cursor == 2 and state.physical_time == 2. for _, state, _ in finals.values()))
    rejected = False
    try:
        child.validate_state(p0[1])
    except ValueError as error:
        rejected = True
        records.emit("cross_core_rejection", error_type=type(error).__name__, error=str(error),
                     source_core=p0[1].core_id, target_core=child.core_id)
    records.check("collision:original_identity_rejection", rejected)
    records.emit("collision_finals", states={name + ":" + history: state_record(value[1])
                 for (name, history), value in finals.items()},
                 first_time_preactivation=1. / math.sqrt(.25 + config.rms_eps))


def rational_control(records):
    values = {}
    histories = ((Fraction(1), Fraction(0), Fraction(0)),
                 (Fraction(0), Fraction(1, 2), Fraction(0)))
    for decay in (Fraction(1, 2), Fraction(1, 4)):
        for index, history in enumerate(histories):
            value = Fraction(1, 2)
            for drive in history:
                value = decay * value + (1 - decay) * drive
            values[str(decay) + ":" + str(index)] = value
    records.check("rational:exact_old_collision_new_separation", values == {
        "1/2:0": Fraction(3, 16), "1/2:1": Fraction(3, 16),
        "1/4:0": Fraction(7, 128), "1/4:1": Fraction(13, 128)})
    records.emit("rational_control", values={key: str(value) for key, value in values.items()})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-freeze", required=True)
    args = parser.parse_args()
    root, runtime = Path(__file__).resolve().parent, args.runtime.resolve(strict=True)
    args.output.mkdir()
    records = Records(args.output)
    started = time.monotonic()
    result, lock, before = {}, None, None
    try:
        freeze_raw = (root / "QUALIFIER_FREEZE.json").read_bytes()
        if sha(freeze_raw) != args.expected_freeze:
            raise ValueError("qualifier freeze differs from the externally supplied identity")
        freeze = json.loads(freeze_raw)
        if set(freeze["files"]) != {"qualify.py", "PROTOCOL.json", "SOURCE_LOCK.json"}:
            raise ValueError("unexpected qualifier input closure")
        for name, expected in freeze["files"].items():
            raw = (root / name).read_bytes()
            if dict(bytes=len(raw), sha256=sha(raw)) != expected:
                raise ValueError("qualifier input changed: " + name)
        protocol = json.loads((root / "PROTOCOL.json").read_bytes())
        lock = json.loads((root / "SOURCE_LOCK.json").read_bytes())
        before = snapshot(runtime, lock)
        write_json(args.output / "SOURCE_BEFORE.json", dict(inputs=freeze, runtime=before))
        global np
        import numpy as np
        if np.__version__ != lock["numpy"]:
            raise ValueError("NumPy version differs")
        sys.path.insert(0, str(runtime))
        module = importlib.import_module("tools.hcsn.leased_stem_20261230.model")
        for name, loaded in tuple(sys.modules.items()):
            if (name == "tools" or name.startswith("tools.")) and getattr(loaded, "__file__", None):
                path = Path(loaded.__file__).resolve(strict=True)
                if not path.is_relative_to(runtime) or path.relative_to(runtime).as_posix() not in before:
                    raise ValueError("unlocked project import: " + name)
        result["environment"] = dict(python=sys.version, executable=sys.executable,
                                     numpy=np.__version__, scipy=importlib.metadata.version("scipy"),
                                     machine=platform.machine(), byteorder=sys.byteorder)
        result["paired_cases"] = paired_panel(module, protocol, records)
        collision(module, records)
        rational_control(records)
        records.check("declared_forward_count", records.started == records.completed == protocol["expected_forward_calls"])
        records.check("declared_pair_count", result["paired_cases"] == protocol["expected_pair_cases"])
    except Exception as error:
        result["exception"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        records.emit("exception", **result["exception"])
        traceback.print_exc()
    finally:
        try:
            after = snapshot(runtime, lock) if lock is not None else None
            same = before is not None and after == before
            records.check("runtime_sources_unchanged", same)
            current_inputs = {name: dict(bytes=len((root / name).read_bytes()), sha256=sha((root / name).read_bytes()))
                              for name in ("qualify.py", "PROTOCOL.json", "SOURCE_LOCK.json")}
            write_json(args.output / "SOURCE_AFTER.json", dict(runtime=after, inputs=current_inputs))
            records.check("qualifier_inputs_unchanged", current_inputs == freeze["files"]
                          and sha((root / "QUALIFIER_FREEZE.json").read_bytes()) == args.expected_freeze)
        except Exception as error:
            result["after_error"] = dict(type=type(error).__name__, message=str(error))
        result.update(schema="hepta.spectral-edit.finite-result.v1", checks=records.checks,
                      models=records.models, actual_forward_calls_started=records.started,
                      actual_forward_calls_completed=records.completed, elapsed_seconds=time.monotonic() - started,
                      certified_rounding_bound=False, owner_adoption=False, native_execution=False,
                      gpu_execution=False, failed_checks=[row["name"] for row in records.checks if not row["passed"]])
        result["passed"] = not result.get("exception") and not result.get("after_error") and not result["failed_checks"]
        write_json(args.output / "RESULT.json", result)
        records.trace.close()
    print(json.dumps(dict(passed=result["passed"], forward_calls=result["actual_forward_calls_completed"],
                          paired_cases=result.get("paired_cases"), failed_checks=result["failed_checks"])))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

