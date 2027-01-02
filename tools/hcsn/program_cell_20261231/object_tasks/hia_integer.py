"""New weight-specialized HIA integer forward; not a recovered historical module.

The canonical numeric ProgramCell guard is a conjunction. Specialization lowers
its {-1,0,1} coefficients to integer masks, retaining first-match competition.
All task decisions execute in HIA-generated machine code. Python transports
state/event words, verifies identities, and decodes the packed integer result.
This bounded ABI accepts n+o+2*r <= 63, reserving UINT64_MAX as invalid input.
It does not execute the F32 geometric point head or grant action authority.
"""
from __future__ import annotations

import ctypes
import hashlib
import importlib
import inspect
import json
from pathlib import Path
import platform
import subprocess
import sys

from ..numeric import Step, Weights, _integer, _unique_object


PROFILE = "hepta.object-task.hia-integer-specialized.v1"
COMPILER_COMMIT = "dc7c2d68440cc030426054e19665b6f20a85290a"
INVALID = (1 << 64) - 1


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(raw):
    return json.loads(raw, object_pairs_hook=_unique_object)


def _validate(weights):
    if not isinstance(weights, Weights):
        raise TypeError("validated numeric Weights required")
    # Revalidate dataclass fields, including the conjunction bias invariant.
    checked = Weights.from_dict(weights.to_dict())
    if checked.state_width + checked.output_width + 2 * checked.rule_count > 63:
        raise ValueError("packed HIA profile requires n + o + 2*r <= 63")
    return checked


class _Assembly:
    def __init__(self):
        self.lines = []
        self.next_id = 0
        self.constants = {}

    def name(self):
        name = "v" + str(self.next_id)
        self.next_id += 1
        return name

    def op(self, typ, opcode, *args, attrs=None):
        name = self.name()
        suffix = " " + json.dumps(attrs, separators=(",", ":")) if attrs is not None else ""
        self.lines.append(f"  {name}:{typ} = {opcode}({','.join(args)}){suffix}")
        return name

    def const(self, value, typ="u64"):
        key = (typ, value)
        if key not in self.constants:
            self.constants[key] = self.op(typ, "const", attrs={"value": value})
        return self.constants[key]

    def block(self, name, params):
        self.constants = {}  # SSA values cannot leak between basic blocks.
        self.lines.append("block " + name + "(" + ",".join(f"{v}:{t}" for v, t in params) + ")")


def render_program(weights):
    """Return deterministic HIA source generated only from numeric parameters."""
    w = _validate(weights)
    n, e, o, r = w.state_width, w.event_width, w.output_width, w.rule_count
    a = _Assembly()
    state, event = a.name(), a.name()
    a.lines.extend([
        "hia-asm.v1 hepta.hia.program.v8 object_task_integer_specialized_v1",
        "exports(program_step)",
        f"fn program_step({state}:u64,{event}:u64) -> (u64) effects() entry(entry)",
    ])
    a.block("entry", [(state, "u64"), (event, "u64")])
    state_ok = a.op("bool", "compare.lt", state, a.const(1 << n))
    event_ok = a.op("bool", "compare.lt", event, a.const(e))
    valid = a.op("bool", "bool.and", state_ok, event_ok)
    a.lines.append(f"  branch {valid} calculate({state},{event}) invalid()")
    a.block("invalid", [])
    invalid = a.const(INVALID)
    a.lines.append(f"  ret({invalid})")
    state, event = a.name(), a.name()
    a.block("calculate", [(state, "u64"), (event, "u64")])
    zero = a.const(0)
    seen = a.const(False, "bool")
    state_output = state
    trace = zero
    state_mask = (1 << n) - 1
    for i in range(r):
        row = w.guard_weights[i * (n + e):(i + 1) * (n + e)]
        positive = sum(1 << j for j in range(n) if row[j] == 1)
        required = sum(1 << j for j in range(n) if row[j] != 0)
        selected_event = row[n:].index(1)
        masked = a.op("u64", "bit.and", state, a.const(required))
        state_matches = a.op("bool", "compare.eq", masked, a.const(positive))
        event_matches = a.op("bool", "compare.eq", event, a.const(selected_event))
        guard = a.op("bool", "bool.and", state_matches, event_matches)
        no_predecessor = a.op("bool", "bool.not", seen)
        active = a.op("bool", "bool.and", guard, no_predecessor)
        seen = a.op("bool", "bool.or", seen, guard)
        set_mask = sum(1 << j for j in range(n) if w.update_weights[j * r + i] == 1)
        clear_mask = sum(1 << j for j in range(n) if w.update_weights[j * r + i] == -1)
        output_mask = sum(1 << j for j in range(o) if w.output_weights[j * r + i] == 1)
        kept = a.op("u64", "bit.and", state, a.const(state_mask ^ clear_mask))
        candidate = a.op("u64", "bit.or", kept, a.const(set_mask | (output_mask << n)))
        state_output = a.op("u64", "select", active, candidate, state_output)
        guard_word = a.op("u64", "select", guard, a.const(1 << (n + o + i)), zero)
        active_word = a.op("u64", "select", active, a.const(1 << (n + o + r + i)), zero)
        trace = a.op("u64", "bit.or", trace, guard_word)
        trace = a.op("u64", "bit.or", trace, active_word)
    result = a.op("u64", "bit.or", state_output, trace)
    a.lines.extend([f"  ret({result})", "end", ""])
    return "\n".join(a.lines)


