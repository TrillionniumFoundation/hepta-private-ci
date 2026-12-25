"""One complete fixed bit-length function, with one bounded backedge."""
from hashlib import sha256
import re

from .hia_safe_core import require
from .hia_affine_leaf_binding import bind_retained_affine

PROFILE = "hia.affine-retained-flat.full-f10-loop.x86_64.v1"
SCHEMA = "hepta.hia.affine-f10-loop-validation.v1"
START, END, FRAME = 19648, 20076, 784
TEXT_SHA = "43f285762ec5c7a88889f60e91fca897709f56cf6e79f17453dcea4eea873668"
FUNCTION_SHA = "9446be229d91807674b1a0953fe12de82f153f94b552e78729cc6cd0e20cf83b"
LIMITS = {
    "full_image_bytes":35798, "function_bytes":428, "function_arity":1,
    "source_blocks":4, "source_operations":6, "backedge_traversals":64,
    "machine_header":114, "machine_backedge":400,
    "decoded_instructions":128, "core_processed_blocks":512,
    "core_processed_operations":2048, "machine_paths":256,
    "machine_steps":16384, "private_stack_bytes":4096,
    "argument_table_bytes":16, "result_table_bytes":8,
    "word_bits":64, "memory_byte_bits":8,
    "queries":7, "query_bytes_each":1048576, "timeout_ms":60000,
}
EDGES = {
    109:("jmp",(114,)), 171:("jcc",(4,238)), 233:("jmp",(271,)),
    266:("jmp",(405,)), 306:("jcc",(2,310)), 400:("jmp",(114,)),
}
CORE_EDGES = {
    "b0":("jump",("b1",)), "b1":("branch",("b2","b3")),
    "b2":("jump",("b1",)), "b3":("ret",()),
}
NAMES = ("v0","v1","v2","v3","v4","v5","v6","v7","v10","v11","v12","v9")


def bind_f10(payload, checkpoint):
    checked, _leaves, compiler_pins = bind_retained_affine(payload, checkpoint)
    functions = checked.as_dict()["functions"]
    fn = next(f for f in functions if f["name"] == "f10")
    require(fn["entry"] == "b0" and fn["params"] == [{"name":"v0","type":"u64"}]
            and fn["returns"] == ["u64"], "fixed f10 signature")
    source = payload["source"].decode("utf-8")
    begin = source.index("fn f10(")
    finish = source.index("fn f11(",begin)
    original = source[begin:finish]
    require(sha256(original.encode()).hexdigest() == FUNCTION_SHA, "complete fixed f10 source")
    names = list(dict.fromkeys(re.findall(r"\bv[0-9]+\b",original)))
    require(tuple(names) == NAMES and (len(names)+1)*16+576 == FRAME,
            "f10 actual first-encounter private slots")
    blocks = {b["id"]:b for b in fn["blocks"]}
    require(tuple(blocks) == ("b0","b1","b2","b3")
            and sum(len(b["ops"]) for b in blocks.values()) == 6, "complete f10 Core inventory")
    allowed = {"const","compare.ne","int.shr.checked","int.add.wrap"}
    for ident,block in blocks.items():
        checkpoint()
        require(all(p["type"] == "u64" for p in block["params"]), "f10 parameter word type")
        for operation in block["ops"]:
            require(operation["op"] in allowed and len(operation["out"]) == 1
                    and operation["out"][0]["type"] in {"u64","bool"}, "f10 operation shape")
        term = block["term"]
        targets = (() if term["op"] == "ret" else
                   (term["target"],) if term["op"] == "jump" else
                   (term["then"]["target"],term["else"]["target"]))
        require((term["op"],targets) == CORE_EDGES[ident], "fixed f10 Core edges")
    require([p["name"] for p in blocks["b1"]["params"]] == ["v2","v3"]
            and blocks["b2"]["term"]["args"] == ["v11","v12"], "f10 loop live state")
    raw = payload["image"][START:END]
    require(len(raw) == 428 and sha256(raw).hexdigest() == TEXT_SHA, "fixed complete f10 image")
    require(raw.startswith(b"\x55\x48\x89\xe5\x48\x81\xec"+FRAME.to_bytes(4,"little")
                           +b"\x48\x8b\x04\x24")
            and raw.endswith(b"\xc9\xc3"), "f10 actual private prologue/epilogue")
    checkpoint()
    return checked, {"function":fn,"blocks":blocks,"text":raw,"range":[START,END],
                     "frame_bytes":FRAME,"text_sha256":TEXT_SHA,
                     "source_sha256":FUNCTION_SHA,"calls":[],
                     "header_slots_from_rbp":{"x":-64,"n":-80},
                     "backedge":[400,114]}, compiler_pins
