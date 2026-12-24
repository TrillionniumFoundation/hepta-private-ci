"""Narrow source adapter: 24 historical origins, 22 reused bytes, two explicit epoch replacements."""
from pathlib import Path

EPOCH_ROOT=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/epoch_v3")
EPOCH_SOURCE=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/epoch_review_v3")
EPOCH_SOURCE_PIN=dict(bytes=987,sha256="4463d4d1b3f53ac05c7b71fb767b550d0c371b78cd1a0a5417ca96d9ae82bf1b")
VERIFY_PIN=dict(bytes=1532,sha256="1c2af379bf2f8c072080b5afac9d6afc8211b3730d523f629d0e34310cc5df03")
INSTALL_PIN=dict(bytes=1213,sha256="52d065a9d8daf74bf5ad8a8e4cda64f50ce1dc6e28051ffb9ca9f803ec446208")


def bind_epoch(prior,raw):
    need=prior.need;binding=prior.raw_json(raw)
    need(len(raw)<=65536 and type(binding) is dict and set(binding)=={"schema","actual",
         "epoch_root","epoch_source_manifest","verification_source_manifest","install_source_manifest",
         "epoch_H","files"},"small_complete_epoch_binding")
    need(binding["schema"]=="hepta.e96.explicit-physical-epoch-binding.v1"
         and binding["actual"] is True and binding["epoch_root"]==str(EPOCH_ROOT)
         and binding["epoch_source_manifest"]==EPOCH_SOURCE_PIN
         and binding["verification_source_manifest"]==VERIFY_PIN
         and binding["install_source_manifest"]==INSTALL_PIN,"fixed_explicit_epoch_sources")
    actual=binding["epoch_H"]
    need(type(actual) is dict and set(actual)=={"job_id","request_digest","exit_code","complete",
         "durable","terminal_confirmed","stdout_eof","stderr_eof"}
         and type(actual["job_id"]) is str and 1<=len(actual["job_id"])<=64
         and type(actual["request_digest"]) is str and len(actual["request_digest"])==64
         and all(c in "0123456789abcdef" for c in actual["request_digest"])
         and type(actual["exit_code"]) is int and actual["exit_code"]==0
         and all(actual[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "Root_verified_actual_D3_H0_not_future_success")
    pins=binding["files"]
    need(type(pins) is dict and set(pins)=={"RESULT.json","MANIFEST.json","RUNTIME_EPOCH.json",
         "RUNTIME_EXTRA.json","LOADED_MODULES.json"},"five_fixed_epoch_artifact_pins")
    for pin in pins.values():
        need(type(pin) is dict and set(pin)=={"bytes","sha256"}
             and type(pin["bytes"]) is int and 0<pin["bytes"]<=32<<20
             and type(pin["sha256"]) is str and len(pin["sha256"])==64
             and all(c in "0123456789abcdef" for c in pin["sha256"]),"epoch_artifact_identity")
    need(pins["MANIFEST.json"]["bytes"]<=65536 and pins["RUNTIME_EPOCH.json"]["bytes"]<=65536,
         "assembly_reads_only_small_epoch_documents")
    prior.read(EPOCH_SOURCE/"SOURCE_MANIFEST.json",EPOCH_SOURCE_PIN)
    mf_raw,mf_pin=prior.read(EPOCH_ROOT/"MANIFEST.json",pins["MANIFEST.json"])
    mf=prior.raw_json(mf_raw)
    need(set(mf)==set(pins)-{"MANIFEST.json"} and all(mf[n]==pins[n] for n in mf),
         "actual_epoch_manifest_full_pin_join")
    profile_raw,profile_pin=prior.read(EPOCH_ROOT/"RUNTIME_EPOCH.json",pins["RUNTIME_EPOCH.json"])
    profile=prior.raw_json(profile_raw)
    need(profile["schema"]=="hepta.e96.new-physical-runtime-epoch.v1",
         "new_runtime_profile_not_old_equal_epoch_claim")
    return profile_raw,dict(epoch_H=actual,epoch_manifest=mf_pin,runtime_profile=profile_pin,
        runtime_payloads_full_verification_pending_metadata=True,
        full_RESULT_LOADED_MODULES_and_EXTRA_consumed_here=False)


def mechanical_contract(prior,consumer,legacy,audit,local_pins,origin_pins,profile_pin):
    need,safe_name=prior.need,prior.safe_name
    need(consumer==dict(PARENT=prior.MECHANICAL_PARENT,PARENT_FREEZE=prior.MECHANICAL_FREEZE,PARENT_SHA=prior.MECHANICAL_SHA),
         "unchanged_original_mechanical_consumer")
    need(legacy["schema"]=="hepta.root-law-bias.mechanical.v1"
         and legacy["parent_commit"]==consumer["PARENT"]
         and legacy["parent_freeze_sha256"]==consumer["PARENT_SHA"]
         and set(legacy["files"])==set(prior.LEGACY_MECHANICAL_TARGETS),"original_24_mechanical_contract")
    parent=Path(consumer["PARENT_FREEZE"]).parent
    replacements={"execution/RUNTIME.json":profile_pin,
        "execution/runtime_extra.py":dict(bytes=2989,
            sha256="6d8e3f0a258973410982161796dd95cc266934e473061ef33d77ebde9f2d604c")}
    observed,historical,new_epoch={},{},{}
    for name,row in legacy["files"].items():
        need(type(row) is dict and set(row)=={"path","bytes","sha256"},"legacy_mechanical_row_schema")
        original=Path(row["path"]);safe_name(name)
        need(original.is_absolute() and original.is_relative_to(parent)
             and ".." not in original.parts,"legacy_mechanical_origin_scope")
        pin={k:row[k] for k in ("bytes","sha256")}
        need(type(pin["bytes"]) is int and pin["bytes"]>=0 and type(pin["sha256"]) is str
             and len(pin["sha256"])==64 and all(c in "0123456789abcdef" for c in pin["sha256"])
             and origin_pins[str(original)]==pin,"all_historical_mechanical_origin_bytes:"+name)
        historical[name]=dict(origin=str(original),identity=pin)
        if name in replacements:
            need(local_pins[name]==replacements[name],"explicit_runtime_epoch_replacement:"+name)
            new_epoch[name]=dict(origin=str(original),original_identity=pin,
                actual=local_pins[name],original_bytes_reused=False)
        else:
            need(local_pins[name]==pin,"legacy_mechanical_actual_bytes:"+name)
            observed[name]=dict(origin=str(original),identity=pin)
    need(len(observed)==22 and set(new_epoch)==set(replacements),"exact_22_reused_and_2_new_epoch")
    need(audit["schema"]=="hepta.strict-margin.endpoint-mechanical-references.v1"
         and type(audit["executed_research_modules"]) is int and audit["executed_research_modules"]==0
         and set(audit["files"])==set(prior.STRICT_MECHANICAL_TARGETS),"separate_strict_8_audit_contract")
    audited={}
    for name,row in audit["files"].items():
        need(type(row) is dict and {"origin","bytes","sha256","publication"}<=set(row)
             and set(row)<={"origin","bytes","sha256","publication","scope"},"strict_origin_row_schema")
        origin=Path(row["origin"]);safe_name(name)
        need(origin.is_absolute() and ".." not in origin.parts,"strict_origin_absolute_path")
        pin={k:row[k] for k in ("bytes","sha256")}
        need(type(pin["bytes"]) is int and pin["bytes"]>=0 and type(pin["sha256"]) is str
             and len(pin["sha256"])==64 and all(c in "0123456789abcdef" for c in pin["sha256"])
             and local_pins[name]==pin and origin_pins[str(origin)]==pin,
             "strict_audit_actual_bytes:"+name)
        audited[name]=dict(origin=str(origin),identity=pin,publication=row["publication"])
    need(set(observed).isdisjoint(audited),"separate_legacy_and_strict_target_sets")
    return dict(historical_legacy_count=len(historical),unchanged_legacy_count=len(observed),
        new_epoch_count=len(new_epoch),strict_audit_count=len(audited),
        historical_legacy_sources=historical,unchanged_legacy_sources=observed,
        new_epoch_sources=new_epoch,strict_audit_sources=audited,
        inherited_upstream_validator_unchanged=False,model_calls=0,LP_solves=0)
