"""Exact f1/f3 slices and internal buffer-descriptor ABI in the retained image."""
from .hia_safe_core import require
from .hia_affine_leaf_binding import bind_retained_affine, digest

PROFILE = "hia.affine-retained-flat.buffer-words.x86_64.v1"
SCHEMA = "hepta.hia.affine-buffer-word-validation.v1"
SUBJECTS = {
    "f1": {"range": [8483, 9406], "text_sha256":
        "da8fadfa4a594772de4b9369b76072237c9b13928845c60b9311a49c099bac2a",
        "types": ["readbuf", "u64"], "operations": 13,
        "backedge": [895, 226], "header_index": "v6", "index_slot": -128,
        "byte_site": 592, "byte_opcode": "0fb600", "imul_site": 647},
    "f3": {"range": [10329, 11252], "text_sha256":
        "6f5246a9414f45ebe11077d6151c5a624cdb93f579bb011c58178430af04685e",
        "types": ["mutbuf", "u64", "u64"], "operations": 14,
        "backedge": [878, 240], "header_index": "v7", "index_slot": -144,
        "byte_site": 646, "byte_opcode": "8810", "imul_site": None},
}
LIMITS = {
    "functions": 2, "function_bytes": 923, "source_blocks": 4,
    "source_operations": 14, "backedges": 8, "decoded_instructions": 256,
    "core_processed_blocks": 64, "core_processed_operations": 256,
    "core_popped_states": 128, "machine_steps": 4096, "machine_states": 128,
    "private_stack_bytes": 4096, "argument_table_bytes": 48,
    "result_table_bytes": 8, "word_bits": 64, "memory_byte_bits": 8,
    "main_queries": 14, "negative_queries": 4, "query_bytes_each": 1048576,
    "timeout_ms": 60000, "solver_version": "4.15.4",
}
OPS = frozenset(("const", "compare.lt", "int.add.wrap", "int.mul.wrap",
    "int.cast", "buffer.load", "buffer.store", "int.shl.checked",
    "int.shr.checked", "bit.and", "bit.or"))


def buffer_profile(fn):
    name = fn["name"]
    require(name in SUBJECTS, "unselected buffer function")
    subject = SUBJECTS[name]
    require([p["type"] for p in fn["params"]] == subject["types"]
            and fn["returns"] == ["u64"] and fn["entry"] == "b0",
            "exact buffer-word signature")
    blocks = {block["id"]: block for block in fn["blocks"]}
    require(list(blocks) == ["b0", "b1", "b2", "b3"]
            and sum(len(b["ops"]) for b in blocks.values()) == subject["operations"],
            "exact four-block buffer-word Core")
    for ident, block in blocks.items():
        for ins in block["ops"]:
            require(ins["op"] in OPS, "buffer-word operation inventory")
            if ins["op"] == "buffer.store":
                require(name == "f3" and not ins["out"], "store has no Core result")
            else:
                require(len(ins["out"]) == 1
                        and ins["out"][0]["type"] in ("u8", "u64", "usize", "bool"),
                        "scalar Core operation result")
            require(ins["op"] != "int.cast" or ins["attrs"]["mode"] == "wrap",
                    "only the actual wrapping casts")
        term = block["term"]
        expected = {"b0": "jump", "b1": "branch", "b2": "jump", "b3": "ret"}[ident]
        require(term["op"] == expected, "exact buffer-word terminator")
        if ident in ("b0", "b2"):
            require(term["target"] == "b1", "exact counted Core backedge")
        elif ident == "b1":
            require(term["then"]["target"] == "b2" and term["else"]["target"] == "b3",
                    "exact loop split")
    return blocks


def bind_buffer_words(payload, checkpoint):
    checked, _, compiler_pins = bind_retained_affine(payload, checkpoint)
    selected = {}
    for fn in checked.as_dict()["functions"]:
        name = fn["name"]
        if name not in SUBJECTS:
            continue
        checkpoint()
        subject = SUBJECTS[name]
        lo, hi = subject["range"]
        text = payload["image"][lo:hi]
        require(len(text) == LIMITS["function_bytes"]
                and digest(text) == subject["text_sha256"], "retained buffer body")
        require(text.startswith(bytes.fromhex("554889e54881ece0030000488b0424"))
                and text.endswith(bytes.fromhex("c9c3")), "exact 992-byte private frame")
        at = subject["byte_site"]
        opcode = bytes.fromhex(subject["byte_opcode"])
        require(text[at:at+len(opcode)] == opcode, "exact byte-memory instruction")
        selected[name] = {"function": fn, "blocks": buffer_profile(fn),
                          "text": text, "subject": dict(subject)}
    require(list(selected) == ["f1", "f3"], "two selected buffer bodies")
    checkpoint()
    return checked, selected, compiler_pins
