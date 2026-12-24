"""Bind all four private-ABI calls and the complete original f12 body."""
from hashlib import sha256
import re

from .hia_safe_core import require
from .hia_safe_core_x64 import Instruction
from .hia_affine_leaf_binding import bind_retained_affine
from .hia_affine_call_binding import (COMPILER_PARTS,decode_call_window,validate_layout)

PROFILE = "hia.affine-retained-flat.conditional-full-f12.x86_64.v1"
SCHEMA = "hepta.hia.affine-full-f12-validation.v1"
START,END,FRAME = 23309,26802,2272
TEXT_SHA = "d2d90c1d826785598fff5ffda5785111d4a1053d27730beac35a0c768c977ee1"
FUNCTION_SHA = "44c79500a96403e96d9e34138b8716c2bfb54b7ebf4dade669d2907bec4cab7b"
LIMITS = {
    "full_image_bytes":35798,"function_bytes":3493,"function_arity":4,
    "source_blocks":17,"source_operations":46,"call_sites":4,
    "decoded_instructions":768,"core_processed_blocks":1024,
    "core_processed_operations":8192,"machine_paths":512,"machine_steps":65536,
    "summary_applications":1024,"private_parent_stack_bytes":4096,
    "private_child_stack_bytes":4096,"combined_stack_bytes":8192,
    "argument_table_bytes":64,"result_table_bytes":8,"word_bits":64,"memory_byte_bits":8,
}
CALLEES = {
    "f10":{"arity":1,"range":[19648,20076],"frame":784,
           "sha256":"43f285762ec5c7a88889f60e91fca897709f56cf6e79f17453dcea4eea873668"},
    "f11":{"arity":3,"range":[20076,23309],"frame":2288,
           "sha256":"c2494c80a94b01bdbaa6b353f5355974de3fa693f65bd0b924de120372f3f689"},
}
CALLS = (
    {"block":"b0","callee":"f10","args":["v2"],"out":"v4","pc":106,
     "range":[23387,23434],"sha256":"36190f1567b41dafc1f7e806169f02a2577c017f7e66fb549545c3c50a3f0fbb"},
    {"block":"b1","callee":"f10","args":["v8"],"out":"v18","pc":495,
     "range":[23776,23823],"sha256":"8490f8f1a2482663cd6a71ee56daf2618992e35945b88e76357c01d25eea27fe"},
    {"block":"b8","callee":"f11","args":["v53","v54","v63"],"out":"v64","pc":2052,
     "range":[25305,25380],"sha256":"9d8ec563f407c6a9026533c9c8b7977c3e605f2e988b1ff91d67ded84d26181a"},
    {"block":"b11","callee":"f11","args":["v81","v82","v93"],"out":"v94","pc":2410,
     "range":[25663,25738],"sha256":"5080b11a8e5d214de253a4d1201fb799842eefb7fb4948d29b4e0301d7b902bf"},
)


