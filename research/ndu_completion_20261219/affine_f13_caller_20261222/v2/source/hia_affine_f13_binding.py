"""Bind the single private-ABI call and the complete original f13 body."""
from hashlib import sha256
import re

from .hia_safe_core import require
from .hia_safe_core_x64 import Instruction
from .hia_affine_leaf_binding import bind_retained_affine
from .hia_affine_call_binding import COMPILER_PARTS

PROFILE = "hia.affine-retained-flat.conditional-full-f13.x86_64.v1"
SCHEMA = "hepta.hia.affine-full-f13-validation.v1"
START,END,FRAME = 26802,29314,1904
TEXT_SHA = "e1a5cf8672fdf7a9c141a2c2aa4cd38389c34aaac7979a2d584e8d40f6c74710"
FUNCTION_SHA = "5ed92d52f6caf46048d308a5ee09a5d902c4f3c7298d734748c7e478f7159cb9"
LIMITS = {
    "full_image_bytes":35798,"function_bytes":2512,"function_arity":2,
    "source_blocks":7,"source_operations":52,"call_sites":1,
    "call_window_bytes":89,"call_window_instructions":13,
    "decoded_instructions":768,"core_processed_blocks":1024,
    "core_processed_operations":8192,"machine_paths":512,"machine_steps":65536,
    "summary_applications":1024,"private_parent_stack_bytes":4096,
    "private_child_stack_bytes":8192,"combined_stack_bytes":12288,
    "argument_table_bytes":32,"result_table_bytes":8,"word_bits":64,"memory_byte_bits":8,
}
CALLEES = {
    "f12":{"arity":4,"range":[23309,26802],"frame":2272,
           "sha256":"d2d90c1d826785598fff5ffda5785111d4a1053d27730beac35a0c768c977ee1"},
}
CALLS = (
    {"block":"b6","callee":"f12","args":["v61","v91","v85","v94"],"out":"v95","pc":2470,
     "range":[29202,29291],"sha256":"fc245983bafc2ae068bbefcf5b0b1dc22cfb5fab31ea15c13152727c770aada5"},
)


def validate_layout4(item):
    require(item["frame"] == FRAME and item["argument_offsets"] == [-784,-1264,-1168,-1312]
            and item["destination_offset"] == -1328,"f13 exact four-word layout")
    require(item["argument_table_offset"] == -FRAME
            and item["result_table_offset"] == -FRAME+512,"f13 exact scratch tables")
    spans = [(d,d+8) for d in item["argument_offsets"]+[item["destination_offset"]]]
    spans += [(-FRAME,-FRAME+64),(-FRAME+512,-FRAME+520)]
    require(all(-FRAME <= a < b <= -16 for a,b in spans),"f13 parent-frame extents")
    require(all(b <= c or d <= a for i,(a,b) in enumerate(spans)
                for c,d in spans[i+1:]),"f13 four-word live slot separation")
    require(FRAME+16+LIMITS["private_child_stack_bytes"] <= LIMITS["combined_stack_bytes"],
            "f13 finite combined parent/child stack span")


