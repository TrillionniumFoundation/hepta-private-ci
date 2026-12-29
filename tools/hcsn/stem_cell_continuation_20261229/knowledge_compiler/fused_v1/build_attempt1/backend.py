"""Build/load the versioned generic HIA kernel and pass external CSR weights."""

import ctypes
from dataclasses import dataclass
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from ..compiler import Q
from .core import core_program

PIN = "11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc"
EXTENT = 16 << 20


def build(directory, compiler):
    directory, compiler = Path(directory), Path(compiler).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    commit = subprocess.run(["git", "-C", str(compiler), "rev-parse", "HEAD"],
                            check=True, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(compiler), "diff", "--name-only", "HEAD", "--", "hepta", "docs"],
                           check=True, capture_output=True, text=True).stdout.strip()
    if commit != PIN or dirty:
        raise ValueError("exact unmodified pinned HIA compiler required")
    now = time.perf_counter()
    sys.path.insert(0, str(compiler))
    try:
        verifier = importlib.import_module("hepta.hia_program")
        emitter = importlib.import_module("hepta.hia_program_native")
        assembly = importlib.import_module("hepta.hia_agent_assembly")
    finally:
        sys.path.remove(str(compiler))
    if Path(emitter.__file__).resolve().parent.parent != compiler:
        raise ValueError("another HIA compiler has already been imported")
    core = core_program()
    checked = verifier.verify_program(core)
    image = emitter.emit_program_machine(checked, foreign_buffer_exports=(("sparse_closure", EXTENT),))
    target = directory / "hcsn_sparse_closure_q24.so"
    receipt = emitter.compile_program_machine(image, program=checked, output=target, linker="ld")
    (directory / "hcsn_sparse_closure_q24.core.json").write_text(json.dumps(core, indent=2) + "\n")
    (directory / "hcsn_sparse_closure_q24.hepta").write_text(assembly.render_assembly(checked))
    identity = dict(schema="hepta.hcsn.sparse-threshold-closure.native-q24.v1", compiler_commit=commit,
                    core_sha256=checked.sha256, elf_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                    external_weights=True, semantic_rule_names_in_core=False, host_threshold=False,
                    host_fixed_point_loop=False, maximum_buffer_bytes=EXTENT,
                    build_seconds=time.perf_counter() - now, native_refinement_proved=False, build=receipt)
    (directory / "build.json").write_text(json.dumps(identity, indent=2) + "\n")
    return identity


class Kernel:
    def __init__(self, directory):
        directory = Path(directory)
        self.identity = json.loads((directory / "build.json").read_text())
        elf = directory / "hcsn_sparse_closure_q24.so"
        if hashlib.sha256(elf.read_bytes()).hexdigest() != self.identity["elf_sha256"]:
            raise ValueError("fused ELF digest mismatch")
        self.library = ctypes.CDLL(str(elf))
        self.library.sparse_closure.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                                               ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
                                               ctypes.c_size_t, ctypes.c_size_t]
        self.library.sparse_closure.restype = ctypes.c_uint64
        self.calls = []


@dataclass(frozen=True)
class PackedWeights:
    data: np.ndarray
    buffer: object
    digest: str