def bind_f12(payload,checkpoint):
    checked,_leaves,compiler_pins = bind_retained_affine(payload,checkpoint)
    require(all(compiler_pins.get(k) == v for k,v in COMPILER_PARTS.items()),
            "fixed f12 marshalling compiler")
    functions = {f["name"]:f for f in checked.as_dict()["functions"]}
    fn = functions["f12"]
    require(fn["params"] == [{"name":"v"+str(i),"type":"u64"} for i in range(4)]
            and fn["returns"] == ["u64"] and fn["entry"] == "b0","complete f12 signature")
    source = payload["source"].decode("ascii")
    original = source[source.index("fn f12("):source.index("fn f13(")]
    require(sha256(original.encode()).hexdigest() == FUNCTION_SHA,"complete f12 source")
    names = list(dict.fromkeys(re.findall(r"\bv[0-9]+\b",original)))
    require(len(names) == 105 and (len(names)+1)*16+576 == FRAME,"f12 actual private slots")
    blocks = {b["id"]:b for b in fn["blocks"]}
    require(len(blocks) == 17 and sum(len(b["ops"]) for b in blocks.values()) == 46,
            "complete f12 Core inventory")
    types = {p["name"]:p["type"] for b in blocks.values() for p in b["params"]}
    types.update({p["name"]:p["type"] for b in blocks.values() for op in b["ops"] for p in op["out"]})
    require(set(names) == set(types),"f12 full typed names")
    allowed = {"const","call","compare.eq","compare.ne","compare.lt","compare.gt","compare.ge",
               "int.add.wrap","int.sub.wrap","int.shl.checked","int.shr.checked","bit.and","bit.or"}
    visiting,done = set(),set()
    def visit(ident):
        require(ident in blocks and ident not in visiting,"f12 Core cycle or escape")
        if ident in done:
            return
        visiting.add(ident)
        b = blocks[ident]
        require(all(p["type"] == "u64" for p in b["params"]),"f12 block word type")
        require(all(op["op"] in allowed and len(op["out"]) == 1 for op in b["ops"]),"f12 Core operation")
        term = b["term"]
        require(term["op"] in {"ret","jump","branch"},"f12 Core terminator")
        targets = (() if term["op"] == "ret" else (term["target"],) if term["op"] == "jump"
                   else (term["then"]["target"],term["else"]["target"]))
        for target in targets:
            visit(target)
        visiting.remove(ident)
        done.add(ident)
    visit(fn["entry"])
    require(done == set(blocks),"f12 entire Core graph reachable structurally")
    source_calls = [(b["id"],op) for b in blocks.values() for op in b["ops"] if op["op"] == "call"]
    require(len(source_calls) == 4,"complete four source calls")
    for name,info in CALLEES.items():
        callee = functions[name]
        require(len(callee["params"]) == info["arity"] and callee["returns"] == ["u64"]
                and all(p["type"] == "u64" for p in callee["params"]),"f12 callee signature")
        lo,hi = info["range"]
        require(sha256(payload["image"][lo:hi]).hexdigest() == info["sha256"],"f12 complete callee image")
    windows = {}
    for spec in CALLS:
        checkpoint()
        matches = [op for ident,op in source_calls if ident == spec["block"]
                   and op["out"] == [{"name":spec["out"],"type":"u64"}]]
        require(len(matches) == 1,"f12 unique source call")
        op = matches[0]
        require(op["args"] == spec["args"]
                and op["out"] == [{"name":spec["out"],"type":"u64"}]
                and op["attrs"] == {"function":spec["callee"]},"f12 exact typed call")
        item = dict(spec,frame=FRAME,
            argument_offsets=[-32-16*names.index(n) for n in spec["args"]],
            destination_offset=-32-16*names.index(spec["out"]),
            argument_table_offset=-FRAME,result_table_offset=-FRAME+512)
        validate_layout(item)
        lo,hi = spec["range"]
        raw = payload["image"][lo:hi]
        require(sha256(raw).hexdigest() == spec["sha256"],"f12 exact call window")
        expected = []
        for i,offset in enumerate(item["argument_offsets"]):
            expected += [Instruction("load",(0,5,offset),7),
                         Instruction("store",(5,-FRAME+16*i,0),7)]
        expected += [Instruction("lea",(7,5,-FRAME),7),Instruction("lea",(6,5,-FRAME+512),7),
                     Instruction("call",(CALLEES[spec["callee"]]["range"][0],),5),
                     Instruction("load",(0,5,-FRAME+512),7),
                     Instruction("store",(5,item["destination_offset"],0),7)]
        decoded = decode_call_window(raw,lo)
        require(list(decoded.values()) == expected and START+spec["pc"] in decoded,
                "f12 whole typed call window correspondence")
        windows[spec["pc"]] = dict(item,decoded=decoded)
    raw = payload["image"][START:END]
    require(len(raw) == 3493 and sha256(raw).hexdigest() == TEXT_SHA,"complete original f12 image")
    require(raw.startswith(b"\x55\x48\x89\xe5\x48\x81\xec"+FRAME.to_bytes(4,"little")
                           +b"\x48\x8b\x04\x24"),"f12 original prologue")
    checkpoint()
    return checked,{"function":fn,"blocks":blocks,"text":raw,"range":[START,END],
                   "frame_bytes":FRAME,"text_sha256":TEXT_SHA,"calls":windows},compiler_pins
