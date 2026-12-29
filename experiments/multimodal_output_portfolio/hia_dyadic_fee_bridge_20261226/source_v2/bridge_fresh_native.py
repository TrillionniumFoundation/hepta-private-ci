"""One fresh gate build/proof/load and 28 new ABI requests; no old matrix call."""
from hashlib import sha256
from pathlib import Path
from artifact_checks import (
    assemble_program, emit_program_machine, capture_image, compile_retained, prove)
from native_checks import sealed_load
from gate_reference import admit_abi
from bridge_cases import positives
from bridge_compare import compare_saved_return
from bridge_execution_contract import CORE_SHA256,HIA_SHA256
from retention import raw_write,json_write

NAME="risk_budget_general"

def build_one(store,source_root,linker):
    source=(Path(source_root)/"risk_budget_general.hia").read_bytes()
    if sha256(source).hexdigest()!=HIA_SHA256:
        raise ValueError("The original single HIA program changed")
    path=store.root/"positive"/NAME
    path.mkdir(parents=True)
    raw_write(path/"source.hia",source)
    checked=store.call("assemble",lambda:assemble_program(source.decode("utf-8")),
        lambda value:json_write(path/"core.json",value.as_dict()))
    if checked.sha256!=CORE_SHA256 or checked.input_sha256!=CORE_SHA256:
        raise ValueError("Fresh assembled Core differs from the original gate")
    image=store.call("emit",lambda:emit_program_machine(checked),
        lambda value:capture_image(path,value))
    compiled=store.call("compile_with_reemit",
        lambda:compile_retained(path,checked,image,linker),
        lambda value:json_write(path/"compilation.json",value))
    final=(path/"program.so").read_bytes()
    raw_write(path/"returned_final.bin",final)
    if compiled.get("artifact_sha256")!=sha256(final).hexdigest():
        raise ValueError("Actual newly built final ELF identity differs")
    # This is a new real proof for this one program and these actual bytes.
    # The inherited helper checks all five obligations before native load.
    proof=prove(store,path,checked,image.object_bytes,final)
    return {"checked":checked,"object":image.object_bytes,"final":final,
            "proof":proof,"arity":5,"result_type":"u32"}

def run_28(store,host_result,item,records,actual,keepers):
    if host_result.get("passed") is not True:
        raise ValueError("Host50 must pass before a native request")
    rows=host_result["rows"][:28]
    labels=tuple(name for name,_ in positives())
    if len(rows)!=28 or tuple(row["name"] for row in rows)!=labels:
        raise ValueError("Original fixed host request order differs")
    fd,library,entry=sealed_load(store,NAME,item)
    actual["sealed_load_returned"]+=1
    keepers.append((fd,library,entry))
    returned=[]
    for index,row in enumerate(rows):
        prepared=row["returned_before_assert"]["bridge"]
        arguments=list(admit_abi(prepared["arguments"]))
        actual["native_argument_admissions"]+=1
        if len(arguments)!=5:
            raise ValueError("Exactly five original u32 arguments")
        store.event("bridge_native_intent",index=index,case=row["name"],
            arguments=arguments,core_sha256=item["checked"].sha256,
            object_sha256=sha256(item["object"]).hexdigest(),
            final_image_sha256=sha256(item["final"]).hexdigest(),
            proof_subject=item["proof"]["subject"])
        def invoke():
            value=int(entry(*arguments))
            actual["native_computations_returned"]+=1
            return value
        def retain_native(value):
            original={"case":row["name"],"index":index,
                      "arguments":arguments,"actual_return":value}
            receipt=json_write(store.root/"native"/("%04d.json"%index),original)
            actual["native_returns_retained"]+=1
            return receipt
        value=store.call("native_call",invoke,retain_native)
        comparison=store.call("bridge_native_compare",
            lambda:compare_saved_return(prepared,value,retain=records.retain),
            lambda answer:json_write(store.root/"comparisons"/("%04d.json"%index),answer))
        actual["native_comparisons_returned"]+=1
        returned.append({"case":row["name"],"index":index,
                         "arguments":arguments,"actual_return":value,
                         "comparison":comparison})
    json_write(store.root/"NATIVE_BRIDGE_RETURNS.json",returned)
    # Keep the real library and sealed descriptor alive through finalization.
    return returned