def bind_f13(payload,checkpoint):
    checked,_leaves,compiler_pins = bind_retained_affine(payload,checkpoint)
    require(all(compiler_pins.get(k) == v for k,v in COMPILER_PARTS.items()),
            "fixed f13 marshalling compiler")
    functions = {f["name"]:f for f in checked.as_dict()["functions"]}
    fn = functions["f13"]
    require(fn["params"] == [{"name":"v"+str(i),"type":"u64"} for i in range(2)]
            and fn["returns"] == ["u64"] and fn["entry"] == "b0","complete f13 signature")
    source = payload["source"].decode("ascii")
    original = source[source.index("fn f13("):source.index("fn f14(")]
    require(sha256(original.encode()).hexdigest() == FUNCTION_SHA,"complete f13 source")
    names = list(dict.fromkeys(re.findall(r"\bv[0-9]+\b",original)))
    require(len(names) == 82 and (len(names)+1)*16+576 == FRAME,"f13 actual private slots")
    blocks = {b["id"]:b for b in fn["blocks"]}
    require(len(blocks) == 7 and sum(len(b["ops"]) for b in blocks.values()) == 52,
            "complete f13 Core inventory")
    types = {p["name"]:p["type"] for b in blocks.values() for p in b["params"]}
    types.update({p["name"]:p["type"] for b in blocks.values() for op in b["ops"] for p in op["out"]})
    require(set(names) == set(types),"f13 full typed names")
    allowed = {"const","call","compare.eq","compare.ne","compare.lt","compare.gt","compare.ge",
               "int.add.wrap","int.sub.wrap","int.mul.wrap","int.shl.checked","int.shr.checked","bit.and","bit.or","bit.xor"}
    visiting,done = set(),set()
    def visit(ident):
        require(ident in blocks and ident not in visiting,"f13 Core cycle or escape")
        if ident in done:
            return
        visiting.add(ident)
        b = blocks[ident]
        require(all(p["type"] == "u64" for p in b["params"]),"f13 block word type")
        require(all(op["op"] in allowed and len(op["out"]) == 1 for op in b["ops"]),"f13 Core operation")
        term = b["term"]
        require(term["op"] in {"ret","jump","branch"},"f13 Core terminator")
        targets = (() if term["op"] == "ret" else (term["target"],) if term["op"] == "jump"
                   else (term["then"]["target"],term["else"]["target"]))
        for target in targets:
            visit(target)
        visiting.remove(ident)
        done.add(ident)
    visit(fn["entry"])
    require(done == set(blocks),"f13 entire Core graph reachable structurally")
    source_calls = [(b["id"],op) for b in blocks.values() for op in b["ops"] if op["op"] == "call"]
    require(len(source_calls) == 1,"exactly one source call")
    for name,info in CALLEES.items():
        callee = functions[name]
        require(len(callee["params"]) == info["arity"] and callee["returns"] == ["u64"]
                and all(p["type"] == "u64" for p in callee["params"]),"f13 callee signature")
        lo,hi = info["range"]
        require(sha256(payload["image"][lo:hi]).hexdigest() == info["sha256"],"f13 complete callee image")
    from .hia_affine_f13_decode import decode_f13
    body = payload["image"][START:END]
    decoded_body = decode_f13(body)
    windows = {}
    for spec in CALLS:
        checkpoint()
        matches = [op for ident,op in source_calls if ident == spec["block"]
                   and op["out"] == [{"name":spec["out"],"type":"u64"}]]
        require(len(matches) == 1,"f13 unique source call")
        op = matches[0]
        require(op["args"] == spec["args"]
                and op["out"] == [{"name":spec["out"],"type":"u64"}]
                and op["attrs"] == {"function":spec["callee"]},"f13 exact typed call")
        item = dict(spec,frame=FRAME,
            argument_offsets=[-32-16*names.index(n) for n in spec["args"]],
            destination_offset=-32-16*names.index(spec["out"]),
            argument_table_offset=-FRAME,result_table_offset=-FRAME+512)
        validate_layout4(item)
        lo,hi = spec["range"]
        raw = payload["image"][lo:hi]
        require(sha256(raw).hexdigest() == spec["sha256"],"f13 exact call window")
        expected = []
        for i,offset in enumerate(item["argument_offsets"]):
            expected += [Instruction("load",(0,5,offset),7),
                         Instruction("store",(5,-FRAME+16*i,0),7)]
        expected += [Instruction("lea",(7,5,-FRAME),7),Instruction("lea",(6,5,-FRAME+512),7),
                     Instruction("call",(CALLEES[spec["callee"]]["range"][0],),5),
                     Instruction("load",(0,5,-FRAME+512),7),
                     Instruction("store",(5,item["destination_offset"],0),7)]
        decoded = {START+pc:ins for pc,ins in decoded_body.items() if lo <= START+pc < hi}
        require(len(raw) == LIMITS["call_window_bytes"]
                and len(decoded) == LIMITS["call_window_instructions"],"f13 fixed full four-word window")
        position = lo
        for absolute,ins in decoded.items():
            require(absolute == position and absolute+ins.size <= hi,"f13 contiguous call boundaries")
            position += ins.size
        require(position == hi,"f13 complete call end boundary")
        require(list(decoded.values()) == expected and START+spec["pc"] in decoded,
                "f13 whole typed call window correspondence")
        windows[spec["pc"]] = dict(item,decoded=decoded)
    raw = payload["image"][START:END]
    require(len(raw) == 2512 and sha256(raw).hexdigest() == TEXT_SHA,"complete original f13 image")
    require(raw.startswith(b"\x55\x48\x89\xe5\x48\x81\xec"+FRAME.to_bytes(4,"little")
                           +b"\x48\x8b\x04\x24"),"f13 original prologue")
    checkpoint()
    return checked,{"function":fn,"blocks":blocks,"text":raw,"range":[START,END],
                   "frame_bytes":FRAME,"text_sha256":TEXT_SHA,"calls":windows},compiler_pins
