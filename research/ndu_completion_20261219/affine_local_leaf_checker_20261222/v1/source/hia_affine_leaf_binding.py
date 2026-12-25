"""Bind only three local integer bodies in one retained flat affine image."""
from hashlib import sha256
import json
import os

from .hia_agent_assembly import assemble_program
from .hia_safe_core import SafeCoreRejected, require

PROFILE = "hia.affine-retained-flat.local-integer-leaves.x86_64.v1"
SCHEMA = "hepta.hia.affine-local-leaf-validation.v1"
COMPILER = "d3e2c90173cf733e42b299d0c4274df4b593a12f"
GENERATION = "bfd603dd2b40974d2083b567b4295fb3975938da8435dd636514fc197c485de0"
SOURCE = "cf68384259202610de61344d2d19ac146fa882b2c2e84b45f4cf2be132319a7f"
IMAGE = "01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742"
PINS = {
    "source": (29964, SOURCE),
    "image": (35798, IMAGE),
    "manifest": (701, "e6d9b978301d2aeac3a1c81c25a0b882038b2d09d86bfd2ae906420f57dc57ab"),
    "compile_receipt": (1700, "b53ca52b6a380863e85d733cf29b74b478d7e9099b7cf6ee223d56f246a3a28d"),
    "qualification_result": (109970, "590d266add74819f248584a86a27680353cf751728213d2a7cfbed7d97444df0"),
    "build": (127307, "ba0524887b2276f4d7ec622f495013d52de9f17f2d3a8accbd601c20536c1f2a"),
}
LEAVES = {
    "f4": (11252, 11431, 1, "bool", 688,
           "5abc6fc54513c39632d3694f63e079693af933cc7ef058695f16deee582c2c30"),
    "f6": (12809, 13576, 2, "u64", 992,
           "0d4a4c8b2dd9151925537f76d0561cf92d9b71ca2a82021f2bdad94e5917314c"),
    "f11": (20076, 23309, 3, "u64", 2288,
            "c2494c80a94b01bdbaa6b353f5355974de3fa693f65bd0b924de120372f3f689"),
}
LIMITS = {
    "input_files": 6, "input_bytes": 305440, "full_image_bytes": 35798,
    "selected_functions": 3, "leaf_text_bytes": 4096,
    "blocks_per_leaf": 16, "operations_per_leaf": 80,
    "decoded_instructions_per_leaf": 1024,
    "core_paths_per_leaf": 1024, "executed_core_operations_per_leaf": 8192,
    "machine_paths_per_leaf": 4096,
    "machine_steps_per_leaf": 65536, "private_stack_bytes": 4096,
    "argument_table_bytes": 48, "result_table_bytes": 8,
    "word_bits": 64, "memory_byte_bits": 8,
    "queries": 15, "query_bytes_each": 1048576,
    "proof_output_bytes": 18874368, "proof_output_files": 40,
    "timeout_ms": 60000, "solver_version": "4.15.4",
}
LEAF_OPS = frozenset({
    "const", "int.add.wrap", "int.sub.wrap", "bit.and", "bit.or",
    "bool.and", "bool.or", "int.shl.checked", "int.shr.checked",
    "compare.eq", "compare.ne", "compare.lt", "compare.gt",
    "compare.ge", "select",
})


def digest(raw):
    return sha256(raw).hexdigest()


def reference_only_environment():
    # Refuse a selected native parser/hash/policy. Do not change any selector.
    require(not any(k.startswith("HEPTA_HIA_") for k in os.environ),
            "local leaf checking requires unselected reference Core interfaces")


