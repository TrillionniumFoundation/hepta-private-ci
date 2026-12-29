"""HIA Q24 renewal-state and dense-readout kernels for the editable stem.

HIA Core emits x86-64 instructions directly; GNU ld only links the object.
Python validates and quantizes buffers. Rates, exponentials, encoders and
editing stay with their host owners. This is a finite numerical backend.
"""

import ctypes
import hashlib
import importlib
import json
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np

Q24 = 1 << 24
MAX_CHANNELS = 4096
MAX_EXTENT = 1 << 20
COEFFICIENT_NAMES = ("db", "g", "rb", "da", "ra")


def _op(name, args=(), output=None, kind="i64", **attrs):
    return {"op": name, "args": list(args),
            "out": [] if output is None else [{"name": output, "type": kind}],
            "attrs": attrs}


def _const(name, value, kind="usize"):
    return _op("const", output=name, kind=kind, value=value)


def _block(name, parameters, operations, terminal):
    return {"id": name, "params": [{"name": n, "type": t} for n, t in parameters],
            "ops": operations, "term": terminal}


def _jump(target, names):
    return {"op": "jump", "target": target, "args": list(names)}


def _branch(condition, left, right):
    return {"op": "branch", "cond": condition,
            "then": {"target": left[0], "args": list(left[1])},
            "else": {"target": right[0], "args": list(right[1])}}


def _function(name, parameters, blocks, *, result="u32", effects=None):
    return {"name": name, "params": [{"name": n, "type": t} for n, t in parameters],
            "returns": [result], "effects": effects or ["read", "write", "trap"],
            "entry": "entry", "blocks": blocks}


def _load(buffer, offset, name):
    return [_op("buffer.load.u64.le", [buffer, offset], name + "_bits", "u64"),
            _op("int.cast", [name + "_bits"], name, mode="wrap")]


def _store(buffer, offset, name):
    return [_op("int.cast", [name], name + "_bits", "u64", mode="wrap"),
            _op("buffer.store.u64.le", [buffer, offset, name + "_bits"])]


