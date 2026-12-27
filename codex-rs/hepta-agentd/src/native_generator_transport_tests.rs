use super::*;

fn observation_fixture() -> (
    NativeGeneratorPlanV1,
    BTreeMap<&'static str, Value>,
    Value,
    Digest32,
    Value,
) {
    let plan = NativeGeneratorPlanV1::from_profile(
        &super::super::tests::profile(),
        Digest32::of_bytes(b"binding"),
    )
    .expect("plan");
    let calls = plan
        .calls
        .iter()
        .map(|row| row.map(|v| v.to_string()))
        .collect::<Vec<_>>();
    let request = BTreeMap::from([
        ("calls", json!(calls)),
        ("request_id", json!("request:test")),
        ("profile_transport_sha256", json!(plan.binding.to_string())),
        ("schema", json!("hepta.q32.private-consumer-request.v1")),
    ]);
    let operator = json!({"artifact":{"id":"artifact:test", "sha256":IMAGE, "uri":"hia://artifacts/test"},
        "generation":"1", "slot":"slot:test", "abi":{"test":"exact equality"}});
    let config = Digest32::of_bytes(b"configuration");
    let rows = plan
        .expected
        .iter()
        .enumerate()
        .map(|(i, v)| {
            json!({"index":i, "arguments":request["calls"][i],
        "status":"returned", "value":v.to_string()})
        })
        .collect::<Vec<_>>();
    let observation = json!({"schema":"hepta.q32.private-consumer-observation.v1", "scope":"numeric_observation_only",
        "request_id":request["request_id"], "profile_transport_sha256":request["profile_transport_sha256"],
        "request_sha256":Digest32::of_bytes(&serde_json::to_vec(&request).expect("encode request")).to_string(),
        "config_sha256":config.to_string(), "artifact":operator["artifact"], "generation":operator["generation"],
        "abi":operator["abi"], "outcome":"observed", "planned_calls_complete":true,
        "lease":{"slot":operator["slot"], "generation":operator["generation"], "artifact":operator["artifact"]},
        "release":{"released":true, "generation":operator["generation"]}, "calls":rows});
    (plan, request, operator, config, observation)
}

#[test]
fn observation_binding_rejects_wrong_values_order_generation_and_unknown_termination() {
    let (plan, request, operator, config, good) = observation_fixture();
    verify_observation(
        &plan,
        &request,
        &operator,
        config,
        &serde_json::to_vec(&good).expect("JSON"),
    )
    .expect("consistent fixture");
    let mut numeric = good.clone();
    numeric["calls"][0]["value"] = json!(plan.expected[0]);
    assert!(
        verify_observation(
            &plan,
            &request,
            &operator,
            config,
            &serde_json::to_vec(&numeric).expect("JSON"),
        )
        .is_err()
    );
    for pointer in [
        "/request_sha256",
        "/profile_transport_sha256",
        "/config_sha256",
        "/generation",
        "/artifact/sha256",
        "/lease/slot",
        "/release/generation",
        "/calls/0/value",
        "/calls/0/status",
        "/calls/0/arguments/0",
    ] {
        let mut bad = good.clone();
        *bad.pointer_mut(pointer).expect("field") = json!("substituted");
        assert!(
            verify_observation(
                &plan,
                &request,
                &operator,
                config,
                &serde_json::to_vec(&bad).expect("JSON")
            )
            .is_err(),
            "{pointer}"
        );
    }
    let mut bad = good.clone();
    // The count check and exact indices reject truncation and reordered rows.
    bad["calls"].as_array_mut().expect("rows").pop();
    assert!(
        verify_observation(
            &plan,
            &request,
            &operator,
            config,
            &serde_json::to_vec(&bad).expect("JSON")
        )
        .is_err()
    );
    bad = good.clone();
    bad["calls"].as_array_mut().expect("rows").swap(0, 1);
    assert!(
        verify_observation(
            &plan,
            &request,
            &operator,
            config,
            &serde_json::to_vec(&bad).expect("JSON")
        )
        .is_err()
    );
    for pointer in ["/planned_calls_complete", "/release/released"] {
        bad = good.clone();
        *bad.pointer_mut(pointer).expect("field") = json!(false);
        assert!(
            verify_observation(
                &plan,
                &request,
                &operator,
                config,
                &serde_json::to_vec(&bad).expect("JSON")
            )
            .is_err()
        );
    }
}

