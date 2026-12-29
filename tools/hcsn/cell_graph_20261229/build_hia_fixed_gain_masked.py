"""Use an integer mask for the two fixed-gain coefficient selections.

The guarded six-word ABI, complete domain and all qualification inputs remain
fixed. This expression change does not establish native lowering refinement.
"""

import argparse
import json
from pathlib import Path

import build_hia_fixed_gain_guarded as guarded
from build_hia_fixed_gain_linear import encode, identity


SOURCE_BUILDER_SHA256 = "7aa794e4cf04489285144e11993177bf269a97d73ed2467b468d0104f7ccc7b2"
SOURCE_MANIFEST_SHA256 = "2827510a9f36d896ea67f6b3c36b98a2cfb54171ef0581d50d548f880ddc787a"
SOURCE_CORE_SHA256 = "1a2c78c9a69c2bb47dab4845024c58fd9322ceff57398ac68eb387d291fc053e"
SOURCE_INPUTS = guarded.SOURCE_INPUTS.with_name("hia_fixed_gain_guarded_inputs")
COPIED_INPUTS = guarded.COPIED_INPUTS


def core_program():
    if identity(Path(guarded.__file__).read_bytes())["sha256"] != SOURCE_BUILDER_SHA256:
        raise ValueError("guarded builder differs from the frozen source")
    program = guarded.core_program()
    if identity(encode(program))["sha256"] != SOURCE_CORE_SHA256:
        raise ValueError("guarded Core differs from the frozen source")
    operations = []

    def op(opcode, args, output):
        operations.append({"op": opcode, "args": args,
                           "out": [{"name": output, "type": "u64"}], "attrs": {}})

    for instruction in program["functions"][0]["blocks"][0]["ops"]:
        output = instruction["out"][0]["name"]
        if output == "mode_one":
            # mode<=1 is already checked. Mode 1 intentionally wraps to all ones.
            op("int.sub.wrap", ["zero", "mode"], "mode_mask")
        elif output in ("base_extra", "numerator_extra"):
            u, v = ("qx", "qy") if output == "base_extra" else ("rx", "ry")
            if instruction["op"] != "select" or instruction["args"] != ["mode_one", u, v]:
                raise ValueError("unexpected coefficient selection")
            op("bit.xor", [u, v], output + "_xor")
            op("bit.and", [output + "_xor", "mode_mask"], output + "_masked")
            op("bit.xor", [v, output + "_masked"], output)
        else:
            operations.append(instruction)
    if len(operations) != 57 or len(operations) > 64:
        raise ValueError("unexpected masked fixed-gain operation budget")
    program["module"] = "cell_fixed_gain_masked_v1"
    program["functions"][0]["blocks"][0]["ops"] = operations
    return program


def frozen_inputs(source):
    raw_manifest = (source / "SOURCE_MANIFEST.json").read_bytes()
    if identity(raw_manifest)["sha256"] != SOURCE_MANIFEST_SHA256:
        raise ValueError("source input manifest differs from the frozen guarded candidate")
    manifest = json.loads(raw_manifest)
    documents = {}
    for name, expected in manifest["files"].items():
        data = (source / name).read_bytes()
        if identity(data) != expected:
            raise ValueError("source input identity mismatch: " + name)
        documents[name] = data
    if identity(documents["fixed_gain_guarded.core.json"])["sha256"] != SOURCE_CORE_SHA256:
        raise ValueError("source Core identity mismatch")
    return documents, manifest


def build(output, source=SOURCE_INPUTS):
    program = core_program()
    source_documents, source_manifest = frozen_inputs(source)
    documents = {name: source_documents[name] for name in COPIED_INPUTS}
    documents["fixed_gain_masked.core.json"] = encode(program)
    output.mkdir(parents=True, exist_ok=False)
    for name, data in documents.items():
        (output / name).write_bytes(data)
    manifest = {
        "schema": "hepta.cell.fixed-gain-masked-hia-inputs.v1",
        "files": {name: identity(data) for name, data in documents.items()},
        "builder_sha256": identity(Path(__file__).read_bytes())["sha256"],
        "source_builder_sha256": SOURCE_BUILDER_SHA256,
        "source_manifest_sha256": SOURCE_MANIFEST_SHA256,
        "source_core_sha256": SOURCE_CORE_SHA256,
        "operation_count": len(program["functions"][0]["blocks"][0]["ops"]),
        "parameter_words": len(program["functions"][0]["params"]),
        "case_counts": source_manifest["case_counts"],
        "byte_identical_inputs": list(COPIED_INPUTS),
        "mask_expression": "(0-mode) modulo 2^64; guard requires mode in {0,1}",
        "coefficient_selects_replaced": 2,
        "carry_selects_preserved": 6,
        "scope": "integer-mask coefficient selection only; all four original claims remain required",
    }
    (output / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-inputs", type=Path, default=SOURCE_INPUTS)
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.source_inputs), indent=2))
