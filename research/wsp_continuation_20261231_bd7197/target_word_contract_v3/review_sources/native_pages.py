"""582 fresh official lease invocations on the complete captured images."""
from __future__ import annotations
import importlib.util,json,struct,sys,time
from pathlib import Path
from fullnorm_common import (need,sha,wire,create,read_exact,finite_image,LAYERS,TOTAL_WORDS,
 page_input,merge_input,decode_page,decode_final)
from fullnorm_boundary import RecordedPathClient

SPECS={
 "page":{"entry":"dyadic_norm_page_v1","max_buffer_bytes":8224,"output_bytes":160,
   "native_bytes":22000,"native_sha256":"4396a1dbaae43bc71deb756087354d66295feeb1f612e95094aa5b27f663f9fa"},
 "merge":{"entry":"dyadic_norm_merge_v1","max_buffer_bytes":92512,"output_bytes":384,
   "native_bytes":30408,"native_sha256":"d223bc1bd0d21c3261b65b8709b397a0c3dbd48e464f4e5bf98f79e35120b790"}}
SLOT_PREFIX="future-exact-norm90-bd719729-sdk-r4/slot/"

def exact_reference(b):
    path=b.source_root/"upstream_exact_norm"/"exact_reference.py"
    name="fullnorm582_bound_exact_reference"
    need(name not in sys.modules,"ONE_BOUND_INTEGER_REFERENCE_IMPORT")
    spec=importlib.util.spec_from_file_location(name,path)
    need(spec is not None and spec.loader is not None,"EXACT_REFERENCE_SPEC")
    mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod;spec.loader.exec_module(mod)
    need(Path(mod.__file__).resolve()==path,"EXACT_REFERENCE_SOURCE_PATH")
    return mod

def capture_inputs(b,capture):
    from hia_agent_native_qualification import Session
    session=Session(RecordedPathClient(b),prefix="fullnorm582/"+b.config["scope_key"]+"/inputs")
    need(session.context is None,"NO_NEW_EXECUTION_CONTEXT")
    images={}
    for d in capture["images"]:
        b.due(8)
        answer=session.client.result("hia_artifact",session.arguments(context=False,
          artifact_profile=session.profiles["artifact"],
          source={"kind":"path","path":d["path"],"expected_sha256":d["sha256"],"max_bytes":d["bytes"]}))
        b.counts["formal_image_path_captures"]+=1
        need(answer["byte_length"]==str(d["bytes"]) and answer["artifact"]["sha256"]==d["sha256"]
          and answer["content_admitted_as_program"] is False
          and answer["execution_authority_granted"] is False,"EXACT_NORMAL_IMAGE_CAPTURE")
        stored,meta=b.service.store.get(answer["artifact"],kind="input")
        need(stored==read_exact(d) and sha(stored)==d["sha256"],"ORIGINAL_FILE_EQUALS_RETAINED_INPUT")
        key=(d["layer"],d["role"]);need(key not in images,"UNIQUE_RETAINED_IMAGE_ROLE")
        finite_image(stored,d["words"]);images[key]=(stored,answer["artifact"],d)
    need(len(images)==6 and b.counts["formal_image_path_captures"]==6,"SIX_COMPLETE_INPUT_CAPTURES")
    return images