def _compiler(root):
    root = Path(root).resolve(strict=True)
    if subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() != COMPILER_COMMIT:
        raise ValueError("HIA compiler checkout is not the pinned commit")
    if subprocess.check_output(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"], text=True):
        raise ValueError("HIA compiler has modified tracked source")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    assembler = importlib.import_module("hepta.hia_agent_assembly")
    backend = importlib.import_module("hepta.hia_program_native")
    for module in (assembler, backend):
        if Path(inspect.getfile(module)).resolve().parent != root / "hepta":
            raise ValueError("another HIA checkout is already imported")
    return assembler, backend


def compile_kernel(weights, hepta_root, output_directory):
    """Compile to a fresh directory using verified HIA Core and native emitter."""
    w = _validate(weights)
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("this explicit ABI requires Linux x86-64")
    output = Path(output_directory).resolve()
    if output.exists():
        raise FileExistsError("HIA build destination must not already exist")
    assembler, backend = _compiler(hepta_root)
    output.mkdir(parents=True)
    source = render_program(w).encode("ascii")
    (output / "program.hepta").write_bytes(source)
    (output / "weights.json").write_bytes(w.canonical_bytes())
    checked = assembler.assemble_program(source)
    build = backend.build_program_machine(checked.as_dict(), output / "program.so")
    receipt = {
        "schema": PROFILE,
        "compiler_repository": "TrillionniumFoundation/Hepta",
        "compiler_commit": COMPILER_COMMIT,
        "compiler_implementation_sha256": backend._implementation_hash(),
        "assembler_sha256": _sha(Path(inspect.getfile(assembler)).read_bytes()),
        "generator_sha256": _sha(Path(__file__).read_bytes()),
        "numeric_sha256": _sha(Path(inspect.getfile(Weights)).read_bytes()),
        "weights_sha256": w.identity,
        "source_sha256": _sha(source),
        "artifact_sha256": _sha((output / "program.so").read_bytes()),
        "dimensions": {"state": w.state_width, "event": w.event_width, "output": w.output_width, "rules": w.rule_count},
        "abi": {"export": "program_step", "arguments": ["u64 state bitset", "u64 event index"],
                "result": "u64 packed low-to-high: state, output, guards, active",
                "invalid": INVALID, "packed_bits": w.state_width + w.output_width + 2 * w.rule_count},
        "claims": {"native_program_integer_forward": True, "whole_model_hia_native": False,
                   "selfhost_compiler_used": False, "original_missing_module_recovered": False,
                   "gpu_used": False, "action_authority_granted": False},
        "build": build,
    }
    if build.get("artifact_sha256") != receipt["artifact_sha256"]:
        raise ValueError("native build artifact identity mismatch")
    (output / "build.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


class NativeIntegerCell:
    """Cold runtime: weights/source/artifact identities checked before dlopen."""

    def __init__(self, build_directory):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("this explicit ABI requires Linux x86-64")
        directory = Path(build_directory).resolve(strict=True)
        receipt = _json((directory / "build.json").read_bytes())
        w = _validate(Weights.from_bytes((directory / "weights.json").read_bytes()))
        source = (directory / "program.hepta").read_bytes()
        library = directory / "program.so"
        expected_dimensions = {"state": w.state_width, "event": w.event_width, "output": w.output_width, "rules": w.rule_count}
        if (receipt.get("schema") != PROFILE or receipt.get("compiler_commit") != COMPILER_COMMIT
                or receipt.get("generator_sha256") != _sha(Path(__file__).read_bytes())
                or receipt.get("numeric_sha256") != _sha(Path(inspect.getfile(Weights)).read_bytes())
                or receipt.get("weights_sha256") != w.identity
                or receipt.get("dimensions") != expected_dimensions
                or source != render_program(w).encode("ascii")
                or receipt.get("source_sha256") != _sha(source)
                or receipt.get("artifact_sha256") != _sha(library.read_bytes())
                or receipt.get("build", {}).get("artifact_sha256") != receipt.get("artifact_sha256")):
            raise ValueError("HIA generator/weights/source/library identity mismatch")
        self.weights = w
        self.receipt = receipt
        self.library = ctypes.CDLL(str(library))
        self.entry = self.library.program_step
        self.entry.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
        self.entry.restype = ctypes.c_uint64
        self.calls = 0

    def forward(self, weights, state, event):
        if not isinstance(weights, Weights) or weights != self.weights:
            raise ValueError("specialized HIA artifact belongs to different weights")
        n, e, o, r = weights.state_width, weights.event_width, weights.output_width, weights.rule_count
        if not isinstance(state, (tuple, list)) or len(state) != n:
            raise ValueError("state shape mismatch")
        bits = tuple(_integer(v, 0, 1, "state") for v in state)
        event = _integer(event, 0, e - 1, "event")
        result = int(self.entry(sum(v << j for j, v in enumerate(bits)), event))
        self.calls += 1
        if result == INVALID or result >> (n + o + 2 * r):
            raise ValueError("HIA integer result violates its packed ABI")
        def take(offset, width):
            return tuple((result >> (offset + j)) & 1 for j in range(width))
        return Step(take(0, n), take(n, o), take(n + o, r), take(n + o + r, r))


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = compile_kernel(Weights.from_bytes(args.weights.read_bytes()), args.compiler, args.output)
    print(json.dumps({k: receipt[k] for k in ("schema", "weights_sha256", "source_sha256", "artifact_sha256", "abi")}, sort_keys=True))


if __name__ == "__main__":
    main()