/// This explicitly ignored qualification uses the real fixed service. Ordinary
/// unit tests neither discover a service nor execute external native code.
#[tokio::test]
#[ignore = "requires an operator-pinned private service and a new persistent qualification directory"]
async fn actual_private_consumer_roundtrip_and_historical_replay() {
    use std::os::unix::fs::OpenOptionsExt;
    let executable_path = std::env::current_exe().expect("test executable");
    let executable_sha256 = Digest32::of_reader(
        std::fs::File::open("/proc/self/exe").expect("executing image"),
        4_u64 << 30,
    )
    .expect("executing image digest");
    let path = std::env::var_os("HEPTA_NATIVE_GENERATOR_QUALIFICATION_CONFIG")
        .expect("explicit qualification config");
    let raw = read_owned(&PathBuf::from(path), 32_768).expect("private qualification input");
    let v: Value = serde_json::from_slice(&raw).expect("configuration");
    let text = |name: &str| v[name].as_str().expect("configuration string").to_owned();
    let spool = PathBuf::from(text("spool_root"));
    private_directory(&spool).expect("operator created private spool");
    let fence = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(spool.join("HOST_FENCE.bin"))
        .expect("new task-owned fence");
    let config = NativeGeneratorConfigV1 {
        interpreter: PathBuf::from(text("interpreter")),
        interpreter_sha256: text("interpreter_sha256").parse().expect("digest"),
        consumer_script: PathBuf::from(text("consumer_script")),
        operator_config: PathBuf::from(text("operator_config")),
        operator_config_sha256: text("operator_config_sha256").parse().expect("digest"),
        spool_root: spool.clone(),
        maximum_wall: Duration::from_secs(45),
        evidence_time_unit: NativeGeneratorTimeUnitV1::UnixMilliseconds,
    };
    let mut native = PrivateNativeGeneratorV1::open(config, fence).expect("fixed consumer");
    let binding = Digest32::of_bytes(b"native-generator-Rust-transport-qualification-20261227-v1");
    let plan = NativeGeneratorPlanV1::from_profile(&super::super::tests::profile(), binding)
        .expect("production Rust plan");
    let calls = plan.calls.len();
    let clock = native.evidence_now().expect("host clock");
    native
        .verify(plan)
        .await
        .expect("actual private service return");
    let directories = std::fs::read_dir(&spool)
        .expect("spool")
        .map(Result::unwrap)
        .filter(|row| row.file_type().expect("file type").is_dir())
        .collect::<Vec<_>>();
    assert_eq!(directories.len(), 1);
    let directory = directories[0].path();
    let process =
        read_owned(&directory.join("PROCESS.json"), 4096).expect("actual process receipt");
    let output =
        read_owned(&directory.join("STDOUT.json"), MAX_OUTPUT).expect("actual observation");
    let plan = NativeGeneratorPlanV1::from_profile(&super::super::tests::profile(), binding)
        .expect("same plan");
    native
        .verify(plan)
        .await
        .expect("historical replay without another process");
    assert_eq!(
        read_owned(&directory.join("PROCESS.json"), 4096).expect("unchanged process"),
        process
    );
    assert_eq!(
        read_owned(&directory.join("STDOUT.json"), MAX_OUTPUT).expect("unchanged observation"),
        output
    );
    let receipt = json!({"scope":"actual fixed private service numeric transport; test profile, no owner admission or signatures",
        "actual_call_observations":calls,"replayed_observations":calls,"image_sha256":IMAGE,"test_executable":executable_path.display().to_string(),"test_executable_sha256":executable_sha256.to_string(),
        "host_clock_unix_ms":clock.to_string(),"process_receipt_sha256":Digest32::of_bytes(&process).to_string(),
        "observation_sha256":Digest32::of_bytes(&output).to_string(),"passed":true});
    new_file(
        &spool.join("QUALIFICATION.json"),
        &serde_json::to_vec_pretty(&receipt).expect("receipt"),
    )
    .expect("durable receipt");
}
