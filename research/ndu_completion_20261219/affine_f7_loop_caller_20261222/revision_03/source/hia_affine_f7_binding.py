"""Bind the original normalizer, both backedges, and its one repeated f6 call."""
from hashlib import sha256
import re
from .hia_safe_core import require
from .hia_safe_core_x64 import Instruction
from .hia_affine_leaf_binding import bind_retained_affine
from .hia_affine_call_binding import COMPILER_PARTS,decode_call_window,validate_layout

PROFILE = "hia.affine-retained-flat.conditional-full-f7.x86_64.v1"
SCHEMA = "hepta.hia.affine-full-f7-validation.v1"
START,END,FRAME = 13576,16276,1952
TEXT_SHA = "9c916aae6c157729673845dac61816e39a94dcbf5a58852b9b5376d68bc639f5"
FUNCTION_SHA = "efc8bc8b7cf437e1754453f9d2ab493a8c4d7b094fdddc72c332efcd350ad165"
LIMITS = {
    "full_image_bytes":35798,"function_bytes":2700,"function_arity":3,
    "source_blocks":13,"source_operations":51,"source_names":85,"call_sites":1,
    "decoded_instructions":512,"core_processed_blocks":8192,
    "core_processed_operations":65536,"machine_paths":4096,"machine_steps":524288,
    "summary_applications":64,"private_parent_stack_bytes":4096,
    "private_child_stack_bytes":4096,"combined_stack_bytes":8192,
    "argument_table_bytes":48,"result_table_bytes":8,"word_bits":64,"memory_byte_bits":8,
    "high_backedges":8,"low_backedges":55,"low_backedges_after_high":0,
    "queries":7,"query_bytes_each":2097152,"timeout_ms":60000,
}
CALLEES = {
    "f6":{"arity":2,"range":[12809,13576],"frame":992,
          "sha256":"0d4a4c8b2dd9151925537f76d0561cf92d9b71ca2a82021f2bdad94e5917314c"},
}
CALLS = (
    {"block":"b4","callee":"f6","args":["v18","v22"],"out":"v23","pc":572,
     "range":[14106,14167],"sha256":"4f8d957e6a6b3f94382e20cb83aaf306f7dc0959f6a5fb91294ddfaa14ba9857"},
)
EDGES = {
    121:("jcc",(4,160)),
    155:("jmp",(249,)),
    244:("jmp",(272,)),
    329:("jcc",(4,424)),
    419:("jmp",(513,)),
    508:("jmp",(704,)),
    699:("jmp",(272,)),
    836:("jcc",(4,931)),
    926:("jmp",(1020,)),
    1015:("jmp",(1182,)),
    1055:("jcc",(2,1059)),
    1177:("jmp",(704,)),
    1217:("jcc",(2,1221)),
    1609:("jcc",(4,1704)),
    1699:("jmp",(1793,)),
    1788:("jmp",(1955,)),
    1828:("jcc",(2,1832)),
    1950:("jmp",(1955,)),
    2012:("jcc",(4,2051)),
    2046:("jmp",(2140,)),
    2135:("jmp",(2204,)),
    2336:("jcc",(4,2403)),
    2398:("jmp",(2492,)),
    2487:("jmp",(2539,)),
    2574:("jcc",(2,2578)),
}
CORE_EDGES = {
    "b0":("branch",("b1","b3")),"b1":("ret",()),
    "b3":("branch",("b4","b6")),"b4":("jump",("b3",)),
    "b6":("branch",("b7","b8")),"b7":("jump",("b6",)),
    "b8":("branch",("b9","b11")),"b9":("jump",("b11",)),
    "b11":("branch",("b12","b13")),"b12":("ret",()),
    "b13":("branch",("b14","b15")),"b14":("ret",()),"b15":("ret",()),
}
BACKEDGES = {699:272,1177:704}


