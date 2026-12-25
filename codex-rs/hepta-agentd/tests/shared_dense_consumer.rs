#![allow(
    clippy::unwrap_used,
    reason = "native consumer integration assertions must fail immediately"
)]

use codex_hepta_agentd::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_neuron::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

#[path = "support/terminal_cell_recovery.rs"]
mod ledger_recovery;
#[path = "support/terminal_cell_owner.rs"]
mod ledger_support;
#[path = "support/shared_dense_source.rs"]
mod source_support;
#[path = "support/shared_dense_cell.rs"]
mod support;
use ledger_support::digest;
use ledger_support::id;
use ledger_support::outcome;
use ledger_support::sign;
use source_support::Fixture;
use source_support::Q;
use source_support::SourceFixture;
use source_support::collect;
use source_support::document;
use source_support::freeze;
use source_support::receiver_id;

#[tokio::test]
async fn dense_artifact_cold_load_and_advisory_use_revalidate_each_real_owner() {
    enum Withdrawal {
        Source,
        Ledger,
    }
    for withdrawal in [Withdrawal::Source, Withdrawal::Ledger] {
        let mut doc = document();
        let admission = support::admission();
        doc.encoder_digest = admission.parent.head().encoder_digest().into_array();
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: shared_dense_parameter_scope_v1(&id("cell")),
            artifact_consumer: receiver_id(),
        };
        assert_ne!(purpose, source_support::purpose());
        let source = SourceFixture::new(serde_json::to_string(&doc).unwrap(), purpose).await;
        let receiver_root = tempfile::tempdir().unwrap();
        let receiver_fleet_root = receiver_root.path().join("fleet");
        #[cfg(windows)]
        let _receiver_fleet_directory =
            codex_utils_path::open_private_state_directory(&receiver_fleet_root).unwrap();
        #[cfg(not(windows))]
        std::fs::create_dir(&receiver_fleet_root).unwrap();
        let receiver_layout = HeptaFleetRoot::parse(receiver_fleet_root.canonicalize().unwrap())
            .unwrap()
            .layout();
        let receiver = CognitiveStore::open(&receiver_layout.agent(&receiver_id()))
            .await
            .unwrap();
        let access = CognitiveAccess::agent_private(receiver_id());
        assert!(
            receiver
                .latest_memory(&access, &source.granted.memory().id.memory_id)
                .await
                .is_err()
        );
        assert!(
            source
                .store
                .latest_memory(&access, &source.granted.memory().id.memory_id)
                .await
                .is_err()
        );

        let fixture = Fixture::new();
        let mut ledger = fixture.writer();
        collect(
            &mut ledger,
            &doc,
            source
                .granted
                .source_support_digest()
                .as_str()
                .parse()
                .unwrap(),
            &[0, 1 << 32, 0],
        );
        let data = freeze(&ledger);
        let frontier = ledger.witness_frontier().unwrap();
        drop(ledger);
        let mut ledger = fixture.recover_writer(/*limit*/ 64, frontier);
        let mut registry = support::registry(&admission);
        let owner = support::owner(&admission);
        let calls = Arc::new(AtomicUsize::new(0));
        let (mut parent_encoder, mut candidate_encoder) = support::encoders(&admission, &calls);
        let host = AgentdSharedDenseReplayHostV1::new(
            Arc::clone(&source.store),
            source.consumer.clone(),
            id("cell"),
        );
        let mut session = host
            .admit(
                source.granted.policy_id(),
                &ledger,
                &data,
                &registry,
                &owner,
                (&mut parent_encoder, &mut candidate_encoder),
                admission.clone(),
                /*now*/ 50,
            )
            .await
            .unwrap();
        let candidate = session
            .propose(&ledger, &owner, &registry, /*now*/ 50)
            .await
            .unwrap()
            .unwrap();
        registry
            .append(ArtifactEvent::Register {
                event_id: id("register.dense.candidate"),
                manifest: candidate.manifest().clone(),
            })
            .unwrap();
        let bytes = candidate.artifact().to_bytes().unwrap();
        let payload_path = fixture.root.join("dense-payload");
        let registry_path = fixture.root.join("dense-registry");
        write_candidate_payload(
            CreateOnlyArtifactFile::create(&payload_path).unwrap(),
            &registry,
            &candidate.manifest().artifact_id,
            &bytes,
        )
        .unwrap();
        let registry_receipt = write_registry_snapshot(
            CreateOnlyArtifactFile::create(&registry_path).unwrap(),
            &registry,
            digest("dense-artifact-owner"),
        )
        .unwrap();
        let pinned = load_pinned_candidate(
            File::open(registry_path).unwrap(),
            File::open(payload_path).unwrap(),
            PinnedCandidateSpec {
                registry_receipt,
                manifest: candidate.manifest().clone(),
            },
        )
        .unwrap();
        let model = host
            .load(
                candidate.clone(),
                &ledger,
                &registry,
                pinned.bytes(),
                /*now*/ 50,
            )
            .await
            .unwrap();
        let request = SharedEncoderRequestV1 {
            request_id: id("receiver.new-input"),
            generation: candidate.artifact().head().generation(),
            encoder_digest: candidate.artifact().head().encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&[Q / 2]),
            input_features_q24: vec![Q / 2],
        };
        let prediction = host
            .predict(
                &model,
                &ledger,
                &registry,
                &mut candidate_encoder,
                &request,
                /*now*/ 50,
            )
            .await
            .unwrap();
        assert_eq!(prediction.action_ids, vec![id("abstain"), id("read")]);
        assert_eq!(
            prediction.artifact_digest,
            candidate.manifest().content_digest
        );
        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
        assert!(prediction.output.action_logits_q24[1] > prediction.output.action_logits_q24[0]);

        let before_refusals = calls.load(Ordering::SeqCst);
        let mut tampered = bytes.clone();
        tampered[0] ^= 1;
        assert!(
            host.load(
                candidate.clone(),
                &ledger,
                &registry,
                &tampered,
                /*now*/ 50
            )
            .await
            .is_err()
        );
        assert!(
            host.predict(
                &model,
                &ledger,
                &registry,
                &mut parent_encoder,
                &request,
                /*now*/ 50
            )
            .await
            .is_err()
        );
        let wrong_cell = AgentdSharedDenseReplayHostV1::new(
            Arc::clone(&source.store),
            source.consumer.clone(),
            id("other-cell"),
        );
        assert!(
            wrong_cell
                .load(
                    candidate.clone(),
                    &ledger,
                    &registry,
                    &bytes,
                    /*now*/ 50
                )
                .await
                .is_err()
        );
        for artifact_id in [
            &candidate.manifest().artifact_id,
            &admission.parent_artifact_id,
        ] {
            let mut revoked = registry.clone();
            revoked
                .append(ArtifactEvent::Revoke(StateChange {
                    event_id: id("withdraw.artifact"),
                    artifact_id: artifact_id.clone(),
                    evaluator_id: id("artifact-owner"),
                    reason_digest: digest("artifact-review"),
                }))
                .unwrap();
            assert!(matches!(
                host.predict(
                    &model,
                    &ledger,
                    &revoked,
                    &mut candidate_encoder,
                    &request,
                    /*now*/ 50
                )
                .await,
                Err(SharedDenseCellError::Binding("artifact registry"))
            ));
        }
        match withdrawal {
            Withdrawal::Source => {
                source
                    .store
                    .revoke_shared_experience(&source.access, &source.granted)
                    .await
                    .unwrap();
            }
            Withdrawal::Ledger => {
                let mut correction = outcome(
                    "dense.correction.record",
                    "dense.correction.result",
                    Some("dense-1.outcome"),
                    /*value*/ 0,
                );
                correction.episode_id = id("dense-1.episode");
                let signed = sign(
                    ledger.verifier(),
                    "observer",
                    LearningEvidenceRoleV1::Observer,
                    &outcome_signing_payload_v2(&correction),
                );
                let head = ledger.witness_frontier().unwrap().anchor.chain_digest;
                ledger
                    .append_outcome(head, correction, &signed, /*now*/ 50)
                    .unwrap();
                source
                    .store
                    .revalidate_shared_experience(&source.granted)
                    .await
                    .unwrap();
            }
        }
        assert!(
            host.predict(
                &model,
                &ledger,
                &registry,
                &mut candidate_encoder,
                &request,
                /*now*/ 50
            )
            .await
            .is_err()
        );
        assert!(
            host.load(candidate, &ledger, &registry, &bytes, /*now*/ 50)
                .await
                .is_err()
        );
        assert_eq!(calls.load(Ordering::SeqCst), before_refusals);
        assert!(
            receiver
                .latest_memory(&access, &source.granted.memory().id.memory_id)
                .await
                .is_err()
        );
    }
}
