//! Real private-file fixtures. These never launch a neural process or certify one.
use super::*;
use std::os::unix::fs::PermissionsExt;

struct Fixture { _temp:tempfile::TempDir, root:PathBuf, manifest:ModelManifest }
fn fixture()->Fixture {
    let temp=tempfile::tempdir().unwrap();
    let root=temp.path().join("audio_control");
    std::fs::create_dir(&root).unwrap();
    std::fs::set_permissions(&root,std::fs::Permissions::from_mode(0o700)).unwrap();
    let gate=json!({"all_shards_verified":true,"tensor_keys":1260,"audio_keys":921,
        "original_shard_bytes":16075690238_u64,
        "shards":artifact::SHARDS.iter().map(|(name,size,sha)|json!({"name":name,"bytes":size,"sha256":sha})).collect::<Vec<_>>()});
    let raw=io::json(&gate).unwrap();
    let manifest=ModelManifest {model_id:"fixture".into(),model_digest:"a".repeat(64),
        weights_digest:Digest32::of_bytes(&raw[..raw.len()-1]).to_string(),tokenizer_digest:"b".repeat(64),
        preprocessor_digest:"c".repeat(64),quantization_digest:"d".repeat(64),
        runtime_digest:"e".repeat(64),device_digest:"f".repeat(64),maximum_tokens:32};
    let manifest_value:Value=serde_json::from_slice(&canonical_manifest(&manifest).unwrap()).unwrap();
    let memory=json!({"profile":MEMORY,"kind":"ready_observation",
        "process":{"VmRSS_bytes":2048,"VmHWM_bytes":4096,"ru_maxrss_process_bytes":4096},
        "ready_process_peak_bytes":4096,"visible_device_count":1,"device_index":0,
        "device_total_bytes":2048,"device_free_bytes_at_observation":1024,
        "charged_memory_bytes":6144,"exact_selected_model_bytes":null,
        "future_bound_claimed":false,"pre_enforced_limit_claimed":false,
        "exclusive_device_claimed":false,"shared_device_capacity_charged_in_full":true});
    let ready=json!({"schema":format!("{PROFILE}.ready"),"run_id":"fixture","pid":7,
        "source_freeze_sha256":"1".repeat(64),"source_publication":"2".repeat(40),
        "manifest":manifest_value,"manifest_digest":Digest32::of_bytes(&canonical_manifest(&manifest).unwrap()).to_string(),
        "checkpoint":gate,"memory":memory});
    let mut writer=Mailbox::open(&root).unwrap();
    let pin=writer.write("READY.json",&ready).unwrap();
    writer.write("OWNER_READY.json",&json!({"schema":format!("{PROFILE}.owner-ready"),
        "run_id":"fixture","actual_owned_pid":7,"ready":pin,
        "source_freeze_sha256":"1".repeat(64),"source_publication":"2".repeat(40)})).unwrap();
    writer.close().unwrap();
    Fixture {_temp:temp,root,manifest}
}
fn open(f:&Fixture,profile:AudioMemoryAdmissionV1)->(AudioOwnerDriverV1,AudioOwnerControlV1,ModelManifest) {
    AudioOwnerDriverV1::open(&f.root,"fixture",&"1".repeat(64),&"2".repeat(40),profile).unwrap()
}
#[test]
fn audio_owner_exact_memory_is_unsupported_without_attach() {
    let f=fixture(); let(mut d,_,m)=open(&f,AudioMemoryAdmissionV1::ExactSelectedModel);
    assert_eq!(d.load_with_budget(&m,u64::MAX),Err(Error::FeatureContract));
    assert!(d.last_error.as_ref().unwrap().contains("Unsupported"));
    assert!(!f.root.join("ATTACH.json").exists());
}
#[test]
fn audio_owner_resource_grant_is_checked_before_attach() {
    let f=fixture(); let(mut d,_,m)=open(&f,AudioMemoryAdmissionV1::ObservedOwnerUpperBound);
    assert_eq!(d.load_with_budget(&m,6143),Err(Error::ModelCapacity));
    assert!(!f.root.join("ATTACH.json").exists());
    assert!(!d.loaded);
}
#[test]
fn audio_owner_observation_never_claims_future_enforcement() {
    let f=fixture(); let(d,_,_)=open(&f,AudioMemoryAdmissionV1::ObservedOwnerUpperBound);
    assert_eq!(d.bound(&d.control.0.ready).unwrap(),6144);
    let mut value=d.control.0.ready.clone();
    value["memory"]["future_bound_claimed"]=json!(true);
    assert!(d.bound(&value).is_err());
    value=d.control.0.ready.clone();
    value["memory"]["process"]["VmHWM_bytes"]=json!(8192);
    assert!(d.bound(&value).is_err()); // Charge cannot silently omit a larger observed peak.
}
#[test]
fn audio_owner_cancel_consumes_one_create_only_attempt() {
    let f=fixture(); let(d,c,_)=open(&f,AudioMemoryAdmissionV1::ExactSelectedModel);
    c.cancel().unwrap();
    let bytes=std::fs::read(f.root.join("CANCEL.json")).unwrap();
    assert!(c.cancel().is_err());
    assert_eq!(std::fs::read(f.root.join("CANCEL.json")).unwrap(),bytes);
    assert_eq!(d.read("CANCEL.json").unwrap().unwrap().0["run_id"],"fixture");
    assert!(!f.root.join("REQUEST.json").exists());
}
#[test]
fn audio_owner_partial_attach_is_never_replayed() {
    let f=fixture();
    std::fs::write(f.root.join("ATTACH.json"),b"{").unwrap();
    let(mut d,_,m)=open(&f,AudioMemoryAdmissionV1::ObservedOwnerUpperBound);
    assert!(matches!(d.load_with_budget(&m,6144),Err(Error::DriverFailure(_))));
    assert!(matches!(d.load_with_budget(&m,6144),Err(Error::ModelMismatch)));
    assert_eq!(std::fs::read(f.root.join("ATTACH.json")).unwrap(),b"{");
    assert!(!f.root.join("ATTACH.json.closed").exists());
}
#[test]
fn audio_owner_exit_zero_without_echild_stays_indeterminate() {
    let f=fixture(); let(mut d,_,_)=open(&f,AudioMemoryAdmissionV1::ExactSelectedModel);
    let mut writer=Mailbox::open(&f.root).unwrap();
    writer.write("OWNER_TERMINAL.json",&json!({
        "schema":format!("{PROFILE}.owner-terminal"),"run_id":"fixture",
        "source_freeze_sha256":"1".repeat(64),"source_publication":"2".repeat(40),
        "process_terminal_observed":true,"original_owned_run":{"started":true,"pid_from_popen":7,"actual_wait_exit":0,
        "terminal_unreaped":{},"descendants":{"complete":false,"final_waitid":null}},
        "succeeded":true
    })).unwrap();
    writer.close().unwrap();
    assert!(d.wait_terminal(Instant::now()).is_err());
    assert!(!d.terminal_seen);
    assert!(d.terminal_record.is_some());
}
#[test]
fn audio_owner_ready_bytes_are_rechecked_before_attach() {
    let f=fixture(); let(mut d,_,m)=open(&f,AudioMemoryAdmissionV1::ObservedOwnerUpperBound);
    let p=f.root.join("READY.json");
    let mut bytes=std::fs::read(&p).unwrap(); bytes.push(b' ');
    std::fs::write(&p,&bytes).unwrap();
    assert!(matches!(d.load_with_budget(&m,6144),Err(Error::DriverFailure(_))));
    assert!(!f.root.join("ATTACH.json").exists());
}
#[test]
fn audio_owner_control_json_is_canonical_and_bound_to_source() {
    let f=fixture();
    assert_eq!(io::json(&json!({"z":{"b":2,"a":1},"a":u64::MAX})).unwrap(),
        b"{\"a\":18446744073709551615,\"z\":{\"a\":1,\"b\":2}}\n");
    assert!(AudioOwnerDriverV1::open(&f.root,"fixture",&"3".repeat(64),&"2".repeat(40),
        AudioMemoryAdmissionV1::ExactSelectedModel).is_err());
    assert!(!f.root.join("REQUEST.json").exists());
    assert_eq!(f.manifest.maximum_tokens,32);
}

