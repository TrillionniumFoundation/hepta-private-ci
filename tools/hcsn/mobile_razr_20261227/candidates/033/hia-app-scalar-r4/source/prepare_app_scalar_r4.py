#!/usr/bin/env python3
"""New r4 generator; not a reconstruction of the lost r3 generator.
Original compiler/verifier/profile first, then an independent exact mapping audit.
No scalar invocation or request/budget selection is performed during generation.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
COMMIT="d5d9b688768c22c5e19cb7756da96386085afb51"
R2_MANIFEST_SHA="b4276d87656feef5a531c84817b8f50816273720f7b38a96976ff6a68613da03"
FORMAL_MANIFEST_SHA="3094933b76f160ee0f7e9833c6ed4bd056ac1aeb2ecf5b2a194b2da390fc4541"
HELPER_SHA="ee66af7168cc27bc91bbf239107812dd9ecee9f22b454fb115f54d3f0203912a"

class Rejected(ValueError):
    pass

def need(value, message):
    if not value:
        raise Rejected("hia_r4_generator: "+message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def ref(path):
    path=Path(path);raw=path.read_bytes()
    return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}

def original_inputs(r2_root):
    root=Path(r2_root).resolve(strict=True)
    need(sha((root/"SOURCE-MANIFEST.json").read_bytes())==R2_MANIFEST_SHA,"immutable r2 source manifest")
    formal=root/"formal-d5d9b688"
    need(sha((formal/"SOURCE-MANIFEST.json").read_bytes())==FORMAL_MANIFEST_SHA,"immutable formal closure manifest")
    helper=root/"deps-r1/prepare_hia_owner.py"
    need(sha(helper.read_bytes())==HELPER_SHA,"original source closure helper")
    spec=importlib.util.spec_from_file_location("hia_r4_original_helper",helper)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.verify_source_closure(formal)
    if str(formal) not in sys.path:
        sys.path.insert(0,str(formal))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import verify_program
    from hepta.hia_android_arm64_scalar import emit_android_arm64_scalar_object
    for name,loaded in tuple(sys.modules.items()):
        if name=="hepta" or name.startswith("hepta."):
            path=getattr(loaded,"__file__",None)
            need(path is not None and Path(path).resolve().is_relative_to(formal),"actual loaded formal module origin")
    return formal,module,assemble_program,verify_program,emit_android_arm64_scalar_object

def java_source(checked):
    data=checked.as_dict();fn=data["functions"][0];block=fn["blocks"][0]
    # Original profile admission has already happened. These are lowering
    # assertions, never substitute admission based on a submitted checked flag.
    need(block["params"]==fn["params"],"original entry identities and order")
    definitions=list(block["params"])+[op["out"][0] for op in block["ops"]]
    slots={p["name"]:i for i,p in enumerate(definitions)}
    need(len(slots)==len(definitions),"SSA slots are one-to-one")
    width={"u8":8,"u32":32,"u64":64}
    widths=[width[p["type"]] for p in definitions]
    codes=[];left=[];right=[];constants=[]
    for ins in block["ops"]:
        code={"const":0,"int.add.wrap":1,"int.sub.wrap":2,"int.mul.wrap":3}[ins["op"]]
        codes.append(code)
        if code==0:
            left.append(-1);right.append(-1);constants.append(ins["attrs"]["value"])
        else:
            left.append(slots[ins["args"][0]]);right.append(slots[ins["args"][1]]);constants.append(0)
    ints=lambda values:",".join(str(x) for x in values)
    longs=lambda values:",".join("0x"+format(x,"016x")+"L" for x in values)
    header=(json.dumps(checked.sha256)+", "+str(len(checked.canonical_bytes))+", "+
            json.dumps(fn["name"])+", "+str(len(fn["params"]))+", "+
            str(slots[block["term"]["values"][0]])+", "+str(width[fn["returns"][0]])+",")
    text=(
        "package org.trillionnium.hepta.local;\n"
        "/** Generated r4 only after original HIA and Android scalar admission. */\n"
        "final class HiaCompiledScalar {\n"
        "    private HiaCompiledScalar() { }\n"
        "    static HiaScalarInterpreter.Program program() {\n"
        "        return new HiaScalarInterpreter.Program(\n"
        "            "+header+"\n"
        "            new int[]{"+ints(widths)+"}, new int[]{"+ints(codes)+"},\n"
        "            new int[]{"+ints(left)+"}, new int[]{"+ints(right)+"},\n"
        "            new long[]{"+longs(constants)+"});\n"
        "    }\n}\n")
    return text.encode("utf-8")

def build(source, r2_root, destination):
    need(type(source) is bytes and 0<len(source)<=1048576,"bounded original assembly bytes")
    formal,helper,assemble,verify,emit=original_inputs(r2_root)
    assembled=assemble(source,source_name="program.hia")
    checked=verify(assembled.canonical_bytes)
    need(checked.canonical_bytes==assembled.canonical_bytes,"original canonical Core unchanged")
    image=emit(checked,target="aarch64-linux-android")
    need(image.core_sha256==checked.sha256,"original Android emitter consumes same Core")
    java=java_source(checked)
    spec=importlib.util.spec_from_file_location("hia_r4_mapping_audit",HERE/"mapping_audit_r4.py")
    audit_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit_module)
    audit=audit_module.audit_mapping(checked.canonical_bytes,java)
    helper.verify_source_closure(formal)
    out=Path(destination).absolute()
    need(not out.exists() and not out.is_symlink(),"new output path only")
    out.mkdir(parents=True,exist_ok=False)
    outputs={"program.hia":source,"core.json":checked.canonical_bytes,"program.o":image.object_bytes,
             "HiaCompiledScalar.java":java,"MAPPING-AUDIT.json":(json.dumps(audit,indent=2)+"\n").encode()}
    for name,raw in outputs.items():
        (out/name).write_bytes(raw)
    fn=checked.as_dict()["functions"][0]
    result={"schema":"hepta.hia-r4-fixed-scalar-build.v1","passed":True,
            "identity":"new-r4-generation-not-recovered-r3","formal_repository":"TrillionniumFoundation/Hepta",
            "formal_commit":COMMIT,"formal_closure_sha256":FORMAL_MANIFEST_SHA,
            "entry":fn["name"],"source_sha256":sha(source),"core_sha256":checked.sha256,
            "parameters":fn["params"],"return_types":fn["returns"],"effects":fn["effects"],
            "references":{name:ref(out/name) for name in outputs},
            "original_verify_program_called":True,"original_android_profile_called":True,
            "mapping_audit":audit,"scalar_executed_during_generation":False,
            "budget_selected_during_generation":False,"native_elf_execution":False,"phone_calls":0}
    (out/"BUILD-BINDING.json").write_text(json.dumps(result,indent=2)+"\n")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--r2-root",required=True,type=Path);p.add_argument("--source",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    result=build(a.source.read_bytes(),a.r2_root,a.output)
    print(json.dumps({"passed":True,"binding":ref(a.output/"BUILD-BINDING.json"),
                      "core_sha256":result["core_sha256"],"phone_calls":0}))
if __name__=="__main__":
    main()
