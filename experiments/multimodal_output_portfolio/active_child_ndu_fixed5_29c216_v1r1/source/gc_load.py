"""Root-only loaded experiment boundary: fixed old files, no target/model access."""
from pathlib import Path
import json
import numpy as np
import qvi_batch as q
import ndu_weighted_driver as driver
import modal_native_adapter as native
from native_c0_client import NativeClient
from modal_recording import Recorder,cost
import mm4_inputs,mm4_restore,saved_checkpoint,hl_contract,mm4_fees
import gc_contract as C
import gc_runtime_contract as R
import gc_io as io
from gc_capture import Capture
from gc_qualification import run_loaded

def _ledger(rec,expected):
    value=rec.record()
    if len(rec.rows)!=expected or rec.failed or rec.reserved!=rec.limits or rec.returned_work!=rec.limits:
        raise ValueError("Exact original independent input/checkpoint recorder")
    return value

def run(root,source_sha,store,client_slot):
    root=Path(root);paired=root/"dependencies/active/dependencies/joint/dependencies/paired"
    base_root=paired/"dependencies/base";capture=Capture(store);retain=capture.snapshot
    capture.set_phase("public_source")
    raw=io.read_file(paired/"metadata/PUBLIC_INPUT_BINDING.original.json",R.META_CAP)
    if io.sha(raw)!=hl_contract.PUBLIC_SOURCE:raise ValueError("Original two-development input source")
    admitted=mm4_inputs.admit_public_binding(json.loads(raw),str(base_root))
    C.keep(retain,"gc.original_public_source",{"raw":raw,"admitted":admitted})
    capture.set_phase("inputs")
    ir=Recorder(cost(decode=8),capture.retain,max_calls=128)
    public=mm4_inputs.load_public(admitted,ir)
    base,kernel=mm4_restore.load(admitted,recorder=ir)
    C.keep(retain,"gc.original_input_ledger",_ledger(ir,65))
    capture.set_phase("checkpoint")
    metadata=io.read_json(paired/"metadata/JOINT_CHECKPOINT_METADATA.json",R.META_CAP)
    cr=Recorder(cost(),capture.retain,max_calls=64)
    owner,control=saved_checkpoint.load(base,kernel,metadata,recorder=cr)
    C.keep(retain,"gc.original_checkpoint_ledger",_ledger(cr,61))
    C.keep(retain,"gc.fixed_loaded_boundary",{"base":base,"kernel":kernel,"owner":owner,"control":control,
        "cohort_identity":public["cohort_identity"],"checkpoint_metadata":metadata,
        "packets":public["packets"],"embeddings":public["embeddings"],
        "foundation_encoder_load_or_forward":False,"new_target_reads":0})
    fee_raw=io.read_file(base_root/"bindings/ORIGINAL_T_FEE_CONTRACT.txt",R.META_CAP)
    C.keep(retain,"gc.original_fee_source",{"raw":fee_raw,"sha256":io.sha(fee_raw)})
    price=C.call(retain,"gc.original_fixed_price",mm4_fees.policy,io.sha(fee_raw))
    native_origin=io.read_json(base_root/"bindings/NATIVE_ORIGIN.json",R.META_CAP)
    binding=native_origin["binding"]
    executable=io.read_file(binding["binary_path"],16<<20,
        {"bytes":native_origin["binary_bytes"],"sha256":binding["binary_sha256"]})
    C.keep(retain,"gc.original_native_executable_admission",{"binding":binding,"file":io.pin(executable),
        "origin":native_origin,"new_build":False})
    del executable
    capture.set_phase("fresh_native_session")
    client=NativeClient(binding,retain=capture.native,before_compute=capture.gate)
    client_slot.append(client)
    adapter=native.ModalNativeAdapter(q,driver,client)
    provider_source=io.read_json(root/"SOURCE_MANIFEST.json",R.META_CAP)["files"]["source/gc_terminal.py"]["sha256"]
    result=run_loaded(base,owner,control,kernel,tuple(public["packets"]),
        tuple(public["embeddings"]),price,adapter,source_sha=source_sha,
        provider_source=provider_source,retain=retain,set_phase=capture.set_phase)
    capture.set_phase("native_close")
    client.close()
    C.keep(retain,"gc.complete_capture_counts_before_checks",capture.record())
    expected={k:v for k,v in C.matrix().items() if k not in {
        "rows_per_forward","columns_per_context","native_LINEARIZE","native_VJP",
        "new_targets","encoder_forwards","hard_codec_calls","optimizer_steps"}}
    expected.update({"initial_forwards":10,"native_command_HELLO":1,
        "native_command_LINEARIZE":40,"native_command_VJP":8,"native_command_QUIT":1,
        "native_callbacks":199,"actual_rows":10})
    counts=capture.require_counts(expected)
    C.keep(retain,"gc.actual_count_admission",counts)
    result.update({"actual_counts":counts,"native_terminal_complete":not client.failed and client.closed,
        "native_commands":client.sequence,"native_contexts":len(client.contexts),
        "native_io_seconds":client.io_seconds,"complete_capture_count_record":capture.record(),
        "source_namespace":R.ROOT,"checkpoint_sha256":metadata["sha256"],
        "packet_identities":tuple(p.identity for p in public["packets"]),
        "cohort_identity":public["cohort_identity"],
        "fixed_reference_scope":"same exposed P18_08/P31_06 development inputs; no heldout claim"})
    C.keep(retain,"gc.actual_loaded_complete_result",result)
    return result

