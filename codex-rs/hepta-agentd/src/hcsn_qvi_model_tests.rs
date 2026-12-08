//! Actual read-only QVI consumer calls through the existing native owner fixture.
//! This is a test grant/test key, not a production admission or activation.
use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::DatasetWithdrawalNoticeV1;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_neuron::hcsn_qvi;
use codex_hepta_types::AuthorityPosture;

use crate::HcsnQviModelErrorV1;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;

#[path = "hcsn_qvi_model_test_support.rs"]
mod support;
use support::publish;

fn frozen(name: &str) -> Vec<u8> {
    let bytes: &[u8] = match name {
        "trained_raw.hcsnq" => {
            include_bytes!("../../hepta-neuron/fixtures/hcsn_qvi/trained_raw.hcsnq")
        }
        "trained_raw.golden" => {
            include_bytes!("../../hepta-neuron/fixtures/hcsn_qvi/trained_raw.golden")
        }
        _ => panic!("unknown frozen QVI fixture: {name}"),
    };
    bytes.to_vec()
}

fn actual_input_and_oracle() -> (Vec<[f64; 5]>, [f64; 10]) {
    let raw = frozen("trained_raw.golden");
    assert_eq!(&raw[..8], b"HCSNQT01");
    assert_eq!(u32::from_be_bytes(raw[8..12].try_into().expect("batch")), 1);
    let steps = u32::from_be_bytes(raw[12..16].try_into().expect("steps")) as usize;
    let number =
        |offset: usize| f64::from_le_bytes(raw[offset..offset + 8].try_into().expect("f64"));
    let inputs = (0..steps)
        .map(|t| std::array::from_fn(|f| number(16 + (5 * t + f) * 8)))
        .collect();
    let at = 16 + steps * (5 + 448) * 8 + 8 * 8;
    let logits = std::array::from_fn(|f| number(at + f * 8));
    (inputs, logits)
}

