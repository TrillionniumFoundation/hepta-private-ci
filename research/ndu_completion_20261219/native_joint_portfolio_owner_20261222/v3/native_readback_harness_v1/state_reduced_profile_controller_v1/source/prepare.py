"""Fresh named copies and adopted saved locks; zero Cargo, metadata or Native calls."""
import json
import os
import sys
import traceback
from control_common import (BASE,ROOT,OWN,META,PROFILE,PROFILE_SHA,ADMISSION,ADMISSION_SHA,
    need,identity,read_json,source_and_auth,open_phase,locks)
from prerequisites import same_lock_bytes,checked_manifest
from profile_gate import capture_profile,compare_profiles

def adopt_locks(config,prepared,guard):
    import owned_copy
    fixed=read_json(BASE/"PREREQUISITES.json")["admitted_locks"]
    seed={row["path"]:row for row in prepared["files"]}
    meter,records=dict(bytes=0,files=0),[]
    for stage in ("core","state_id"):
        target=ROOT/"harness/prepared_v1"/stage
        source=META/"harness/prepared_v1"/stage
        need(identity(target/"Cargo.toml")["sha256"]==fixed[stage]["Cargo.toml"]["sha256"],
             "ORIGINAL_MANIFEST_BYTES")
        previous=identity(target/"Cargo.lock")
        need(previous["sha256"]==seed[stage+"/Cargo.lock"]["sha256"],"NEW_COPY_SEED_LOCK")
        temporary=target/"Cargo.lock.admitted"
        record=owned_copy.copy_regular(source/"Cargo.lock",temporary,guard,meter,
                                      fixed[stage]["Cargo.lock"])
        guard.check()
        os.replace(temporary,target/"Cargo.lock")
        record.update(adopted_from_saved_metadata=True,replaced_only_new_seed=previous,
                      final_target=str(target/"Cargo.lock"))
        records.append(record)
        records.append(owned_copy.copy_regular(source/"LOCK_ADMISSION.json",
            target/"LOCK_ADMISSION.json",guard,meter,fixed[stage]["LOCK_ADMISSION.json"]))
        fd=os.open(target,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    same_lock_bytes(locks(config),fixed)
    return dict(files=records,meter=meter,metadata_executed=False)

def main():
    need(len(sys.argv)==1,"FIXED_PREPARE_ARGUMENTS")
    phase="prepare_owned"
    auth,source_sha,config,manifest,prepared,bp,isolation,helpers=source_and_auth(phase)
    fd,logdir,guard,isolate_evidence=open_phase(phase,auth,source_sha,bp,isolation)
    try:
        evidence,failure=dict(isolation=isolate_evidence),None
        try:
            import owned_copy
            evidence["native_before"]=helpers.native_snapshot(config)
            evidence["prior_failed_build"]=read_json(BASE/"PREREQUISITES.json")["failed_previous_build"]
            for name in ("tmp","core_target","state_id_target"):
                (ROOT/name).mkdir(exist_ok=False)
            evidence["harness_copy"]=owned_copy.copy_harness(config,manifest,prepared,ROOT,guard)
            evidence["adopted_locks"]=adopt_locks(config,prepared,guard)
            before,record=capture_profile("profile_before",logdir,config,helpers,guard,bp)
            evidence["profile_before"]=record
            need(before["admitted"] is True,"PROFILE_SOURCE_ADMISSION")
            evidence["cache_copy"]=owned_copy.copy_cache(config,ROOT,guard)
            helpers.frozen_inputs(config)
            helpers.owned_sources(ROOT,config,manifest,prepared)
            evidence["native_after"]=helpers.native_snapshot(config)
            evidence["locks_after"]=locks(config)
            need(evidence["native_before"]==evidence["native_after"],"NATIVE_SOURCE_CHANGED")
            after,record=capture_profile("profile_after",logdir,config,helpers,guard,bp)
            evidence["profile_after"]=record
            compare_profiles(before,after)
            evidence["profile_sources_unchanged"]=True
            evidence["sources_after"]={"controller":checked_manifest(BASE,source_sha),
                "profile":checked_manifest(PROFILE,PROFILE_SHA),
                "admission":checked_manifest(ADMISSION,ADMISSION_SHA)}
            evidence["final_storage_before_report"]=guard.scan()
            guard.check()
        except Exception as error:
            failure=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
        report=dict(schema="hepta.native-state-reduced-profile.prepare-result.v1",phase=phase,
            controller_source_sha256=source_sha,profile_manifest_sha256=PROFILE_SHA,
            succeeded=failure is None,failure=failure,evidence=evidence,actual_commands=[],
            usage=guard.snapshot(),Cargo_calls=0,Native_calls=0,old_Rust_tests=0,
            outer_H_terminal_still_required=True,prior_profile_compile_inherited=False,
            storage_scope="new owned ROOT only; retained previous roots are additional historical usage")
        item=bp.write_json(logdir/"RESULT.json",report)
        print(json.dumps(dict(result=item,succeeded=report["succeeded"]),sort_keys=True),flush=True)
        if report["succeeded"]:guard.check()
        return 0 if report["succeeded"] else 1
    finally:
        os.close(fd)

if __name__=="__main__":
    sys.exit(main())