#[test]
fn audio_owner_terminal_invalidates_one_shot_residency() {
    let f=fixture(); let(mut d,c,_)=open(&f,AudioMemoryAdmissionV1::ObservedOwnerUpperBound);
    d.loaded=true; // Only exercise the already-known terminal transition, not load qualification.
    let mut writer=Mailbox::open(&f.root).unwrap();
    writer.write("OWNER_TERMINAL.json",&json!({
        "schema":format!("{PROFILE}.owner-terminal"),"run_id":"fixture",
        "source_freeze_sha256":"1".repeat(64),"source_publication":"2".repeat(40),
        "process_terminal_observed":true,"succeeded":false,
        "original_owned_run":{"started":true,"pid_from_popen":7,"actual_wait_exit":-9,"terminal_unreaped":{},
            "descendants":{"complete":true,"final_waitid":"ECHILD","observed":[]}}
    })).unwrap();
    writer.close().unwrap();
    d.wait_terminal(Instant::now()).unwrap();
    assert!(d.terminal_seen); assert!(!d.loaded);
    assert!(c.cancel().is_err());
    let request=WorkerRequest {request_id:"next".into(),reservation_id:"r".into(),
        model_digest:"a".repeat(64),payload_digest:"b".repeat(64),maximum_tokens:32,deadline_ms:1,
        lease_payload_digest:"b".repeat(64),reservation_model_digest:"a".repeat(64),
        reservation_maximum_tokens:32,cancelled:false};
    let handle=DriverModelHandle {opaque_id:"fixture".into(),observed_memory_bytes:6144};
    assert_eq!(d.run(&handle,&request),Err(Error::ModelNotLoaded));
    assert!(!f.root.join("REQUEST.json").exists());
    d.unload(handle).unwrap();
    assert!(!f.root.join("CANCEL.json").exists());
}
#[test]
fn audio_owner_reaped_peak_is_cumulative_and_may_grow() {
    let f=fixture(); let(mut d,_,_)=open(&f,AudioMemoryAdmissionV1::ObservedOwnerUpperBound);
    let mut memory=d.control.0.ready["memory"].clone();
    memory["kind"]=json!("attach_observation"); memory["actual_owned_pid"]=json!(7);
    memory["owner_observed_vmrss_bytes"]=json!(4096); memory["owner_observed_vmhwm_bytes"]=json!(5120);
    memory["load_observed_host_charge_bytes"]=json!(5120);
    memory["charged_memory_bytes"]=json!(7168);
    memory["observation_is_not_an_atomic_future_guarantee"]=json!(true);
    memory["proc_status_identity"]=json!({"bytes":1,"sha256":"a".repeat(64)});
    assert_eq!(d.bound(&json!({"memory":memory.clone()})).unwrap(),7168);
    d.load_memory=Some(memory.clone());
    memory["kind"]=json!("reaped_owner_observation");
    memory["parent_reaped_children_peak_rss_bytes"]=json!(16384);
    memory["completed_host_charge_bytes"]=json!(16384);
    memory["charged_memory_bytes"]=json!(18432);
    memory["includes_prior_reaped_children"]=json!(true);
    memory["cumulative_peak_not_incremental_or_exact_model_usage"]=json!(true);
    memory["concurrent_process_tree_peak_claimed"]=json!(false);
    memory["model_child_reaped"]=json!(true);
    assert_eq!(d.bound(&json!({"memory":memory.clone()})).unwrap(),18432);
    memory["concurrent_process_tree_peak_claimed"]=json!(true);
    assert!(d.bound(&json!({"memory":memory})).is_err());
}