def acquire_subjects(b,leases):
    need(type(leases) is dict and not leases,"EMPTY_NEW_LEASE_SET")
    details={}
    for label in ("page","merge"):
        b.due(8);spec=SPECS[label];prior=b.qualification["subjects"][label]
        old=prior["qualification_lease"]
        need(old["slot"]==SLOT_PREFIX+label and old["generation"]=="1"
          and prior["lease_release"]["released"] is True
          and prior["build"]["native_artifact"]==old["artifact"]
          and prior["adoption"]["active_artifact"]==old["artifact"],
          "ORIGINAL_AUDITED_RELEASED_SUBJECT")
        row=b.service.store.db.execute("SELECT active FROM leases WHERE id=?",(old["id"],)).fetchone()
        need(row is not None and row["active"]==0,"NEVER_REUSE_RELEASED_LEASE")
        data,metadata,program=b.service._native(old["artifact"])
        want={"abi":"hepta.hia.agent.borrowed-byte-snapshots.v1",
              "max_buffer_bytes":spec["max_buffer_bytes"],
              "params":["readbuf","mutbuf"],"returns":["u32"]}
        need(len(data)==spec["native_bytes"] and sha(data)==spec["native_sha256"]
          and metadata["output_kind"]=="shared" and metadata["signatures"]=={spec["entry"]:want}
          and metadata["foreign_buffer_exports"]==[[spec["entry"],spec["max_buffer_bytes"]]]
          and metadata["context"]==prior["context"],"UNCHANGED_REAL_NATIVE_CODE_ABI_AND_CONTEXT")
        context=b.service._context(metadata["context"])
        need(type(context["budget"]["max_native_wall_ms"]) is int
          and context["budget"]["max_native_wall_ms"]==10000
          and int(context["budget"]["max_memory_bytes"])==268435456,
          "ORIGINAL_PER_INVOCATION_LIMITS_NOT_RAISED")
        lease=b.acquire(old["slot"]);leases[label]=lease
        need(lease["id"]!=old["id"] and lease["artifact"]==old["artifact"]
          and lease["generation"]=="1" and lease["slot"]==old["slot"],
          "FRESH_REAL_LEASE_ON_EXACT_RETAINED_GENERATION")
        details[label]={"new_lease":lease,"original_lease_reused":False,
          "native_bytes":len(data),"native_sha256":sha(data),
          "Core_sha256":program.sha256,"context":metadata["context"],"original_budget":context["budget"],
          "new_compiler_or_VM_calls":0}
    return leases,details

def invoke(b,lease,label,source,expected,identity):
    spec=SPECS[label];b.due(12)
    need(type(source) is bytes and type(expected) is bytes and
      len(source)<=spec["max_buffer_bytes"] and len(expected)==spec["output_bytes"],
      "FIXED_BUFFER_EXTENTS")
    initial=bytes([0xa5])*len(expected)
    args=[{"bytes_hex":source.hex()},{"bytes_hex":initial.hex()}]
    case={"function":spec["entry"],"arguments":args}
    ordinal=b.counts["native_runner_entries"]+1
    need(1<=ordinal<=582 and b.active_native is None,"ONE_NONREENTRANT_PLANNED_NATIVE")
    active={"case":case,"input_sha256":sha(source),"ordinal":ordinal}
    b.active_native=active
    b.record({"event":"INVOKE_INTENT","ordinal":ordinal,"label":label,"lease":lease,
      "identity":identity,"input_bytes":len(source),"input_sha256":sha(source),
      "initial_output_sha256":sha(initial),"independent_expected_sha256":sha(expected)})
    started=time.monotonic_ns()
    try:
        answer=b.service.invoke_lease(lease,spec["entry"],args)
        elapsed=time.monotonic_ns()-started
        b.record({"event":"INVOKE_RETURN","ordinal":ordinal,"answer":answer,
                  "wall_ns":str(elapsed)})
        need(answer["status"]=="returned" and answer["values"]==[0]
          and answer["termination_confirmed"] is True
          and answer["artifact"]==lease["artifact"] and answer["generation"]==lease["generation"],
          "COMPLETE_NATIVE_COMPUTATION_NOT_REJECTION")
        summary=active.get("runner_summary")
        need(type(summary) is dict and summary["complete"] is True
          and summary["termination_confirmed"] is True and summary["measured_calls"]==1,
          "ACTUAL_ONE_CASE_NATIVE_REPORT")
        buffers=answer["buffers"];need(type(buffers) is list and len(buffers)==2,"TWO_RETURNED_BUFFER_CAPTURES")
        output=None
        for index,kind,want in ((0,"readbuf",source),(1,"mutbuf",expected)):
            row=buffers[index]
            need(row["argument"]==index and row["kind"]==kind
              and row["byte_length"]==len(want) and row["sha256"]==sha(want),
              "READONLY_INPUT_AND_FULL_INTEGER_OUTPUT_HASH")
            raw,metadata=b.service.store.get(row["artifact"],kind="invocation-buffer")
            need(raw==want and metadata["lease"]==lease["id"]
              and metadata["generation"]==lease["generation"]
              and metadata["artifact"]==lease["artifact"] and metadata["function"]==spec["entry"]
              and metadata["argument"]==index and metadata["termination_confirmed"] is True,
              "REAL_RETAINED_BUFFER_BYTES_AND_LEASE_BINDING")
            if index==1:output=raw
        od=create(b.out/"native_records"/(f"{ordinal:04d}."+label+".bin"),output)
        record={"schema":"hepta.full-image-exact-norm582.call.v1","ordinal":ordinal,
          "label":label,"identity":identity,"input_bytes":len(source),"input_sha256":sha(source),
          "output":od,"expected_sha256":sha(expected),"exact_integer_reference_equal":True,
          "readbuf_unchanged":True,"native_reply":answer,"runner_summary":summary,
          "caller_elapsed_ns":str(elapsed)}
        create(b.out/"native_records"/(f"{ordinal:04d}.RECEIPT.private.json"),wire(record))
        b.due(2)
        return output,record
    except BaseException:
        # A returned worker exception alone cannot settle a disposable runner.
        if not active.get("runner_summary",{}).get("termination_confirmed",False):b.unknown=True
        raise
    finally:b.active_native=None

