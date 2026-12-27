// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Pure-data binder tests; no Runtime, Store, worker, or remote dispatch.
use super::*;
const REPORT: &[u8] = include_bytes!("hia_legacy_proof_v6_actual_report.json");
const INTENT: &[u8] = include_bytes!("hia_legacy_proof_v6_actual_intent.json");
const PROFILE: &[u8] = include_bytes!("hia_legacy_proof_v6_actual_profile.json");
fn profile() -> HiaWorkerProfile {
    serde_json::from_slice(PROFILE).unwrap()
}
fn arguments() -> Value {
    serde_json::from_slice::<Value>(INTENT).unwrap()["arguments"].clone()
}
fn report() -> Value {
    serde_json::from_slice(REPORT).unwrap()
}
fn config(p: &HiaWorkerProfile) -> RuntimeConfig {
    let mut v = json!({"state_dir":"/fixture/controller","controller_workspace_roots":["/fixture"],"hosts":{},"hia_worker":p});
    v["hosts"][&p.host] = json!({"ssh_target":"fixture.invalid","execution_mode":"operator","remote_state_dir":"/fixture/native","allow_execute":true,"allow_write":true,"allowed_read_path_prefixes":["/"],"allowed_write_path_prefixes":["/"]});
    serde_json::from_value(v).unwrap()
}
fn prepared(p: &HiaWorkerProfile, args: Value) -> Result<PreparedRequest> {
    prepare_request(&config(p), "hia_verify", args, Path::new("/fixture"))
}
fn check_report(v: &Value) -> Result<Value> {
    validate_report_with_contract(
        ContractView::current(),
        &prepared(&profile(), arguments())?,
        &canonical(v)?,
        0,
    )
}
fn pairs() -> Value {
    let b = include_bytes!("hia_legacy_61325_actual_domain_pairs_v1.json");
    assert_eq!(
        sha256(b),
        "0c3410fecc4df4149fa7945959a836488391c5b4907eb98989654704909d22b0"
    );
    serde_json::from_slice(b).unwrap()
}
#[test]
fn legacy_v6_original_full_report_and_producer_sources_bind_end_to_end() {
    assert!(hia_contract::LEGACY_61325_CONTRACT_SELECTED);
    assert_eq!(REPORT.len(), 4481);
    assert_eq!(
        sha256(REPORT),
        "6dedc612bd0b59844b09a64427695bf7456af291aa4c1f494d03fb89d575e7d9"
    );
    assert_eq!(
        sha256(INTENT),
        "d7ab0818d6d7751d1b611203d66c628d3a28672b70b2b5ccdb6fb529d40ab6a1"
    );
    assert_eq!(PROFILE.len(), 597);
    assert_eq!(
        sha256(PROFILE),
        "1c1a482e939ead708f837748aae173247cfb8a50bc130482e2179e890c58bf96"
    );
    for (bytes, digest) in [
        (
            include_bytes!("hia_legacy_proof_v6_producer.py").as_slice(),
            "f3f52f2b1e1195c26b442f33f17562cca1c2d49ed78ef981e78050fe336bc9ce",
        ),
        (
            include_bytes!("hia_legacy_proof_v6_worker.py").as_slice(),
            "0f24552a961dd7a3eb3b27fe0fa76f5f52e16b9420d09ea89b58f6e4d1b3a6da",
        ),
        (
            include_bytes!("hia_legacy_proof_v6_installation.py").as_slice(),
            "003ec857b42ebc939e1c6261b8924a8f4781b9fff683fcf254442d3d83a8914b",
        ),
        (
            include_bytes!("hia_legacy_proof_v6_service.py").as_slice(),
            "30c7a8ef473ac2f39e1a5c96f351218b4e45537a6750150d07a9287516297523",
        ),
    ] {
        assert_eq!(sha256(bytes), digest);
    }
    let p = prepared(&profile(), arguments()).unwrap();
    assert_eq!(
        p.worker.request_sha256,
        "5ade98af635ebfc4d1c1f2532d2594ec2fb42dd477843d949798aefb4f0e1d01"
    );
    assert_eq!(p.worker.profile_sha256, sha256(PROFILE));
    let r = validate_report_with_contract(ContractView::current(), &p, REPORT, 0).unwrap();
    assert_eq!(r, report()["response"]);
    assert_eq!(
        r["result"]["checks"][0]["execution_authority_granted"],
        false
    );
}
#[test]
fn legacy_v6_six_original_domain_pairs_pass_complete_result_binding() {
    let f = pairs();
    let mut seen = BTreeSet::new();
    for pair in f["pairs"].as_array().unwrap() {
        let name = pair["tool"].as_str().unwrap();
        seen.insert(pair["stage"].as_str().unwrap());
        ContractView::current()
            .validate_input(name, &pair["arguments"])
            .unwrap();
        ContractView::current()
            .validate_output(name, &pair["response"])
            .unwrap();
        validate_request_scope(name, &pair["arguments"], &profile()).unwrap();
        validate_result_bindings(name, &pair["arguments"], &pair["response"], &profile()).unwrap();
    }
    assert_eq!(
        seen,
        BTreeSet::from([
            "context",
            "candidate",
            "admission",
            "emit",
            "encoding",
            "evaluate"
        ])
    );
}
#[test]
fn legacy_v6_every_admitted_profile_field_and_future_absence_are_bound() {
    let base: Value = serde_json::from_slice(PROFILE).unwrap();
    let names: BTreeSet<_> = base
        .as_object()
        .unwrap()
        .keys()
        .map(String::as_str)
        .collect();
    assert_eq!(
        names,
        BTreeSet::from([
            "host",
            "python_executable",
            "working_directory",
            "state_root",
            "artifact_roots",
            "worker_sha256",
            "backend_sha256",
            "catalog_sha256",
            "timeout_seconds",
            "memory_max_bytes"
        ])
    );
    assert_eq!(
        canonical(&serde_json::to_value(profile()).unwrap()).unwrap(),
        PROFILE
    );
    for (field, replacement) in [
        ("host", json!("different")),
        ("python_executable", json!("/fixture/other-python")),
        ("working_directory", json!("/fixture/other-installation")),
        ("state_root", json!("/fixture/other-worker")),
        ("artifact_roots", json!(["/fixture/artifacts"])),
        ("worker_sha256", json!("11".repeat(32))),
        ("backend_sha256", json!("22".repeat(32))),
        ("catalog_sha256", json!("33".repeat(32))),
        ("timeout_seconds", json!(121)),
        ("memory_max_bytes", json!(1073741825_u64)),
    ] {
        let mut v = base.clone();
        v[field] = replacement;
        let p: HiaWorkerProfile = serde_json::from_value(v).unwrap();
        if let Ok(p) = prepared(&p, arguments()) {
            assert!(
                validate_report_with_contract(ContractView::current(), &p, REPORT, 0).is_err(),
                "{field}"
            );
        }
    }
    for field in [
        "native_helpers_manifest",
        "native_helpers_sha256",
        "worker_release_manifest",
        "worker_release_sha256",
        "worker_release_ledger_config",
        "worker_release_ledger_sha256",
        "typed_scalar_workspace_graph_manifest",
        "selfhost_compiler_manifest",
        "complete_pipeline_source_root",
        "hosted_scalar_object_lowering_manifest",
        "hosted_scalar_object_json_decode_manifest",
        "hosted_scalar_object_packet_manifest",
    ] {
        let mut v = base.clone();
        v[field] = json!(if field.ends_with("sha256") {
            "11".repeat(32)
        } else {
            "/fixture/unselected".into()
        });
        let p: HiaWorkerProfile = serde_json::from_value(v).unwrap();
        assert!(validate_legacy_61325_worker_fields(&p).is_err(), "{field}");
        assert!(pinned_profile(&p).is_err(), "{field}");
    }
    let mut v = base;
    v["unreviewed_legacy_extension"] = json!(true);
    assert!(serde_json::from_value::<HiaWorkerProfile>(v).is_err());
}
#[test]
fn legacy_v6_unknown_extensions_and_native_selection_presence_refuse() {
    for value in [Value::Null, json!("11".repeat(32))] {
        let mut v = report();
        v["native_helpers_sha256"] = value;
        assert!(check_report(&v).is_err());
    }
    let digest=sha256(&canonical(&json!({"schema":"hepta.hia.agent.proof-native-selection.v1","native_helpers_sha256":null})).unwrap());
    for value in [Value::Null, json!("11".repeat(32)), json!(digest)] {
        let mut v = report();
        v["response"]["result"]["checks"][0]["checker"]["native_selection_sha256"] = value;
        assert!(validate_pinned_legacy(
            &profile(),
            &arguments(),
            &v["response"]["result"]["checks"][0]
        )
        .is_err());
        assert!(check_report(&v).is_err());
    }
    let mut v = report();
    v["unreviewed_extension"] = json!(true);
    assert!(check_report(&v).is_err());
    let mut v = report();
    v["response"]["result"]["checks"][0]["checker"]["legacy_extension"] = json!(true);
    assert!(check_report(&v).is_err());
    let duplicate = [b"{\"tool\":\"hia_verify\",".as_slice(), &REPORT[1..]].concat();
    assert!(validate_envelope(&profile(), &duplicate).is_err());
}
#[test]
fn legacy_v6_modern_explicit_none_digest_remains_mandatory() {
    let expected=sha256(&canonical(&json!({"schema":"hepta.hia.agent.proof-native-selection.v1","native_helpers_sha256":null})).unwrap());
    validate_explicit_v1(&json!({"native_selection_sha256":expected}), &expected).unwrap();
    for c in [
        json!({}),
        json!({"native_selection_sha256":null}),
        json!({"native_selection_sha256":"11".repeat(32)}),
        json!({"native_selection_sha256":"not-a-digest"}),
    ] {
        assert!(validate_explicit_v1(&c, &expected).is_err());
    }
}
#[test]
fn legacy_v6_modern_selected_helper_binds_exact_canonical_digest() {
    let absent=sha256(&canonical(&json!({"schema":"hepta.hia.agent.proof-native-selection.v1","native_helpers_sha256":null})).unwrap());
    let selected=sha256(&canonical(&json!({"schema":"hepta.hia.agent.proof-native-selection.v1","native_helpers_sha256":"44".repeat(32)})).unwrap());
    assert_ne!(selected, absent);
    validate_explicit_v1(&json!({"native_selection_sha256":selected}), &selected).unwrap();
    assert!(validate_explicit_v1(&json!({"native_selection_sha256":absent}), &selected).is_err());
    assert!(validate_explicit_v1(&json!({"native_selection_sha256":selected}), &absent).is_err());
}
#[test]
fn legacy_v6_original_report_rejects_header_and_request_changes() {
    for (field, replacement) in [
        ("schema", json!("other")),
        ("tool", json!("hia_emit")),
        ("request_sha256", json!("11".repeat(32))),
        ("profile_sha256", json!("22".repeat(32))),
        ("catalog_sha256", json!("33".repeat(32))),
        ("worker_sha256", json!("44".repeat(32))),
        ("backend_sha256", json!("55".repeat(32))),
        ("complete", json!(false)),
    ] {
        let mut v = report();
        v[field] = replacement;
        assert!(check_report(&v).is_err(), "{field}");
    }
    let p = prepared(&profile(), arguments()).unwrap();
    assert!(validate_report_with_contract(ContractView::current(), &p, REPORT, 2).is_err());
    for pointer in ["/candidate/sha256", "/context/sha256", "/request_key"] {
        let mut v = arguments();
        *v.pointer_mut(pointer).unwrap() = json!(if pointer == "/request_key" {
            "another-key".into()
        } else {
            "66".repeat(32)
        });
        let p = prepared(&profile(), v).unwrap();
        assert!(
            validate_report_with_contract(ContractView::current(), &p, REPORT, 0).is_err(),
            "{pointer}"
        );
    }
}
#[test]
fn legacy_v6_original_report_rejects_proof_source_property_target_changes() {
    for (pointer, replacement) in [
        (
            "/response/result/checks/0/subject/candidate/sha256",
            json!("11".repeat(32)),
        ),
        (
            "/response/result/checks/0/subject/context/sha256",
            json!("22".repeat(32)),
        ),
        (
            "/response/result/checks/0/subject/candidate_core_sha256",
            json!("33".repeat(32)),
        ),
        (
            "/response/result/checks/0/subject/target_profile/sha256",
            json!("44".repeat(32)),
        ),
        (
            "/response/result/checks/0/checker/installation/worker_sha256",
            json!("55".repeat(32)),
        ),
        (
            "/response/result/checks/0/checker/method",
            json!("independent_safe_core_machine_validation"),
        ),
        (
            "/response/result/checks/0/checker/name",
            json!("unreviewed.checker"),
        ),
        (
            "/response/result/checks/0/property/statement",
            json!("Universal refinement established"),
        ),
        (
            "/response/result/checks/0/profile/sha256",
            json!("66".repeat(32)),
        ),
        (
            "/response/result/checks/0/validator/sha256",
            json!("77".repeat(32)),
        ),
        (
            "/response/result/checks/0/global_safety_proved",
            json!(true),
        ),
        (
            "/response/result/checks/0/execution_authority_granted",
            json!(true),
        ),
    ] {
        let mut v = report();
        *v.pointer_mut(pointer).unwrap() = replacement;
        assert!(check_report(&v).is_err(), "{pointer}");
    }
}
#[test]
fn legacy_v6_lowering_behavior_and_mixed_claims_refuse_before_dispatch() {
    for claims in [
        json!(["behavior_equivalence"]),
        json!(["lowering_refinement"]),
        json!(["core_admission", "encoding_check"]),
    ] {
        let mut v = arguments();
        v["claims"] = claims;
        assert!(validate_request_scope("hia_verify", &v, &profile()).is_err());
        assert!(prepared(&profile(), v).is_err());
    }
    let mut v = arguments();
    v["base_program"] = v["candidate"].clone();
    assert!(prepared(&profile(), v).is_err());
    let f = pairs();
    let p = f["pairs"]
        .as_array()
        .unwrap()
        .iter()
        .find(|x| x["stage"] == "encoding")
        .unwrap();
    let mut v = p["arguments"].clone();
    v["claims"] = json!(["lowering_refinement"]);
    assert!(validate_request_scope("hia_verify", &v, &profile()).is_err());
}
#[test]
fn legacy_v6_encoding_rederivation_cannot_become_native_refinement() {
    let f = pairs();
    let p = f["pairs"]
        .as_array()
        .unwrap()
        .iter()
        .find(|x| x["stage"] == "encoding")
        .unwrap();
    let args = &p["arguments"];
    validate_result_bindings("hia_verify", args, &p["response"], &profile()).unwrap();
    for (pointer, replacement) in [
        (
            "/result/checks/0/subject/native_artifact/sha256",
            json!("11".repeat(32)),
        ),
        (
            "/result/checks/0/subject/build_receipt/sha256",
            json!("22".repeat(32)),
        ),
        (
            "/result/checks/0/subject/backend_profile/sha256",
            json!("33".repeat(32)),
        ),
        (
            "/result/checks/0/subject/target_profile/sha256",
            json!("44".repeat(32)),
        ),
        (
            "/result/checks/0/checker/method",
            json!("independent_safe_core_machine_validation"),
        ),
        ("/result/checks/0/claim", json!("lowering_refinement")),
        ("/result/checks/0/property/id", json!("lowering_refinement")),
        (
            "/result/checks/0/property/statement",
            json!("All native inputs are safe"),
        ),
        ("/result/checks/0/execution_authority_granted", json!(true)),
    ] {
        let mut v = p["response"].clone();
        *v.pointer_mut(pointer).unwrap() = replacement;
        assert!(
            validate_result_bindings("hia_verify", args, &v, &profile()).is_err(),
            "{pointer}"
        );
    }
}