def pack(network):
    n, m = len(network.atoms), len(network.ground_rules)
    if not 1 <= n <= 20000 or not 1 <= m <= 200000:
        raise ValueError("finite fused profile capacity exceeded")
    pieces, offsets, total = [], [], 10
    for layer, expected_inputs, rows in ((network.conjunction, n, m), (network.conclusion, n + m, n)):
        if layer.inputs != expected_inputs or len(layer.bias) != rows or len(layer.row_ptr) != rows + 1:
            raise ValueError("invalid CSR layer dimensions")
        if len(layer.columns) != len(layer.values) or layer.row_ptr[0] != 0 or layer.row_ptr[-1] != len(layer.values):
            raise ValueError("invalid CSR storage")
        if np.any(np.diff(layer.row_ptr) < 0) or np.any(layer.columns < 0) or np.any(layer.columns >= expected_inputs):
            raise ValueError("invalid CSR offsets or input indices")
        for row in range(rows):
            _, values = layer.row(row)
            if (abs(int(layer.bias[row])) + sum(abs(int(v)) for v in values)) * Q >= 1 << 63:
                raise ValueError("fused Q24 accumulation lacks a signed-i64 bound")
        for part in (layer.row_ptr, layer.columns, layer.values, layer.bias):
            offsets.append(total)
            pieces.append(np.asarray(part, dtype="<i8"))
            total += len(part)
    header = np.asarray([n, m, *offsets], dtype="<i8")
    data = np.concatenate([header, *pieces])
    if data.nbytes > EXTENT:
        raise ValueError("external CSR payload exceeds declared native extent")
    raw = data.tobytes()
    immutable = np.frombuffer(raw, dtype="<i8")
    return PackedWeights(immutable, ctypes.create_string_buffer(raw, len(raw)), hashlib.sha256(raw).hexdigest())


class Executor:
    def __init__(self, network, kernel):
        self.network, self.kernel = network, kernel
        self.weights = pack(network)
        self.index = {atom: i for i, atom in enumerate(network.atoms)}
        self.sources = dict(zip(network.atoms, network.sources))

    def infer(self, facts, gates=(), *, capture_states=False, max_rounds=None):
        n, m = len(self.network.atoms), len(self.network.ground_rules)
        maximum = n + 1 if max_rounds is None else max_rounds
        if type(maximum) is not int or not 1 <= maximum <= n + 1:
            raise ValueError("round budget must be an integer in [1,N+1]")
        work = np.zeros(n * 2 + m, dtype="<i8")
        for atoms, source in ((facts, "input"), (gates, "temporal")):
            for atom in atoms:
                atom = tuple(atom)
                if self.sources.get(atom) != source:
                    raise ValueError("source or typed fact mismatch")
                work[self.index[atom]] = Q
        stride = n + 2 if capture_states else 2
        trace_bytes = (1 + maximum * stride) * 8
        if max(work.nbytes, trace_bytes) > EXTENT:
            raise ValueError("workspace or trace exceeds declared native extent")
        encoded = work.tobytes()
        workspace = ctypes.create_string_buffer(encoded, len(encoded))
        trace = ctypes.create_string_buffer(trace_bytes)
        status = int(self.kernel.library.sparse_closure(self.weights.buffer, self.weights.data.nbytes,
                                                       workspace, len(encoded), trace, trace_bytes, maximum, stride))
        returned = np.frombuffer(trace.raw, dtype="<i8")
        rounds = int(returned[0])
        record = dict(status=status, atoms=n, rules=m, rounds=rounds,
                      weights_sha256=self.weights.digest, input_sha256=hashlib.sha256(encoded).hexdigest(),
                      output_sha256=hashlib.sha256(workspace.raw).hexdigest(),
                      trace_sha256=hashlib.sha256(trace.raw[:(1 + rounds * stride) * 8]).hexdigest())
        self.kernel.calls.append(record)
        if status == 1:
            raise RuntimeError("native closure exhausted the declared round budget")
        if status != 0 or not 1 <= rounds <= maximum:
            raise ArithmeticError("native closure returned invalid status or round count")
        states = np.frombuffer(workspace.raw, dtype="<i8")[:n]
        if np.any((states != 0) & (states != Q)):
            raise ArithmeticError("native closure escaped the Boolean state domain")
        output = frozenset(self.network.atoms[i] for i in np.flatnonzero(states))
        traces = []
        for step in range(rounds):
            chunk = returned[1 + step * stride:1 + (step + 1) * stride]
            item = dict(round=step + 1, new_atoms=int(chunk[0]), active_rules=int(chunk[1]))
            if capture_states:
                item["state_q24"] = chunk[2:].tolist()
                item["state_sha256"] = hashlib.sha256(chunk[2:].tobytes()).hexdigest()
            traces.append(item)
        return output, traces
