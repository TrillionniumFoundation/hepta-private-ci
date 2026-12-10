use codex_hepta_neuron::hcsn_shadow_readout::FeatureOrigin;
use codex_hepta_neuron::hcsn_shadow_readout::HcsnShadowReadoutV1;
use codex_hepta_neuron::hcsn_shadow_readout::ObservationLaw;
use codex_hepta_neuron::hcsn_shadow_readout::ReadoutError;
use codex_hepta_neuron::hcsn_shadow_readout::ReadoutScope;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::HcsnOrderedRankOneReadoutV2;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::RankOneOriginV2;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::RankOneReadoutScopeV2;
use codex_hepta_neuron::hcsn_shadow_readout::ordered_rankone_v2::RecordedFeatureProfileV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::Value;

fn fixtures() -> Vec<Value> {
    serde_json::from_slice(include_bytes!("fixtures/hcsn_rankone_v2_cases.json")).unwrap()
}

fn pin(v: &Value) -> Digest32 {
    v.as_str().unwrap().parse().unwrap()
}

fn scope(request: &Value) -> RankOneReadoutScopeV2 {
    let v = &request["scope"];
    RankOneReadoutScopeV2 {
        artifact: pin(&v["artifact"]),
        contract: pin(&v["contract"]),
        candidate_source: pin(&v["candidate_source"]),
        origin: RankOneOriginV2 {
            epoch: pin(&v["epoch"]),
            source_manifest: pin(&v["source_manifest"]),
            base_checkpoint: pin(&v["base_checkpoint"]),
            support: pin(&v["support"]),
            feature_source: pin(&v["feature_source"]),
            feature_profile: match v["feature_profile"].as_str().unwrap() {
                "baseline-batch-2" => RecordedFeatureProfileV2::BaselineBatchTwo,
                "reset-episodes-batch-1" => RecordedFeatureProfileV2::ResetEpisodesBatchOne,
                _ => panic!("invalid retained fixture profile"),
            },
        },
    }
}

fn legacy_scope(request: &Value) -> ReadoutScope {
    let v = &request["scope"];
    ReadoutScope {
        artifact: pin(&v["artifact"]),
        contract: pin(&v["contract"]),
        origin: FeatureOrigin {
            graph: pin(&v["graph"]),
            base_checkpoint: pin(&v["base_checkpoint"]),
            observation_law: ObservationLaw::LegacyStepInitialActiveRisk,
        },
        support: pin(&v["support"]),
        request: pin(&v["request"]),
    }
}

#[test]
fn loads_all_retained_candidate_and_feature_domains_with_deny_all() {
    for fixture in fixtures()
        .into_iter()
        .filter(|v| v["expected_accept"] == true)
    {
        let r = &fixture["request"];
        let head = HcsnOrderedRankOneReadoutV2::load(
            r["artifact_utf8"].as_str().unwrap().as_bytes(),
            r["contract_utf8"].as_str().unwrap().as_bytes(),
            scope(r),
        )
        .unwrap();
        assert_eq!(head.authority(), AuthorityPosture::DENY_ALL);
    }
}

#[test]
fn rejects_old_and_new_profile_mismatches() {
    let f = fixtures();
    let v2 = &f[8]["request"];
    let v1 = &f[9]["request"];
    assert_eq!(
        HcsnOrderedRankOneReadoutV2::load(
            v2["artifact_utf8"].as_str().unwrap().as_bytes(),
            v2["contract_utf8"].as_str().unwrap().as_bytes(),
            scope(v2)
        )
        .unwrap_err(),
        ReadoutError::Schema
    );
    assert_eq!(
        HcsnShadowReadoutV1::load(
            v1["artifact_utf8"].as_str().unwrap().as_bytes(),
            v1["contract_utf8"].as_str().unwrap().as_bytes(),
            legacy_scope(v1)
        )
        .unwrap_err(),
        ReadoutError::Identity
    );
}

#[test]
fn rejects_old_source_or_old_rule_under_a_new_contract_pin() {
    let f = fixtures();
    let r = &f[0]["request"];
    for (pointer, value) in [
        (
            "/source_sha256/qualification~1hcsn_streaming~1backend.py",
            "da220cea8c907d041c86c001e56f4404a74d8121e089685661e7db8167735940",
        ),
        (
            "/learning_rule_digest",
            "831365a3bc276ff18fdc9f3f564f7cce2689b39e42fefa5800b83bf0fa133277",
        ),
    ] {
        let mut c: Value = serde_json::from_str(r["contract_utf8"].as_str().unwrap()).unwrap();
        *c.pointer_mut(pointer).unwrap() = serde_json::json!(value);
        let raw = serde_json::to_vec(&c).unwrap();
        assert_eq!(
            HcsnOrderedRankOneReadoutV2::load(
                r["artifact_utf8"].as_str().unwrap().as_bytes(),
                &raw,
                RankOneReadoutScopeV2 {
                    contract: Digest32::of_bytes(&raw),
                    ..scope(r)
                }
            )
            .unwrap_err(),
            ReadoutError::Identity
        );
    }
}

