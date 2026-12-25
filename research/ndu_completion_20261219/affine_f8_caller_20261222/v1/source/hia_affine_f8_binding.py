"""Bind three exact f6/f7 call windows; no future f7 execution is presumed."""
from hashlib import sha256
import re

from .hia_safe_core import require
from .hia_safe_core_x64 import Instruction
from .hia_affine_leaf_binding import bind_retained_affine
from .hia_affine_call_binding import (COMPILER_PARTS,decode_call_window,validate_layout)

PROFILE = "hia.affine-retained-flat.conditional-full-f8.x86_64.v1"
SCHEMA = "hepta.hia.affine-full-f8-validation.v1"
START,END,FRAME = 16276,19473,2064
TEXT_SHA = "2fdf8f0508f10bee3d303ddd723fe716478d359774e57252a779c647977672f0"
FUNCTION_SHA = "fb795cf3109a9fe68c8f0a301406939607b6a479979041de4e571672b9e35fc6"
LIMITS = {
    "full_image_bytes":35798,"function_bytes":3197,"function_arity":2,
    "source_blocks":12,"source_operations":40,"call_sites":3,
    "decoded_instructions":768,"core_processed_blocks":1024,
    "core_processed_operations":8192,"machine_paths":512,"machine_steps":65536,
    "summary_applications":1024,"private_parent_stack_bytes":4096,
    "private_child_stack_bytes":8192,"combined_stack_bytes":12288,
    "argument_table_bytes":32,"result_table_bytes":8,"word_bits":64,"memory_byte_bits":8,
}
CALLEES = {
    "f6":{"arity":2,"range":[12809,13576],"frame":992,"private_stack_bytes":4096,
          "sha256":"0d4a4c8b2dd9151925537f76d0561cf92d9b71ca2a82021f2bdad94e5917314c"},
    "f7":{"arity":3,"range":[13576,16276],"frame":1952,"private_stack_bytes":8192,
          "sha256":"9c916aae6c157729673845dac61816e39a94dcbf5a58852b9b5376d68bc639f5"},
}
CALLS = (
    {"block":"b11","callee":"f6","args":["v118","v119"],"out":"v120","pc":2654,"range":[18888,18949],"sha256":"4e32e303de092bcc8fe1a50732d7b206bbd25a06f430433d6af603736093f467"},
    {"block":"b12","callee":"f7","args":["v126","v128","v142"],"out":"v143","pc":3033,"range":[19253,19328],"sha256":"900a6cec66701e5067e85b76938b1d43a2b87cf21975ba080288d47f62a5ce51"},
    {"block":"b13","callee":"f7","args":["v136","v138","v144"],"out":"v145","pc":3155,"range":[19375,19450],"sha256":"0ff9de3d9d5aee0986297c294854ecee7c86c06fa74d59752a6330fa1bd97a2d"},
)
EDGES = {
    155:("jcc",(4,278)),
    273:("jmp",(395,)),
    390:("jmp",(395,)),
    558:("jcc",(4,569)),
    564:("jmp",(686,)),
    681:("jmp",(726,)),
    761:("jcc",(2,765)),
    834:("jcc",(2,838)),
    994:("jcc",(4,1173)),
    1168:("jmp",(1318,)),
    1313:("jmp",(1532,)),
    1527:("jmp",(1722,)),
    1717:("jmp",(1722,)),
    1779:("jcc",(4,1958)),
    1953:("jmp",(2103,)),
    2098:("jmp",(2317,)),
    2312:("jmp",(2507,)),
    2502:("jmp",(2507,)),
    2542:("jcc",(2,2546)),
    2574:("jcc",(2,2578)),
    2713:("jcc",(4,2836)),
    2831:("jmp",(2953,)),
    2948:("jmp",(3075,)),
}