def local_profile(fn):
    name = fn["name"]
    require(name in LEAVES, "unselected local function")
    start, end, arity, result, frame, leaf_hash = LEAVES[name]
    require([p["type"] for p in fn["params"]] == ["u64"] * arity
            and fn["returns"] == [result], "local function signature")
    require(set(fn["effects"]) <= {"read", "write", "trap"},
            "local function effects")
    blocks = {b["id"]: b for b in fn["blocks"]}
    require(len(blocks) == len(fn["blocks"]) <= 16
            and sum(len(b["ops"]) for b in blocks.values()) <= 80,
            "local Core size")
    for block in blocks.values():
        require(all(p["type"] in {"u64", "bool"} for p in block["params"]),
                "local block parameter type")
        for op in block["ops"]:
            require(op["op"] in LEAF_OPS and len(op["out"]) == 1
                    and op["out"][0]["type"] in {"u64", "bool"},
                    "local operation outside frozen scalar domain")
    visiting, done = set(), set()

    def visit(ident):
        require(ident in blocks and ident not in visiting,
                "local cycle or missing block")
        if ident in done:
            return
        visiting.add(ident)
        term = blocks[ident]["term"]
        require(term["op"] in {"ret", "jump", "branch"},
                "local terminator")
        edges = [term] if term["op"] == "jump" else (
            [term["then"], term["else"]] if term["op"] == "branch" else [])
        for edge in edges:
            visit(edge["target"])
        visiting.remove(ident)
        done.add(ident)

    for ident in blocks:
        visit(ident)
    return blocks


def bind_retained_affine(payload, checkpoint):
    require(type(payload) is dict and set(payload) == set(PINS),
            "exact six retained inputs required")
    total = 0
    for role, (size, expected) in PINS.items():
        checkpoint()
        raw = payload[role]
        require(type(raw) is bytes and len(raw) == size and digest(raw) == expected,
                "retained input identity: " + role)
        total += len(raw)
    require(total == LIMITS["input_bytes"], "retained input total")
    manifest = json.loads(payload["manifest"])
    receipt = json.loads(payload["compile_receipt"])
    actual = json.loads(payload["qualification_result"])
    build = json.loads(payload["build"])
    require(build["compile_receipt"] == receipt
            and build["compiler_dependency"]["commit"] == COMPILER
            and build["compiler_dependency"]["tree"] == "8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49"
            and len(build["compiler_dependency"]["files"]) == 1080,
            "actual complete compiler dependency binding")
    require(manifest["compiler_commit"] == COMPILER
            and manifest["compiler_sha256"] == GENERATION
            and manifest["source_sha256"] == SOURCE
            and manifest["image_sha256"] == IMAGE
            and manifest["standalone"] is None, "actual flat manifest")
    require(receipt["status"] == "returned"
            and type(receipt["abi_status"]) is int and receipt["abi_status"] == 0
            and receipt["source_unchanged"] is True
            and receipt["forbidden_compiler_modules_loaded"] == []
            and receipt["artifact_sha256"] == GENERATION
            and receipt["input_sha256"] == SOURCE
            and receipt["produced_bytes"] == 35798
            and receipt["produced_sha256"] == IMAGE, "actual compiler receipt")
    require(actual["passed"] is True and actual["complete"] is True
            and actual["first_error"] is None
            and actual["source_before_after_equal"] is True
            and actual["compiler_before_after_equal"] is True
            and actual["production_adopted"] is False,
            "original finite qualification provenance")
    reference_only_environment()
    checkpoint()
    checked = assemble_program(payload["source"])
    checkpoint()
    doc = checked.as_dict()
    require(checked.structured_bytes is None
            and [f["name"] for f in doc["functions"]] ==
                ["f" + str(i) for i in range(15)],
            "complete original primitive Core")
    selected = {}
    for fn in doc["functions"]:
        if fn["name"] not in LEAVES:
            continue
        start, end, arity, result, frame, expected = LEAVES[fn["name"]]
        text = payload["image"][start:end]
        require(len(text) <= 4096 and digest(text) == expected,
                "fixed local image range")
        prefix = b"\x55\x48\x89\xe5\x48\x81\xec" + frame.to_bytes(4, "little")
        require(text.startswith(prefix + b"\x48\x8b\x04\x24")
                and text.endswith(b"\xc9\xc3"), "private leaf entry/exit bytes")
        selected[fn["name"]] = {
            "function": fn, "blocks": local_profile(fn), "text": text,
            "range": [start, end], "text_sha256": expected, "frame_bytes": frame,
        }
    require(tuple(selected) == ("f4", "f6", "f11"), "local inventory order")
    checkpoint()
    return checked, selected, build["compiler_dependency"]["files"]