def bind_f7(payload,checkpoint):
    checked,_leaves,compiler_pins = bind_retained_affine(payload,checkpoint)
    require(all(compiler_pins.get(k) == v for k,v in COMPILER_PARTS.items()),
            "fixed f7 marshalling compiler")
    functions = {f["name"]:f for f in checked.as_dict()["functions"]}
    fn = functions["f7"]
    require(fn["params"] == [{"name":"v"+str(i),"type":"u64"} for i in range(3)]
            and fn["returns"] == ["u64"] and fn["entry"] == "b0","complete f7 signature")
    source = payload["source"].decode("ascii")
    original = source[source.index("fn f7("):source.index("fn f8(")]
    require(sha256(original.encode()).hexdigest() == FUNCTION_SHA,"complete f7 source")
    names = list(dict.fromkeys(re.findall(r"\bv[0-9]+\b",original)))
    require(len(names) == LIMITS["source_names"] and (len(names)+1)*16+576 == FRAME,
            "f7 actual private slots")
    blocks = {b["id"]:b for b in fn["blocks"]}
    require(tuple(blocks) == tuple(CORE_EDGES)
            and sum(len(b["ops"]) for b in blocks.values()) == 51,"complete f7 Core inventory")
    types = {p["name"]:p["type"] for b in blocks.values() for p in b["params"]}
    types.update({p["name"]:p["type"] for b in blocks.values() for op in b["ops"] for p in op["out"]})
    require(set(names) == set(types),"f7 full typed names")
    allowed = {"const","call","compare.eq","compare.ne","compare.lt","compare.gt","compare.ge",
               "int.add.wrap","int.sub.wrap","int.shl.checked","int.shr.checked",
               "bit.and","bit.or","bool.and","bool.or","select"}
    visiting,done = set(),set()
    def visit(ident):
        require(ident in blocks and ident not in visiting,"f7 unadmitted Core cycle or escape")
        if ident in done:
            return
        checkpoint()
        visiting.add(ident)
        b = blocks[ident]
        require(all(p["type"] == "u64" for p in b["params"]),"f7 block word type")
        require(all(op["op"] in allowed and len(op["out"]) == 1
                    and op["out"][0]["type"] in {"u64","bool"} for op in b["ops"]),"f7 Core operation")
        term = b["term"]
        targets = (() if term["op"] == "ret" else (term["target"],) if term["op"] == "jump"
                   else (term["then"]["target"],term["else"]["target"]))
        require((term["op"],targets) == CORE_EDGES[ident],"f7 exact Core edges")
        for target in targets:
            if (ident,target) not in {("b4","b3"),("b7","b6")}:
                visit(target)
        visiting.remove(ident)
        done.add(ident)
    visit(fn["entry"])
    require(done == set(blocks),"f7 all blocks structurally included")
    source_calls = [(b["id"],op) for b in blocks.values() for op in b["ops"] if op["op"] == "call"]
    require(len(source_calls) == 1,"f7 exactly one repeated source call")
    callee = functions["f6"]
    require(callee["params"] == [{"name":"v0","type":"u64"},{"name":"v1","type":"u64"}]
            and callee["returns"] == ["u64"],"f7 callee word signature")
    lo,hi = CALLEES["f6"]["range"]
    require(sha256(payload["image"][lo:hi]).hexdigest() == CALLEES["f6"]["sha256"],
            "f7 complete actual callee image")
    spec = CALLS[0]
    ident,operation = source_calls[0]
    require(ident == spec["block"] and operation["args"] == spec["args"]
            and operation["out"] == [{"name":spec["out"],"type":"u64"}]
            and operation["attrs"] == {"function":"f6"},"f7 exact typed call")
    item = dict(spec,frame=FRAME,
        argument_offsets=[-32-16*names.index(n) for n in spec["args"]],
        destination_offset=-32-16*names.index(spec["out"]),
        argument_table_offset=-FRAME,result_table_offset=-FRAME+512)
    validate_layout(item)
    lo,hi = spec["range"]
    raw = payload["image"][lo:hi]
    require(len(raw) == 61 and sha256(raw).hexdigest() == spec["sha256"],"f7 exact 61-byte call window")
    expected = []
    for i,offset in enumerate(item["argument_offsets"]):
        expected += [Instruction("load",(0,5,offset),7),Instruction("store",(5,-FRAME+16*i,0),7)]
    expected += [Instruction("lea",(7,5,-FRAME),7),Instruction("lea",(6,5,-FRAME+512),7),
                 Instruction("call",(12809,),5),Instruction("load",(0,5,-FRAME+512),7),
                 Instruction("store",(5,item["destination_offset"],0),7)]
    decoded = decode_call_window(raw,lo)
    require(list(decoded.values()) == expected and START+572 in decoded,
            "f7 complete nine-instruction call correspondence")
    raw = payload["image"][START:END]
    require(len(raw) == 2700 and sha256(raw).hexdigest() == TEXT_SHA,"complete original f7 image")
    require(raw.startswith(b"\x55\x48\x89\xe5\x48\x81\xec"+FRAME.to_bytes(4,"little")
                           +b"\x48\x8b\x04\x24"),"f7 original prologue")
    checkpoint()
    return checked,{"function":fn,"blocks":blocks,"text":raw,"range":[START,END],
                   "frame_bytes":FRAME,"text_sha256":TEXT_SHA,
                   "calls":{572:dict(item,decoded=decoded)},
                   "callee_function":callee,"callee_blocks":{b["id"]:b for b in callee["blocks"]},
                   "header_slots_from_rbp":{"high":[-128,-144,-160],"low":[-304,-320,-336]}},compiler_pins
