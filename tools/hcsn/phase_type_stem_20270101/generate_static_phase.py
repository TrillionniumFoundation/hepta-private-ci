"""Generate the static borrowed-buffer Phase module without running its kernel.

Run from the repository root with:
  python -m tools.hcsn.phase_type_stem_20270101.generate_static_phase
Fifteen scalar/guard functions and the f0 adapter remain byte-identical.
Five four-result helper functions are mechanically inlined into phase_full_step
for the locked selfhost three-result limit, without changing arithmetic.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re

from .native_full_codegen import generate_source
from .native_full_ssa import Function
from .static_phase_lowering import INLINE, Lowering, VARIABLE


FROZEN_FULL_SHA256 = "a5eac67ed9bea91ec3b8a81b0a7c073babc7213a6511b505d4b55eac98f252b1"
GENERATOR_INPUTS = {
    "native_full_codegen.py": "ed89439e70370bc713545f4afcb781884a33643cbf73367aa2d93c7e6b45004a",
    "native_full_math.py": "8c8979a75252b8e6506f9a20a6c4d7ee80a7f1e45d1b52989472097a47a1a4dd",
    "native_full_ssa.py": "b9328ee9aae164205fd24b6164141e43646cf3d3b4582928ca4a8638e40c5b9d",
    "phase_step.hepta": "ff8b0e022ae146dbf08920e39cf7c48ba4ebbc869c8f087525b2775b52277172",
}
HEADER = "hia-asm.v1 hepta.hia.program.v9 neuron_phase_belief"


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def entry_source():
    """No caller bytes are written until the frozen kernel accepts its input."""
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], ["u32"])
    source, output, workspace = f.args
    source_len = f.op("buffer.len", [source], ["usize"])
    workspace_len = f.op("buffer.len", [workspace], ["usize"])
    shape = f.both([
        f.compare("eq", source_len, f.const(200, "usize")),
        f.compare("eq", workspace_len, f.const(0, "usize")),
    ])
    f.branch(shape, "capacity", [source, output], "invalid_request")
    f.block("invalid_request")
    f.ret([f.const(0xFFFFFFFF, "u32")])
    source, output = f.block("capacity", ["readbuf", "mutbuf"])
    output_len = f.op("buffer.len", [output], ["usize"])
    short = f.compare("lt", output_len, f.const(72, "usize"))
    f.branch(short, "insufficient", [], "exact", [source, output, output_len])
    f.block("insufficient")
    f.ret([f.const(0xFFFFFFFE, "u32")])
    source, output, output_len = f.block("exact", ["readbuf", "mutbuf", "usize"])
    exact = f.compare("eq", output_len, f.const(72, "usize"))
    f.branch(exact, "run", [source, output], "invalid_request")
    source, output = f.block("run", ["readbuf", "mutbuf"])
    status = f.call("phase_full_step", [source, output], typ="u32")
    f.branch(f.compare("eq", status, f.const(0, "u32")),
             "success", [], "rejected", [status])
    f.block("success")
    f.ret([f.const(72, "u32")])
    status, = f.block("rejected", ["u32"])
    f.branch(f.compare("le", status, f.const(2, "u32")),
             "invalid_request", [], "invalid_result")
    f.block("invalid_result")
    f.ret([f.const(0xFFFFFFFC, "u32")])
    return f.text()


def function_bodies(source):
    """Extract exact whole-function bytes, including the trailing newline."""
    bodies = {}
    for match in re.finditer(rb"^fn ([^(]+)\([^\n]*\n.*?^end\n", source, re.M | re.S):
        name = match.group(1).decode("ascii")
        if name in bodies:
            raise ValueError("duplicate function: " + name)
        bodies[name] = match.group(0)
    return bodies


def generate():
    root = Path(__file__).resolve().parent
    for name, expected in GENERATOR_INPUTS.items():
        if sha256((root / name).read_bytes()) != expected:
            raise ValueError("frozen generator input changed: " + name)
    original = generate_source().encode("ascii")
    if sha256(original) != FROZEN_FULL_SHA256:
        raise ValueError("the regenerated full numerical profile changed")
    adapter = entry_source().encode("ascii")
    old_functions = function_bodies(original)
    retained = {name: raw for name, raw in old_functions.items()
                if name not in INLINE | {"phase_full_step"}}
    if len(old_functions) != 21 or len(retained) != 15:
        raise ValueError("unexpected frozen function inventory")
    lowered, instances, mapping = Lowering(old_functions).generate()
    for row in mapping:
        if row["kind"] == "copied_instruction":
            renamed = VARIABLE.sub(lambda match: row["ssa"][match[0]], row["source"])
            if renamed != row["target"]:
                raise ValueError("a copied instruction changed beyond SSA names")
    source = (HEADER.encode("ascii") + b"\n" + adapter
              + b"".join(retained.values()) + lowered.encode("ascii"))
    new_functions = function_bodies(source)
    if list(new_functions) != ["f0", *retained, "phase_full_step"]:
        raise ValueError("unexpected lowered function inventory")
    if any(new_functions[name] != raw for name, raw in retained.items()):
        raise ValueError("a retained numerical function changed")
    manifest = {
        "schema": "hepta.hcsn.phase.static-source-generation.v2",
        "module": "neuron_phase_belief",
        "entry_profile": "borrowed-buffers-u32-v1",
        "numerical_source_sha256": sha256(original),
        "source_sha256": sha256(source),
        "adapter_sha256": sha256(adapter),
        "generator_inputs": GENERATOR_INPUTS,
        "retained_functions": [
            {"name": name, "sha256": sha256(raw), "bytes": len(raw),
             "lines": raw.count(b"\n"), "byte_identical": True}
            for name, raw in retained.items()
        ],
        "inlined_functions": sorted(INLINE),
        "replaced_entry": "phase_full_step",
        "copied_instruction_count": sum(row["kind"] == "copied_instruction" for row in mapping),
        "all_copied_instructions_equal_modulo_ssa_names": True,
        "instances": instances,
        "native_execution": False,
        "compiler_qualification": "pending isolated pinned B3 compilation and full gates",
    }
    manifest["instruction_mapping"] = mapping
    return source, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("hia/neuron_phase_belief.hepta"))
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--mapping", type=Path)
    args = parser.parse_args()
    source, manifest = generate()
    mapping = manifest.pop("instruction_mapping")
    if args.mapping:
        args.mapping.parent.mkdir(parents=True, exist_ok=True)
        args.mapping.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n"
                                        for row in mapping), encoding="utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(source)
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
