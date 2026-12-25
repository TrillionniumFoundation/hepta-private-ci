"""Bind three conditional call capsules in the unchanged retained flat image."""
import re
import struct

from .hia_safe_core import require
from .hia_safe_core_x64 import Instruction
from .hia_affine_leaf_binding import (PINS, LEAVES, bind_retained_affine, digest)

PROFILE = "hia.affine-retained-flat.conditional-call-capsules.x86_64.v1"
SCHEMA = "hepta.hia.affine-call-capsule-validation.v1"
LIMITS = {
    "capsules": 3, "capsule_bytes": 75, "instructions_per_capsule": 11,
    "arguments_per_call": 3, "word_reads_per_capsule": 32, "word_writes_per_capsule": 16,
    "private_child_stack_bytes": 4096,
    "combined_private_span_bytes": 8192, "word_bits": 64, "byte_bits": 8,
    "symbolic_paths_per_capsule": 2, "machine_steps_per_capsule": 11,
    "source_call_operations_per_capsule": 1, "queries": 15,
    "query_bytes_each": 1048576, "proof_output_bytes": 18874368,
    "proof_output_files": 40, "timeout_ms": 60000,
}
COMPILER_PARTS = {
    "tools/generate_hia_selfhost.py":
        "3c31aebb1114987142c14742cd10ee3efb6967fb25b74c7d1fdb5620947466a0",
    "tools/hia_selfhost_names.py":
        "09f5f8c2f2ef8220622be4daf9d921a8ca8d6264bb7e3de62e4dc5697a96efb7",
    "tools/hia_selfhost_multi_results.py":
        "59163d4a11bc7fdf21ce4cee3bda75ffce5c0de371ac58d1e65fa7f87673274f",
}
SPECS = (
    {"id": "f0_f4_first", "caller": "f0", "callee": "f4", "block": "bInputs",
     "args": ["v66"], "out": "v68", "type": "bool", "variable_count": 174,
     "caller_range": [78, 8483], "frame": 3376, "call": 3765,
     "range": [3737, 3784],
     "sha256": "18d758763243709c2306c658977d192aa1553192f4f88ecc1c21316b29c4796c"},
    {"id": "f8_f6_first", "caller": "f8", "callee": "f6", "block": "b11",
     "args": ["v118", "v119"], "out": "v120", "type": "u64", "variable_count": 92,
     "caller_range": [16276, 19473], "frame": 2064, "call": 18930,
     "range": [18888, 18949],
     "sha256": "4e32e303de092bcc8fe1a50732d7b206bbd25a06f430433d6af603736093f467"},
    {"id": "f12_f11_first", "caller": "f12", "callee": "f11", "block": "b8",
     "args": ["v53", "v54", "v63"], "out": "v64", "type": "u64",
     "variable_count": 105, "caller_range": [23309, 26802], "frame": 2272,
     "call": 25361, "range": [25305, 25380],
     "sha256": "9d8ec563f407c6a9026533c9c8b7977c3e605f2e988b1ff91d67ded84d26181a"},
)


def decode_call_window(raw, start, stats=None):
    """Only MOV64 [RBP+disp32], LEA64 and one relative E8; no hidden tail."""
    require(type(raw) is bytes and 0 < len(raw) <= 75
            and type(start) is int and start >= 0, "call capsule byte cap")
    pc, decoded = 0, {}
    if stats is not None:
        stats.update(complete=False, consumed_bytes=0, returned_instructions=0)
    while pc < len(raw):
        begin = pc
        if raw[pc] == 0xe8:
            require(pc+5 <= len(raw), "truncated call capsule E8")
            target = start+pc+5+struct.unpack_from("<i", raw, pc+1)[0]
            ins = Instruction("call", (target,), 5)
        else:
            require(pc+7 <= len(raw), "truncated call capsule memory instruction")
            rex, opcode, modrm = raw[pc:pc+3]
            require(rex == 0x48 and opcode in (0x89, 0x8b, 0x8d)
                    and modrm >> 6 == 2 and modrm & 7 == 5,
                    "unreviewed call capsule instruction")
            register = (modrm >> 3) & 7
            disp = struct.unpack_from("<i", raw, pc+3)[0]
            op = {0x89: "store", 0x8b: "load", 0x8d: "lea"}[opcode]
            args = (5, disp, register) if op == "store" else (register, 5, disp)
            ins = Instruction(op, args, 7)
        decoded[start+begin] = ins
        pc += ins.size
        require(len(decoded) <= 11, "call capsule instruction cap")
        if stats is not None:
            stats.update(consumed_bytes=pc, returned_instructions=len(decoded))
    require(sum(ins.op == "call" for ins in decoded.values()) == 1,
            "call capsule needs exactly one CALL")
    if stats is not None:
        stats["complete"] = True
    return decoded