def core_program():
    """Source-owned Core; no Python-generated machine instructions are used."""
    state_params = [("state", "mutbuf"), ("coeff", "readbuf"), ("count", "usize")]
    loop_params = state_params + [("index", "usize")]
    loop_names = [n for n, _ in loop_params]
    body = [_const("sixteen", 16), _const("forty", 40), _const("eight", 8),
            _const("one", 1), _const("scale", Q24, "i64"),
            _op("int.mul.checked", ["index", "sixteen"], "state_at", "usize"),
            _op("int.add.checked", ["state_at", "eight"], "ready_at", "usize"),
            _op("int.mul.checked", ["index", "forty"], "coeff_at", "usize")]
    body += _load("state", "state_at", "b") + _load("state", "ready_at", "a")
    for i, name in enumerate(COEFFICIENT_NAMES):
        body += [_const(name + "_offset", i * 8),
                 _op("int.add.checked", ["coeff_at", name + "_offset"], name + "_at", "usize")]
        body += _load("coeff", name + "_at", name)
    body += [_op("int.mul.checked", ["db", "b"], "dbb"),
             _op("int.mul.checked", ["g", "a"], "ga"),
             _op("int.mul.checked", ["rb", "scale"], "rbq"),
             _op("int.add.checked", ["dbb", "ga"], "bsum"),
             _op("int.add.checked", ["bsum", "rbq"], "bnum"),
             _op("int.div.checked", ["bnum", "scale"], "bnext"),
             _op("int.mul.checked", ["da", "a"], "daa"),
             _op("int.mul.checked", ["ra", "scale"], "raq"),
             _op("int.add.checked", ["daa", "raq"], "anum"),
             _op("int.div.checked", ["anum", "scale"], "anext")]
    body += _store("state", "state_at", "bnext") + _store("state", "ready_at", "anext")
    body += [_op("int.add.checked", ["index", "one"], "next_index", "usize")]
    renewal = _function("renewal_step", state_params, [
        _block("entry", state_params, [_const("zero", 0)],
               _jump("loop", ["state", "coeff", "count", "zero"])),
        _block("loop", loop_params, [_op("compare.lt", ["index", "count"], "more", "bool")],
               _branch("more", ("body", loop_names), ("done", ["state", "coeff"]))),
        _block("body", loop_params, body,
               _jump("loop", ["state", "coeff", "count", "next_index"])),
        _block("done", state_params[:2], [_const("ok", 0, "u32")], {"op": "ret", "values": ["ok"]})])

    head_params = [("weights", "readbuf"), ("features", "readbuf"), ("output", "mutbuf"),
                   ("rows", "usize"), ("columns", "usize")]
    row_params = head_params + [("row", "usize")]
    row_names = [n for n, _ in row_params]
    column_params = row_params + [("base", "usize"), ("column", "usize"), ("acc", "i64")]
    column_names = [n for n, _ in column_params]
    start = [_const("one", 1), _const("eight", 8), _const("zero", 0),
             _const("scale", Q24, "i64"),
             _op("int.add.checked", ["columns", "one"], "stride", "usize"),
             _op("int.mul.checked", ["row", "stride"], "base", "usize"),
             _op("int.add.checked", ["base", "columns"], "bias_index", "usize"),
             _op("int.mul.checked", ["bias_index", "eight"], "bias_at", "usize")]
    start += _load("weights", "bias_at", "bias")
    start += [_op("int.mul.checked", ["bias", "scale"], "acc")]
    dot = [_const("eight", 8), _const("one", 1),
           _op("int.add.checked", ["base", "column"], "weight_index", "usize"),
           _op("int.mul.checked", ["weight_index", "eight"], "weight_at", "usize"),
           _op("int.mul.checked", ["column", "eight"], "feature_at", "usize")]
    dot += _load("weights", "weight_at", "weight") + _load("features", "feature_at", "feature")
    dot += [_op("int.mul.checked", ["weight", "feature"], "product"),
            _op("int.add.checked", ["acc", "product"], "next_acc"),
            _op("int.add.checked", ["column", "one"], "next_column", "usize")]
    finish = [_const("scale", Q24, "i64"), _const("eight", 8), _const("one", 1),
              _op("int.div.checked", ["acc", "scale"], "value"),
              _op("int.mul.checked", ["row", "eight"], "output_at", "usize")]
    finish += _store("output", "output_at", "value")
    finish += [_op("int.add.checked", ["row", "one"], "next_row", "usize")]
    head = _function("dense_readout", head_params, [
        _block("entry", head_params, [_const("zero", 0)],
               _jump("row_loop", [n for n, _ in head_params] + ["zero"])),
        _block("row_loop", row_params, [_op("compare.lt", ["row", "rows"], "more", "bool")],
               _branch("more", ("row_start", row_names), ("done", ["weights", "features", "output"]))),
        _block("row_start", row_params, start,
               _jump("column_loop", row_names + ["base", "zero", "acc"])),
        _block("column_loop", column_params,
               [_op("compare.lt", ["column", "columns"], "more", "bool")],
               _branch("more", ("column_body", column_names), ("write", row_names + ["acc"]))),
        _block("column_body", column_params, dot,
               _jump("column_loop", row_names + ["base", "next_column", "next_acc"])),
        _block("write", row_params + [("acc", "i64")], finish,
               _jump("row_loop", [n for n, _ in head_params] + ["next_row"])),
        _block("done", head_params[:3], [_const("ok", 0, "u32")], {"op": "ret", "values": ["ok"]})])
    lp = [("previous", "i64"), ("decay", "i64"), ("source", "i64")]
    lowpass = _function("lowpass_q24", lp, [_block("entry", lp, [
        _const("scale", Q24, "i64"),
        _op("int.sub.checked", ["scale", "decay"], "injection"),
        _op("int.mul.checked", ["decay", "previous"], "history"),
        _op("int.mul.checked", ["injection", "source"], "innovation"),
        _op("int.add.checked", ["history", "innovation"], "numerator"),
        _op("int.div.checked", ["numerator", "scale"], "result")],
        {"op": "ret", "values": ["result"]})], result="i64", effects=["trap"])
    functions = [renewal, head, lowpass]
    # HIA uses function-wide SSA names; block-local construction above is
    # renamed positionally without changing any operation or edge argument.
    for function in functions:
        for block in function["blocks"]:
            if block["id"] == "entry":
                continue
            declarations = block["params"] + [out for op in block["ops"] for out in op["out"]]
            names = {value["name"]: block["id"] + "_" + value["name"] for value in declarations}
            for value in declarations:
                value["name"] = names[value["name"]]
            for op in block["ops"]:
                op["args"] = [names[name] for name in op["args"]]
            terminal = block["term"]
            if terminal["op"] == "ret":
                terminal["values"] = [names[name] for name in terminal["values"]]
            elif terminal["op"] == "jump":
                terminal["args"] = [names[name] for name in terminal["args"]]
            else:
                terminal["cond"] = names[terminal["cond"]]
                for edge in ("then", "else"):
                    terminal[edge]["args"] = [names[name] for name in terminal[edge]["args"]]
    return {"schema": "hepta.hia.program.v9", "module": "hcsn_stem_state_readout_q24",
            "functions": functions}