def run_complete(b,capture,sql_before):
    from sql_custody import compare_after
    ref=exact_reference(b);images=capture_inputs(b,capture)
    leases={};known_complete=False;all_records=[];layer_results={};call_receipts=[]
    aggregate_inputs=aggregate_outputs=0;details=None
    try:
        leases,details=acquire_subjects(b,leases)
        offset_global=0
        for layer,shape,n in LAYERS:
            p,pa,pd=images[(layer,"parent")];e,ea,ed=images[(layer,"candidate")]
            need(len(p)==len(e)==4*n,"COMPLETE_LAYER_BYTE_DOMAIN")
            local_records=[];offset=0;page_index=0
            while offset<n:
                b.due(12);count=min(1024,n-offset)
                source=page_input(p,e,offset,count)
                b.counts["page_reference_calls"]+=1
                expected=ref.page_reference(source)
                b.counts["complete_word_pairs"]+=count
                identity={"layer":layer,"shape":list(shape),"layer_word_offset":offset,
                  "global_word_offset":offset_global+offset,"words":count,"page_in_layer":page_index,
                  "parent_image":pd,"candidate_image":ed,
                  "parent_input_artifact":pa,"candidate_input_artifact":ea,
                  "parent_slice_sha256":sha(p[4*offset:4*(offset+count)]),
                  "candidate_slice_sha256":sha(e[4*offset:4*(offset+count)]),
                  "packing":"32_BYTE_HEADER_THEN_P_i_E_i_F32LE_INTERLEAVED"}
                output,receipt=invoke(b,leases["page"],"page",source,expected,identity)
                decode_page(output,count)
                local_records.append(output);all_records.append(output);call_receipts.append(receipt)
                aggregate_inputs+=len(source);aggregate_outputs+=len(output)
                offset+=count;page_index+=1
            need(offset==n and page_index==(n+1023)//1024,"EXHAUSTIVE_NONOVERLAPPING_LAYER_PAGES")
            source=merge_input(local_records,n,1)
            b.counts["merge_reference_calls"]+=1
            expected=ref.merge_reference(source)
            identity={"layer":layer,"words":n,"mode":1,"page_count":len(local_records),
              "ordered_page_sha256":[sha(raw) for raw in local_records],
              "original_binary64_threshold_bits":"3f747ae147ae147b",
              "independent_integer_reference_scope":"THIS_COMPLETE_LAYER"}
            output,receipt=invoke(b,leases["merge"],"merge",source,expected,identity)
            layer_results[layer]=dict(decode_final(output,n,1),words=n,pages=len(local_records))
            call_receipts.append(receipt);aggregate_inputs+=len(source);aggregate_outputs+=len(output)
            offset_global+=n
        need(offset_global==TOTAL_WORDS and len(all_records)==578
          and b.counts["page_reference_calls"]==578,"EXACT_FULL_THREE_LAYER_COVERAGE")
        source=merge_input(all_records,TOTAL_WORDS,2)
        b.counts["merge_reference_calls"]+=1;expected=ref.merge_reference(source)
        identity={"layer":"GLOBAL","words":TOTAL_WORDS,"mode":2,"page_count":578,
          "ordered_page_sha256":[sha(raw) for raw in all_records],
          "original_binary64_threshold_bits":"3f647ae147ae147b",
          "global_merges_original_578_page_records_not_layer_decisions":True}
        output,receipt=invoke(b,leases["merge"],"merge",source,expected,identity)
        global_result=decode_final(output,TOTAL_WORDS,2);call_receipts.append(receipt)
        aggregate_inputs+=len(source);aggregate_outputs+=len(output)
        need(aggregate_inputs==4932416 and aggregate_outputs==94016
          and len(call_receipts)==582 and b.counts["complete_word_pairs"]==591104
          and b.counts["page_reference_calls"]==578 and b.counts["merge_reference_calls"]==4
          and b.counts["native_runner_entries"]==b.counts["native_runner_terminal_returns"]==
              b.counts["native_calls_reported"]==b.counts["native_full_success_cases"]==582
          and not b.active_frames and b.counts["compile_entries"]==
              b.counts["reference_runner_entries"]==0,"COMPLETE_582_PHYSICAL_AND_REFERENCE_ACCOUNTING")
        known_complete=True
        releases={label:b.release(leases[label]) for label in ("page","merge")}
        sql=compare_after(b,sql_before,leases)
        exact_pass=all(r["decision"]=="PASS" for r in layer_results.values()) and global_result["decision"]=="PASS"
        index=create(b.out/"ALL_582_CALLS.private.json",wire(call_receipts))
        return {"status":"completed_exact_gate_evaluation","all_582_outputs_equal_independent_integer_reference":True,
          "layers":layer_results,"global":global_result,"exact_additional_gate_pass":exact_pass,
          "old_and_new_budget_gates_pass":bool(capture["original_cpu_gate_accepted"] and exact_pass),
          "all_new_leases_released":True,"new_leases":leases,"releases":releases,
          "retained_subjects":details,"SQL_transition":sql,"call_index":index,
          "whole_A_scope":"THREE_COMPLETE_EFFECTIVE_MATRICES_NOT_591104_EDITABLE_A_PARAMETERS",
          "full_original_F32_word_pairs":591104,"native_page_calls":578,"native_merge_calls":4,
          "native_input_bytes":aggregate_inputs,"native_mutable_output_bytes":aggregate_outputs,
          "native_code_bytes_written_to_disposable_files":12837632,
          "host_page_reference_calls":578,"host_merge_reference_calls":4,
          "host_F32_words_decoded_in_reference":1182208,"host_merge_record_visits":1156,
          "scientific_child_processes":582,"new_VM_reference_cases":0,"new_compiler_calls":0,
          "full_native_refinement_for_arbitrary_images_proved":False}
    finally:
        if not known_complete or b.counts["sdk_release_completed"]!=2:
            b.unknown=True
            b.record({"event":"FAILED_SCOPE_PRESERVE_REAL_SQL_AND_LEASES","new_observed_leases":leases,
              "all_native_computations_confirmed":known_complete,
              "automatic_release_retry_or_retire":False,
              "original_SQL_journal_host_cgroup_required":True})