#[test]
fn candidate_and_retained_source_bytes_are_both_bound() {
    let f = fixtures();
    let r = &f[0]["request"];
    let mut artifact: Value = serde_json::from_str(r["artifact_utf8"].as_str().unwrap()).unwrap();
    artifact["readout"]["weight"]["bits"][0] =
        serde_json::json!(artifact["readout"]["weight"]["bits"][0].as_u64().unwrap() + 1);
    let raw = serde_json::to_vec(&artifact).unwrap();
    assert_eq!(
        HcsnOrderedRankOneReadoutV2::load(
            &raw,
            r["contract_utf8"].as_str().unwrap().as_bytes(),
            RankOneReadoutScopeV2 {
                artifact: Digest32::of_bytes(&raw),
                ..scope(r)
            }
        )
        .unwrap_err(),
        ReadoutError::Identity
    );
    for field in ["candidate_source_utf8", "feature_source_utf8"] {
        let mut c: Value = serde_json::from_str(r["contract_utf8"].as_str().unwrap()).unwrap();
        c[field] = serde_json::json!(format!("{} ", c[field].as_str().unwrap()));
        let raw = serde_json::to_vec(&c).unwrap();
        assert_eq!(
            HcsnOrderedRankOneReadoutV2::load(
                r["artifact_utf8"].as_str().unwrap().as_bytes(),
                &raw,
                RankOneReadoutScopeV2 {
                    contract: Digest32::of_bytes(&raw),
                    ..scope(r)
                }
            )
            .unwrap_err(),
            ReadoutError::Identity
        );
    }
}

#[test]
fn prediction_rejects_a_different_recorded_feature_domain() {
    let f = fixtures();
    let r = &f[0]["request"];
    let s = scope(r);
    let head = HcsnOrderedRankOneReadoutV2::load(
        r["artifact_utf8"].as_str().unwrap().as_bytes(),
        r["contract_utf8"].as_str().unwrap().as_bytes(),
        s,
    )
    .unwrap();
    assert_eq!(
        head.predict_recorded(RankOneOriginV2 {
            feature_source: scope(&f[4]["request"]).origin.feature_source,
            feature_profile: RecordedFeatureProfileV2::ResetEpisodesBatchOne,
            ..s.origin
        }),
        Err(ReadoutError::Identity)
    );
}

#[test]
fn legacy_backend_pin_remains_strict_under_rehashed_graph_scope() {
    let artifact = include_bytes!("fixtures/hcsn-readout-artifact.json");
    let mut c: Value =
        serde_json::from_slice(include_bytes!("fixtures/hcsn-readout-contract.json")).unwrap();
    c["graph"]["source_sha256"]["qualification/hcsn_streaming/backend.py"] =
        serde_json::json!("7bbaf5d43efaf7e73bb559e79915f481246295abd23c7950b0b091af187e9122");
    c["graph"].sort_all_objects();
    let graph = Digest32::of_bytes(&serde_json::to_vec(&c["graph"]).unwrap());
    let mut base = serde_json::json!({"base":c["base"],"basis":c["graph"]});
    base.sort_all_objects();
    let base_checkpoint = Digest32::of_bytes(&serde_json::to_vec(&base).unwrap());
    c["graph_digest"] = serde_json::json!(graph.to_string());
    c["binding"]["base_checkpoint_digest"] = serde_json::json!(base_checkpoint.to_string());
    let raw = serde_json::to_vec(&c).unwrap();
    let s = ReadoutScope {
        artifact: Digest32::of_bytes(artifact),
        contract: Digest32::of_bytes(&raw),
        origin: FeatureOrigin {
            graph,
            base_checkpoint,
            observation_law: ObservationLaw::LegacyStepInitialActiveRisk,
        },
        support: pin(&c["support"]),
        request: pin(&c["binding"]["request_digest"]),
    };
    assert_eq!(
        HcsnShadowReadoutV1::load(artifact, &raw, s).unwrap_err(),
        ReadoutError::Geometry
    );
}