def quantize(values, *, bound=8.0):
    """Explicit nearest-even Q24 conversion with finite real-domain checks."""
    array = np.asarray(values)
    if array.dtype.kind not in "fiu":
        raise ValueError("real numeric values required")
    array = array.astype(np.float64)
    if not np.isfinite(array).all() or np.any(np.abs(array) > bound):
        raise ValueError("values exceed the declared finite numeric domain")
    return np.rint(array * Q24).astype("<i8")


class NativeHCSN:
    """Fresh local HIA artifact, immutable input copies and real native calls."""

    def __init__(self, output_dir, *, hepta_source):
        if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
            raise OSError("this exact HIA profile requires Linux x86-64")
        source = Path(hepta_source).resolve()
        if not (source / "hepta/hia_program_native.py").is_file():
            raise ValueError("explicit Hepta compiler source checkout required")
        self.directory = Path(output_dir).resolve()
        self.directory.mkdir(parents=True, exist_ok=False)
        sys.path.insert(0, str(source))
        try:
            verifier = importlib.import_module("hepta.hia_program")
            emitter = importlib.import_module("hepta.hia_program_native")
            assembly = importlib.import_module("hepta.hia_agent_assembly")
        finally:
            sys.path.remove(str(source))
        if Path(emitter.__file__).resolve().parent.parent != source:
            raise ValueError("already imported HIA modules belong to another checkout")
        core = core_program()
        checked = verifier.verify_program(core)
        exports = (("renewal_step", MAX_EXTENT), ("dense_readout", MAX_EXTENT))
        image = emitter.emit_program_machine(checked, foreign_buffer_exports=exports)
        target = self.directory / "hcsn_state_readout.so"
        build = emitter.compile_program_machine(image, program=checked, output=target, linker="ld")
        (self.directory / "hcsn_state_readout.core.json").write_text(json.dumps(core, indent=2) + "\n")
        (self.directory / "hcsn_state_readout.hepta").write_text(assembly.render_assembly(checked))
        commit = subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"],
                                capture_output=True, text=True, check=True).stdout.strip()
        self.identity = {"schema": "hepta.hcsn.stem-cell.native-q24.v1",
                         "hepta_source_commit": commit, "core_sha256": checked.sha256,
                         "elf_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                         "backend": "HIA direct x86-64 borrowed-byte ABI",
                         "profile": "Q24 renewal step, lowpass and dense affine readout",
                         "coefficient_quantization": "floor nonnegative renewal coefficients",
                         "value_quantization": "nearest-even Q24; signed division toward zero",
                         "host_operations": ["validation", "quantization", "channel/rate computation", "FFI"],
                         "native_refinement_proved": False, "runtime_owner_adopted": False,
                         "build": build}
        (self.directory / "build.json").write_text(json.dumps(self.identity, indent=2) + "\n")
        self.library = ctypes.CDLL(str(target))
        self.library.renewal_step.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                              ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
        self.library.dense_readout.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                               ctypes.c_void_p, ctypes.c_size_t,
                                               ctypes.c_void_p, ctypes.c_size_t,
                                               ctypes.c_size_t, ctypes.c_size_t]
        self.library.renewal_step.restype = ctypes.c_uint64
        self.library.dense_readout.restype = ctypes.c_uint64
        self.library.lowpass_q24.argtypes = [ctypes.c_int64] * 3
        self.library.lowpass_q24.restype = ctypes.c_int64
        self.native_calls = {"renewal_step": 0, "dense_readout": 0, "lowpass_q24": 0}
        self.observations = []

    def _observe(self, kernel, status, source_bytes, output_bytes, **shape):
        self.native_calls[kernel] += 1
        self.observations.append({"kernel": kernel, "status": int(status), **shape,
                                  "input_sha256": hashlib.sha256(source_bytes).hexdigest(),
                                  "output_sha256": hashlib.sha256(output_bytes).hexdigest()})
        if status != 0:
            raise ArithmeticError(f"HIA {kernel} returned nonzero packed ABI status {status}")

    def step(self, boundary, ready, coefficients):
        """Advance two-state renewal maps; caller state and coefficients stay unchanged."""
        b, a = quantize(boundary, bound=1.0), quantize(ready, bound=1.0)
        if b.ndim != 1 or a.shape != b.shape or not 1 <= b.size <= MAX_CHANNELS:
            raise ValueError("equal one-dimensional states with 1..4096 channels required")
        if np.any(np.asarray(boundary) < 0) or np.any(np.asarray(ready) < 0):
            raise ValueError("renewal states must lie in [0,1]")
        arrays = [np.asarray(coefficients[name]) for name in COEFFICIENT_NAMES]
        if any(value.dtype.kind not in "fiu" for value in arrays):
            raise ValueError("real numeric coefficients required")
        arrays = [value.astype(np.float64) for value in arrays]
        if any(value.shape != b.shape for value in arrays):
            raise ValueError("one coefficient per channel required")
        q = np.stack(arrays, axis=1)
        if not np.isfinite(q).all() or np.any(q < 0) or np.any(q > 1):
            raise ValueError("coefficients must be finite and nonnegative in [0,1]")
        if np.any(q[:, :3].sum(axis=1) > 1 + 1e-12) or np.any(q[:, 3:].sum(axis=1) > 1 + 1e-12):
            raise ValueError("renewal maps must preserve the unit box")
        cq = np.floor(q * Q24).astype("<i8")
        if np.any(cq[:, :3].sum(axis=1) > Q24) or np.any(cq[:, 3:].sum(axis=1) > Q24):
            raise ValueError("quantized renewal budget exceeds one")
        sq = np.stack((b, a), axis=1).astype("<i8")
        before, coeff = sq.tobytes(), cq.tobytes()
        sbuf = ctypes.create_string_buffer(before, len(before))
        cbuf = ctypes.create_string_buffer(coeff, len(coeff))
        status = self.library.renewal_step(sbuf, len(before), cbuf, len(coeff), b.size)
        result_bytes = sbuf.raw
        self._observe("renewal_step", status, before + coeff, result_bytes, channels=int(b.size))
        result = np.frombuffer(result_bytes, dtype="<i8").reshape(-1, 2)
        if np.any(result < 0) or np.any(result > Q24):
            raise ArithmeticError("native renewal output escaped the unit box")
        return result[:, 0].astype(np.float64) / Q24, result[:, 1].astype(np.float64) / Q24

    def lowpass(self, previous, decay, source):
        """Apply decay*previous + (1-decay)*source using HIA signed Q24."""
        old, decay, source = np.broadcast_arrays(previous, decay, source)
        if decay.dtype.kind not in "fiu" or np.any(decay < 0):
            raise ValueError("real nonnegative decay required")
        old, decay, source = quantize(old), quantize(decay, bound=1), quantize(source)
        if old.size == 0 or old.size > MAX_CHANNELS:
            raise ValueError("lowpass requires 1..4096 values and decay in [0,1]")
        result = np.empty(old.size, dtype="<i8")
        for i, (a, d, b) in enumerate(zip(old.flat, decay.flat, source.flat)):
            value = int(self.library.lowpass_q24(int(a), int(d), int(b)))
            result[i] = value
            encoded = np.asarray([a, d, b], dtype="<i8").tobytes()
            self._observe("lowpass_q24", 0, encoded, result[i:i + 1].tobytes(), values=1)
        if np.any(np.abs(result) > 8 * Q24):
            raise ArithmeticError("native lowpass escaped the declared value box")
        return result.reshape(old.shape).astype(np.float64) / Q24

    def readout(self, features, weights, bias):
        """Compute W x + bias in HIA from the caller's actual edited weights."""
        x, w, bias = quantize(features), quantize(weights), quantize(bias)
        if x.ndim != 1 or w.ndim != 2 or bias.shape != (w.shape[0],) or w.shape[1] != x.size:
            raise ValueError("readout requires features[D], weights[R,D], bias[R]")
        rows, columns = w.shape
        if not 1 <= rows <= 256 or not 1 <= columns <= 512 or rows * (columns + 1) * 8 > MAX_EXTENT:
            raise ValueError("readout exceeds the declared dense-kernel budget")
        for row, offset in zip(w, bias):
            bound = abs(int(offset)) * Q24 + sum(abs(int(a) * int(b)) for a, b in zip(row, x))
            if bound >= (1 << 63):
                raise ValueError("readout lacks a signed-i64 accumulation bound")
        packed = np.column_stack((w, bias)).astype("<i8").tobytes()
        xb = x.tobytes()
        wbuf, xbuf = ctypes.create_string_buffer(packed, len(packed)), ctypes.create_string_buffer(xb, len(xb))
        ybuf = ctypes.create_string_buffer(rows * 8)
        status = self.library.dense_readout(wbuf, len(packed), xbuf, len(xb), ybuf, rows * 8, rows, columns)
        self._observe("dense_readout", status, packed + xb, ybuf.raw, rows=rows, columns=columns)
        return np.frombuffer(ybuf.raw, dtype="<i8").astype(np.float64) / Q24

    def write_observations(self):
        """Persist the actual returned native-call log and current counts."""
        path = self.directory / "native_calls.json"
        path.write_text(json.dumps({"identity": self.identity, "counts": self.native_calls,
                                    "calls": self.observations}, indent=2) + "\n")
        return path