def validate_layout(item):
    frame, args, dest = item["frame"], item["argument_offsets"], item["destination_offset"]
    arity = len(args)
    require(type(frame) is int and 0 < frame <= 4096 and frame % 16 == 0
            and 1 <= arity <= 3 and len(set(args)) == arity,
            "call capsule frame/arity")
    require(item["argument_table_offset"] == -frame
            and item["result_table_offset"] == -frame+512, "call table layout")
    intervals = [(d, d+8) for d in args+[dest]]
    intervals += [(-frame, -frame+16*arity), (-frame+512, -frame+520)]
    require(all(type(a) is int and type(b) is int and -frame <= a < b <= -16
                for a,b in intervals), "call capsule parent-frame bounds")
    require(all(b <= c or d <= a for i,(a,b) in enumerate(intervals)
                for c,d in intervals[i+1:]), "call capsule live slot alias")
    require(frame+8+4096+16 <= 8192, "call capsule combined private cap")


def bind_call_capsules(payload, checkpoint):
    checked, leaves, compiler_pins = bind_retained_affine(payload, checkpoint)
    require(all(compiler_pins.get(k) == v for k,v in COMPILER_PARTS.items()),
            "actual marshalling compiler source identities")
    source = payload["source"].decode("ascii")
    functions = {fn["name"]: fn for fn in checked.as_dict()["functions"]}
    bound = []
    for spec in SPECS:
        checkpoint()
        fn = functions[spec["caller"]]
        begin = source.index("fn "+spec["caller"]+"(")
        end = source.find("\nfn ", begin+1)
        fragment = source[begin:len(source) if end < 0 else end]
        # For this pinned ASCII source all value names are v[0-9]+. The fixed
        # compiler interns names at first lexical encounter, not numeric suffix.
        names = list(dict.fromkeys(re.findall(r"\bv[0-9]+\b", fragment)))
        require(len(names) == spec["variable_count"]
                and (len(names)+1)*16+576 == spec["frame"],
                "caller lexical interning/frame correspondence")
        types = {}
        for block in fn["blocks"]:
            for parameter in block["params"]:
                types[parameter["name"]] = parameter["type"]
            for op in block["ops"]:
                for output in op["out"]:
                    types[output["name"]] = output["type"]
        require(set(names) == set(types), "caller complete value-name inventory")
        block = next(b for b in fn["blocks"] if b["id"] == spec["block"])
        calls = [op for op in block["ops"] if op["op"] == "call"
                 and op["out"] == [{"name": spec["out"], "type": spec["type"]}]]
        require(len(calls) == 1 and calls[0]["args"] == spec["args"]
                and calls[0]["attrs"] == {"function": spec["callee"]}
                and all(types[n] == "u64" for n in spec["args"]),
                "exact typed source call")
        require(leaves[spec["callee"]]["function"]["returns"] == [spec["type"]],
                "callee result type correspondence")
        item = dict(spec)
        item["argument_offsets"] = [-32-16*names.index(n) for n in spec["args"]]
        item["destination_offset"] = -32-16*names.index(spec["out"])
        item["argument_table_offset"] = -spec["frame"]
        item["result_table_offset"] = -spec["frame"]+512
        validate_layout(item)
        start, end = spec["range"]
        raw = payload["image"][start:end]
        require(digest(raw) == spec["sha256"], "exact retained call capsule")
        caller_start, caller_end = spec["caller_range"]
        prefix = b"\x55\x48\x89\xe5\x48\x81\xec"+spec["frame"].to_bytes(4,"little")
        require(caller_start < start < end < caller_end
                and payload["image"][caller_start:caller_start+11] == prefix,
                "retained caller frame prefix")
        expected = []
        for i, offset in enumerate(item["argument_offsets"]):
            expected += [Instruction("load", (0,5,offset), 7),
                         Instruction("store", (5,-spec["frame"]+16*i,0), 7)]
        expected += [Instruction("lea", (7,5,-spec["frame"]), 7),
                     Instruction("lea", (6,5,-spec["frame"]+512), 7),
                     Instruction("call", (LEAVES[spec["callee"]][0],), 5),
                     Instruction("load", (0,5,-spec["frame"]+512), 7),
                     Instruction("store", (5,item["destination_offset"],0), 7)]
        stats = {}
        decoded = decode_call_window(raw, start, stats)
        require(list(decoded.values()) == expected
                and decoded[spec["call"]].op == "call"
                and start+sum(x.size for x in expected) == end,
                "actual instructions versus typed source marshalling")
        item.update(decoded=decoded, decode=stats, source_call=dict(calls[0]),
                    callee_range=list(LEAVES[spec["callee"]][:2]),
                    callee_text_sha256=leaves[spec["callee"]]["text_sha256"])
        bound.append(item)
    checkpoint()
    return checked, bound, compiler_pins
