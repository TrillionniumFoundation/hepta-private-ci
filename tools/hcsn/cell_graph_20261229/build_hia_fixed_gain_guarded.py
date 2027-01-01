"""Remove unreachable add-overflow traps after the fixed-gain domain guards.

The six-word ABI, all checked-subtract guards and the frozen workload remain
unchanged. Core equivalence does not establish independent native refinement.
"""

import argparse
import json
from pathlib import Path

import build_hia_fixed_gain_linear as linear


SOURCE_BUILDER_SHA256 = "38b617086546fd6f0899c19333f497e3db2896a27a3d0ad166942e3fe55d85a4"
SOURCE_MANIFEST_SHA256 = "4fcdc22b3ddad80a1c6d1089bb5f71af5004a2e2345fb79ad4c08caf3bc3803d"
SOURCE_CORE_SHA256 = "202f456a77b6592eab844bbd43eda33fe83f2a8f8c6ab7670bcb39eb9de0fd4f"
SOURCE_INPUTS = linear.SOURCE_INPUTS.with_name("hia_fixed_gain_linear_inputs")
COPIED_INPUTS = linear.COPIED_INPUTS
DOMINATING_GUARDS = ("check_x", "check_y", "check_qx", "check_qy", "check_mode",
                     "check_noise", "rx", "check_rx", "ry", "check_ry")
# Each exact integer sum is nonnegative and bounded before reduction modulo 2^64.
ADDITION_BOUNDS = {
    "base_common": 2684354555, "base": 3221225466,
    "numerator_common": 35, "numerator": 42,
    "carry_1": 2, "carry_2": 3, "carry_3": 4, "carry_4": 5, "carry_5": 6,
    "rounded": 3221225472, "answer": 4294967295,
}


def core_program():
    if linear.identity(Path(linear.__file__).read_bytes())["sha256"] != SOURCE_BUILDER_SHA256:
        raise ValueError("linear builder differs from the frozen source")
    program = linear.core_program()
    if linear.identity(linear.encode(program))["sha256"] != SOURCE_CORE_SHA256:
        raise ValueError("linear Core differs from the frozen source")
    operations = program["functions"][0]["blocks"][0]["ops"]
    seen_guards = []
    replaced = []
    for instruction in operations:
        output = instruction["out"][0]["name"]
        if output in DOMINATING_GUARDS:
            if instruction["op"] != "int.sub.checked":
                raise ValueError("domain guard lost its trap effect")
            seen_guards.append(output)
        if instruction["op"] == "int.add.checked":
            if tuple(seen_guards) != DOMINATING_GUARDS or output not in ADDITION_BOUNDS:
                raise ValueError("checked addition lacks the frozen dominance proof")
            instruction["op"] = "int.add.wrap"
            replaced.append(output)
    if tuple(replaced) != tuple(ADDITION_BOUNDS) or len(operations) != 53:
        raise ValueError("unexpected guarded fixed-gain transformation")
    program["module"] = "cell_fixed_gain_guarded_v1"
    return program


def frozen_inputs(source):
    raw_manifest = (source / "SOURCE_MANIFEST.json").read_bytes()
    if linear.identity(raw_manifest)["sha256"] != SOURCE_MANIFEST_SHA256:
        raise ValueError("source input manifest differs from the frozen linear candidate")
    manifest = json.loads(raw_manifest)
    documents = {}
    for name, expected in manifest["files"].items():
        data = (source / name).read_bytes()
        if linear.identity(data) != expected:
            raise ValueError("source input identity mismatch: " + name)
        documents[name] = data
    if linear.identity(documents["fixed_gain_linear.core.json"])["sha256"] != SOURCE_CORE_SHA256:
        raise ValueError("source Core identity mismatch")
    return documents, manifest


def build(output, source=SOURCE_INPUTS):
    program = core_program()
    source_documents, source_manifest = frozen_inputs(source)
    documents = {name: source_documents[name] for name in COPIED_INPUTS}
    documents["fixed_gain_guarded.core.json"] = linear.encode(program)
    output.mkdir(parents=True, exist_ok=False)
    for name, data in documents.items():
        (output / name).write_bytes(data)
    manifest = {
        "schema": "hepta.cell.fixed-gain-guarded-hia-inputs.v1",
        "files": {name: linear.identity(data) for name, data in documents.items()},
        "builder_sha256": linear.identity(Path(__file__).read_bytes())["sha256"],
        "source_builder_sha256": SOURCE_BUILDER_SHA256,
        "source_manifest_sha256": SOURCE_MANIFEST_SHA256,
        "source_core_sha256": SOURCE_CORE_SHA256,
        "operation_count": len(program["functions"][0]["blocks"][0]["ops"]),
        "parameter_words": len(program["functions"][0]["params"]),
        "case_counts": source_manifest["case_counts"],
        "byte_identical_inputs": list(COPIED_INPUTS),
        "dominating_checked_guards": list(DOMINATING_GUARDS),
        "exact_addition_upper_bounds": ADDITION_BOUNDS,
        "scope": "unreachable add-overflow traps removed only; all four original claims remain required",
    }
    (output / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-inputs", type=Path, default=SOURCE_INPUTS)
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.source_inputs), indent=2))