def bind_f8(payload,checkpoint):
    checked,_leaves,compiler_pins = bind_retained_affine(payload,checkpoint)
    require(all(compiler_pins.get(k) == v for k,v in COMPILER_PARTS.items()),
            "fixed f8 marshalling compiler")
    functions = {f["name"]:f for f in checked.as_dict()["functions"]}
    fn = functions["f8"]
    require(fn["params"] == [{"name":"v"+str(i),"type":"u64"} for i in range(2)]
            and fn["returns"] == ["u64"] and fn["entry"] == "b0","complete f8 signature")
    source = payload["source"].decode("ascii")
    original = source[source.index("fn f8("):source.index("fn f9(")]
    require(sha256(original.encode()).hexdigest() == FUNCTION_SHA,"complete f8 source")
    names = list(dict.fromkeys(re.findall(r"\bv[0-9]+\b",original)))
    require(len(names) == 92 and (len(names)+1)*16+576 == FRAME,"f8 actual private slots")
    blocks = {b["id"]:b for b in fn["blocks"]}
    require(len(blocks) == 12 and sum(len(b["ops"]) for b in blocks.values()) == 40,
            "complete f8 Core inventory")
    types = {p["name"]:p["type"] for b in blocks.values() for p in b["params"]}
    types.update({p["name"]:p["type"] for b in blocks.values() for op in b["ops"] for p in op["out"]})
    require(set(names) == set(types),"f8 full typed names")
    allowed = {"const","call","compare.eq","compare.ne","compare.lt","compare.gt","compare.ge",
               "int.add.wrap","int.sub.wrap","int.shl.checked","int.shr.checked","bit.and","bit.or","bool.and"}
    visiting,done = set(),set()
    def visit(ident):
        require(ident in blocks and ident not in visiting,"f8 Core cycle or escape")
        if ident in done:
            return
        visiting.add(ident)
        b = blocks[ident]
        require(all(p["type"] == "u64" for p in b["params"]),"f8 block word type")
        require(all(op["op"] in allowed and len(op["out"]) == 1 for op in b["ops"]),"f8 Core operation")
        term = b["term"]
        require(term["op"] in {"ret","jump","branch"},"f8 Core terminator")
        targets = (() if term["op"] == "ret" else (term["target"],) if term["op"] == "jump"
                   else (term["then"]["target"],term["else"]["target"]))
        for target in targets:
            visit(target)
        visiting.remove(ident)
        done.add(ident)
    visit(fn["entry"])
    require(done == set(blocks),"f8 entire Core graph reachable structurally")
    source_calls = [(b["id"],op) for b in blocks.values() for op in b["ops"] if op["op"] == "call"]
    require(len(source_calls) == 3,"complete three source calls")
    for name,info in CALLEES.items():
        callee = functions[name]
        require(len(callee["params"]) == info["arity"] and callee["returns"] == ["u64"]
                and all(p["type"] == "u64" for p in callee["params"]),"f8 callee signature")
        lo,hi = info["range"]
        require(sha256(payload["image"][lo:hi]).hexdigest() == info["sha256"],"f8 complete callee image")
    windows = {}
    for spec in CALLS:
        checkpoint()
        matches = [op for ident,op in source_calls if ident == spec["block"]
                   and op["out"] == [{"name":spec["out"],"type":"u64"}]]
        require(len(matches) == 1,"f8 unique source call")
        op = matches[0]
        require(op["args"] == spec["args"]
                and op["out"] == [{"name":spec["out"],"type":"u64"}]
                and op["attrs"] == {"function":spec["callee"]},"f8 exact typed call")
        item = dict(spec,frame=FRAME,
            argument_offsets=[-32-16*names.index(n) for n in spec["args"]],
            destination_offset=-32-16*names.index(spec["out"]),
            argument_table_offset=-FRAME,result_table_offset=-FRAME+512)
        validate_layout(item)
        lo,hi = spec["range"]
        raw = payload["image"][lo:hi]
        require(sha256(raw).hexdigest() == spec["sha256"],"f8 exact call window")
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
                "f8 whole typed call window correspondence")
        windows[spec["pc"]] = dict(item,decoded=decoded)
    raw = payload["image"][START:END]
    require(len(raw) == 3197 and sha256(raw).hexdigest() == TEXT_SHA,"complete original f8 image")
    require(raw.startswith(b"\x55\x48\x89\xe5\x48\x81\xec"+FRAME.to_bytes(4,"little")
                           +b"\x48\x8b\x04\x24"),"f8 original prologue")
    checkpoint()
    return checked,{"function":fn,"blocks":blocks,"text":raw,"range":[START,END],
                   "frame_bytes":FRAME,"text_sha256":TEXT_SHA,"calls":windows},compiler_pins
