"""Build an equivalent fixed-gain Core using only constant-factor products.

The six-word ABI, guards, rounding and workload stay fixed. This candidate
changes expression structure; it does not establish native refinement.
"""

import argparse
import hashlib
import json
from pathlib import Path

import build_hia_fixed_gain as original


SOURCE_BUILDER_SHA256 = "a43b05618b52ddd7dd8b110bb7b519a5dd8b3884de9534412a98d022cd5114d5"
SOURCE_MANIFEST_SHA256 = "b8413aa63bf84bc08cda39deacc4ed7e6ab2848e41fdf5879dd39759265cbd5a"
SOURCE_INPUTS = (Path(__file__).resolve().parents[3] / "research" /
                 "cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_inputs")
COPIED_INPUTS = ("workload.json", "objective.json", "cost_policy.json", "CONTRACT.json")


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def core_program():
    if identity(Path(original.__file__).read_bytes())["sha256"] != SOURCE_BUILDER_SHA256:
        raise ValueError("original builder differs from the frozen source")
    program = original.core_program()
    operations = []

    def op(opcode, args, output, typ="u64"):
        operations.append({"op": opcode, "args": args,
                           "out": [{"name": output, "type": typ}], "attrs": {}})

    replaced = {"b", "left_base", "right_base", "left_remainder", "right_remainder"}
    for instruction in program["functions"][0]["blocks"][0]["ops"]:
        output = instruction["out"][0]["name"]
        if output == "a":
            # The unchanged mode guard already limits this u64 to 0 or 1.
            op("compare.gt", ["mode", "zero"], "mode_one", "bool")
        elif output in replaced:
            continue
        elif output in ("base", "numerator"):
            x, y = ("qx", "qy") if output == "base" else ("rx", "ry")
            # 4*x + y + select(mode == 1, x, y) is 4*x+2*y or 5*x+y.
            # All witnesses/residues are checked before these operations.
            op("int.mul.wrap", ["four", x], x + "_times_four")
            op("int.add.checked", [x + "_times_four", y], output + "_common")
            op("select", ["mode_one", x, y], output + "_extra")
            op("int.add.checked", [output + "_common", output + "_extra"], output)
        else:
            operations.append(instruction)
    if len(operations) != 53 or len(operations) > 64:
        raise ValueError("unexpected linear fixed-gain operation budget")
    program["module"] = "cell_fixed_gain_linear_v1"
    program["functions"][0]["blocks"][0]["ops"] = operations
    return program


def frozen_inputs(source):
    raw_manifest = (source / "SOURCE_MANIFEST.json").read_bytes()
    if identity(raw_manifest)["sha256"] != SOURCE_MANIFEST_SHA256:
        raise ValueError("source input manifest differs from the frozen baseline")
    manifest = json.loads(raw_manifest)
    documents = {}
    for name, expected in manifest["files"].items():
        data = (source / name).read_bytes()
        if identity(data) != expected:
            raise ValueError("source input identity mismatch: " + name)
        documents[name] = data
    if documents["fixed_gain.core.json"] != encode(original.core_program()):
        raise ValueError("frozen Core differs from its original builder")
    return documents, manifest


def build(output, source=SOURCE_INPUTS):
    program = core_program()
    source_documents, source_manifest = frozen_inputs(source)
    documents = {name: source_documents[name] for name in COPIED_INPUTS}
    documents["fixed_gain_linear.core.json"] = encode(program)
    output.mkdir(parents=True, exist_ok=False)
    for name, data in documents.items():
        (output / name).write_bytes(data)
    manifest = {
        "schema": "hepta.cell.fixed-gain-linear-hia-inputs.v1",
        "files": {name: identity(data) for name, data in documents.items()},
        "builder_sha256": identity(Path(__file__).read_bytes())["sha256"],
        "source_builder_sha256": SOURCE_BUILDER_SHA256,
        "source_manifest_sha256": SOURCE_MANIFEST_SHA256,
        "source_core_sha256": source_manifest["files"]["fixed_gain.core.json"]["sha256"],
        "operation_count": len(program["functions"][0]["blocks"][0]["ops"]),
        "parameter_words": len(original.PARAMETERS),
        "case_counts": source_manifest["case_counts"],
        "byte_identical_inputs": list(COPIED_INPUTS),
        "scope": "expression restructuring only; all four original qualification claims remain required",
    }
    (output / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-inputs", type=Path, default=SOURCE_INPUTS)
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.source_inputs), indent=2))