#[tokio::test]
async fn qvi_real_source_cold_load_predict_invalid_input_and_revoke() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let payload = frozen("trained_raw.hcsnq");
    let publication = publish(&mut fixture, &payload, |_| {}).await;
    let (inputs, expected) = actual_input_and_oracle();
    let owner = fixture.owner.as_mut().expect("owner");
    let mut model = owner
        .replay
        .load_qvi(
            &owner.artifacts,
            publication.manifest.clone(),
            publication.source.policy_id(),
            File::open(&publication.snapshot).expect("snapshot"),
            File::open(&publication.payload).expect("payload"),
        )
        .await
        .expect("actual QVI cold load");
    let actual = owner
        .replay
        .predict_qvi(&mut model, &owner.artifacts, &inputs)
        .await
        .expect("actual QVI prediction");
    let error = actual
        .prediction
        .logits
        .iter()
        .zip(expected)
        .map(|(a, b)| (a - b).abs())
        .fold(0.0_f64, f64::max);
    assert!(error < 2e-11, "QVI consumer oracle error {error}");
    assert_eq!(actual.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(actual.artifact_id, publication.manifest.artifact_id);
    assert!(matches!(
        owner
            .replay
            .predict_qvi(&mut model, &owner.artifacts, &[[f64::NAN; 5]])
            .await,
        Err(HcsnQviModelErrorV1::Payload(hcsn_qvi::Error::InvalidInput))
    ));
    assert!(matches!(
        owner
            .replay
            .predict_qvi(&mut model, &owner.artifacts, &inputs)
            .await,
        Err(HcsnQviModelErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    let mut model = owner
        .replay
        .load_qvi(
            &owner.artifacts,
            publication.manifest.clone(),
            publication.source.policy_id(),
            File::open(&publication.snapshot).expect("snapshot"),
            File::open(&publication.payload).expect("payload"),
        )
        .await
        .expect("explicit valid reload");
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    fixture
        .source
        .revoke_shared_experience(&access, &publication.source)
        .await
        .expect("real Memory revoke");
    assert!(
        owner
            .replay
            .predict_qvi(&mut model, &owner.artifacts, &inputs)
            .await
            .is_err()
    );
    assert!(matches!(
        owner
            .replay
            .predict_qvi(&mut model, &owner.artifacts, &inputs)
            .await,
        Err(HcsnQviModelErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(
        owner
            .replay
            .load_qvi(
                &owner.artifacts,
                publication.manifest.clone(),
                publication.source.policy_id(),
                File::open(&publication.snapshot).expect("snapshot"),
                File::open(&publication.payload).expect("payload")
            )
            .await
            .is_err()
    );
    println!(
        "HCSN_QVI_REAL_CONSUMER source_grant=true test_signed_publication=true cold_load=true numeric_error={error} invalid_input_destroys_handle=true source_revoke_destroys_handle=true authority=deny_all production_activation=false"
    );
}

#[tokio::test]
async fn qvi_signed_wrong_profile_normalization_source_and_nan_are_rejected() {
    for case in 0..5 {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        let mut payload = frozen("trained_raw.hcsnq");
        if case == 3 {
            payload[198..206].copy_from_slice(&f64::NAN.to_le_bytes());
        }
        let publication = publish(&mut fixture, &payload, |manifest| match case {
            0 => manifest.schema_profile_digest = digest("wrong-qvi-family"),
            1 => manifest.lineage_digests = vec![digest("another-source-use")],
            2 => manifest.normalization_digest = digest("wrong-normalization"),
            4 => manifest.predecessor_ids = vec![id("first-parent"), id("second-parent")],
            3 => {}
            _ => unreachable!("bounded fixture case"),
        })
        .await;
        let owner = fixture.owner.as_mut().expect("owner");
        assert!(
            owner
                .replay
                .load_qvi(
                    &owner.artifacts,
                    publication.manifest,
                    publication.source.policy_id(),
                    File::open(publication.snapshot).expect("snapshot"),
                    File::open(publication.payload).expect("payload")
                )
                .await
                .is_err(),
            "case {case}"
        );
    }
}

#[tokio::test]
async fn qvi_dataset_withdrawal_destroys_handle_and_rejects_reload() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let payload = frozen("trained_raw.hcsnq");
    let publication = publish(&mut fixture, &payload, |_| {}).await;
    let (inputs, _) = actual_input_and_oracle();
    let owner = fixture.owner.as_mut().expect("owner");
    let mut model = owner
        .replay
        .load_qvi(
            &owner.artifacts,
            publication.manifest.clone(),
            publication.source.policy_id(),
            File::open(&publication.snapshot).expect("snapshot"),
            File::open(&publication.payload).expect("payload"),
        )
        .await
        .expect("actual QVI load");
    let mut withdrawals = owner.artifacts.withdrawal_registry().clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("qvi-fixture-withdrawal"),
            dataset_digest: publication.manifest.source_dataset_digests[0],
            source_tombstone_digest: digest("fixture-source-tombstone"),
            authority_id: id("fixture-withdrawal-authority"),
            credential_chain_digest: digest("fixture-withdrawal-credential"),
            signing_key_digest: digest("fixture-withdrawal-key"),
            authority_epoch: 1,
            issued_at: crate::authbus_ingress::now_ms().expect("clock"),
        })
        .expect("current withdrawal");
    owner
        .artifacts
        .install_withdrawal_frontier(withdrawals)
        .expect("monotonic frontier");
    assert!(matches!(
        owner
            .replay
            .predict_qvi(&mut model, &owner.artifacts, &inputs)
            .await,
        Err(HcsnQviModelErrorV1::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert!(matches!(
        owner
            .replay
            .predict_qvi(&mut model, &owner.artifacts, &inputs)
            .await,
        Err(HcsnQviModelErrorV1::Pin(
            PinnedCandidateLoadError::Unavailable
        ))
    ));
    assert!(
        owner
            .replay
            .load_qvi(
                &owner.artifacts,
                publication.manifest,
                publication.source.policy_id(),
                File::open(publication.snapshot).expect("snapshot"),
                File::open(publication.payload).expect("payload")
            )
            .await
            .is_err()
    );
}
