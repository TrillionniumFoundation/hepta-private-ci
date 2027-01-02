#!/usr/bin/env python3
"""Independent relational check of canonical scalar Core against emitted Java.
This is not a replacement for the original HIA verifier or Android profile.
It parses the entire closed generated class, not a trusted JSON table receipt.
"""
import hashlib
import json
import re

class MappingRejected(ValueError):
    pass

def need(condition, message):
    if not condition:
        raise MappingRejected("hia_r4_mapping: " + message)

def _array(raw, long_values=False):
    if not raw:
        return []
    words=raw.split(",")
    if long_values:
        need(all(re.fullmatch(r"0x[0-9a-f]{16}L", x) for x in words), "exact Java long bit literals")
        return [int(x[2:-1],16) for x in words]
    need(all(re.fullmatch(r"-?(?:0|[1-9][0-9]*)", x) for x in words), "exact integer array literals")
    return [int(x) for x in words]

def decode_generated_java(raw):
    need(type(raw) is bytes and len(raw) <= 32768, "bounded complete Java source")
    text=raw.decode("utf-8")
    string=r'("(?:[^"\\]|\\.)*")'
    pattern=(
        r"package org\.trillionnium\.hepta\.local;\n"
        r"/\*\* Generated r4 only after original HIA and Android scalar admission\. \*/\n"
        r"final class HiaCompiledScalar \{\n"
        r"    private HiaCompiledScalar\(\) \{ \}\n"
        r"    static HiaScalarInterpreter\.Program program\(\) \{\n"
        r"        return new HiaScalarInterpreter\.Program\(\n"
        r"            "+string+r", ([0-9]+), "+string+r", ([0-9]+), ([0-9]+), ([0-9]+),\n"
        r"            new int\[\]\{([^{}]*)\}, new int\[\]\{([^{}]*)\},\n"
        r"            new int\[\]\{([^{}]*)\}, new int\[\]\{([^{}]*)\},\n"
        r"            new long\[\]\{([^{}]*)\}\);\n"
        r"    \}\n\}\n")
    match=re.fullmatch(pattern,text)
    need(match is not None, "whole generated class differs from closed constructor template")
    values=match.groups()
    return {
        "core_sha256":json.loads(values[0]),"core_bytes":int(values[1]),
        "function":json.loads(values[2]),"parameter_count":int(values[3]),
        "result_slot":int(values[4]),"result_width":int(values[5]),
        "widths":_array(values[6]),"codes":_array(values[7]),
        "left":_array(values[8]),"right":_array(values[9]),
        "constants":_array(values[10],True)}

def audit_mapping(canonical_core, generated_java):
    table=decode_generated_java(generated_java)
    data=json.loads(canonical_core)
    need(data["schema"]=="hepta.hia.program.v8" and len(data["functions"])==1, "exact original scalar Core shape")
    fn=data["functions"][0]
    need(len(fn["blocks"])==1 and len(fn["returns"])==1 and fn["effects"]==[], "one effect-free scalar block")
    block=fn["blocks"][0]
    need(block["id"]==fn["entry"] and block["params"]==fn["params"], "original entry parameter identities and order")
    need(block["term"]["op"]=="ret" and len(block["term"]["values"])==1, "exact scalar return")
    need(table["core_sha256"]==hashlib.sha256(canonical_core).hexdigest() and
         table["core_bytes"]==len(canonical_core), "exact Core identity")
    need(table["function"]==fn["name"] and table["parameter_count"]==len(fn["params"]), "entry and parameter count")
    widths={"u8":8,"u32":32,"u64":64}
    definitions=list(block["params"])
    for op in block["ops"]:
        need(len(op["out"])==1, "one output per operation")
        definitions.append(op["out"][0])
    names=[x["name"] for x in definitions]
    need(len(set(names))==len(names), "one-to-one SSA slots")
    need(all(x["type"] in widths for x in definitions), "unsigned definitions")
    need(table["widths"]==[widths[x["type"]] for x in definitions], "each SSA width and slot order")
    count=len(block["ops"]);parameters=len(block["params"])
    need(parameters<=6 and count<=64, "unchanged finite profile")
    need(all(len(table[k])==count for k in ["codes","left","right","constants"]), "every operation represented once")
    rows=[]
    for ordinal,op in enumerate(block["ops"]):
        destination=parameters+ordinal
        # Read names through actual emitted slots; do not reuse generator's map.
        code={"const":0,"int.add.wrap":1,"int.sub.wrap":2,"int.mul.wrap":3}.get(op["op"])
        need(code is not None and table["codes"][ordinal]==code, "opcode mapping at "+str(ordinal))
        if op["op"]=="const":
            need(op["args"]==[] and set(op["attrs"])=={"value"}, "constant shape")
            value=op["attrs"]["value"]
            need(type(value) is int and 0<=value<1<<table["widths"][destination], "unsigned literal range")
            need(table["constants"][ordinal]==value and
                 table["left"][ordinal]==table["right"][ordinal]==-1, "exact constant and absent operands")
        else:
            need(len(op["args"])==2 and op["attrs"]=={}, "binary operation shape")
            left,right=table["left"][ordinal],table["right"][ordinal]
            need(0<=left<destination and 0<=right<destination, "only prior SSA definitions")
            need([names[left],names[right]]==op["args"], "ordered operand identities at "+str(ordinal))
            need(table["widths"][left]==table["widths"][right]==table["widths"][destination], "operand result types")
            need(table["constants"][ordinal]==0, "unused constant padding")
        rows.append({"instruction":ordinal,"core_opcode":op["op"],"ssa_result":names[destination],
                     "destination_slot":destination,"left_slot":table["left"][ordinal],
                     "right_slot":table["right"][ordinal],"width":table["widths"][destination]})
    returned=table["result_slot"]
    need(0<=returned<len(names) and names[returned]==block["term"]["values"][0], "exact returned SSA value, not last slot")
    need(fn["returns"][0] in widths and table["result_width"]==widths[fn["returns"][0]]==
         table["widths"][returned], "original return width")
    return {"schema":"hepta.hia-r4-core-java-mapping-audit.v1","passed":True,
            "scope":"exact finite scalar table relation, not a whole-language proof",
            "core_sha256":table["core_sha256"],"java_sha256":hashlib.sha256(generated_java).hexdigest(),
            "parameter_slots":[{"index":i,**p} for i,p in enumerate(fn["params"])],
            "operations":rows,"return_slot":returned,"return_name":names[returned],
            "formal_admission_replaced":False,"native_execution":False,"phone_calls":0}
