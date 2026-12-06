use codex_hepta_memory_federation::FederatedCoverageV2;
use codex_hepta_memory_federation::FederatedFailureCoverageV2;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::FederatedDiagnosticLedgerV2;
use super::FederatedPeerDiagnosticV2;
use super::FederationProductDispositionV2;
use super::FederationProductFailureV2;
use super::FederationProductPhaseV2;
use super::MAX_FEDERATION_DIAGNOSTICS_V2;
use super::peer_digest;
use crate::CognitiveAccess;
use crate::CognitiveRuntime;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::FederationConsumerAccess;
use crate::FederationGrantRequest;
use crate::FederationGrantScope;
use crate::FederationProductControl;
use crate::RetrievalRequest;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::workspace;

#[test]
fn diagnostic_retention_and_binding_do_not_depend_on_completion_order() {
    let entries = (0..MAX_FEDERATION_DIAGNOSTICS_V2 + 19)
        .map(|index| FederatedPeerDiagnosticV2 {
            peer_digest: peer_digest(&format!("peer-{index}")),
            phase: FederationProductPhaseV2::Transport,
            disposition: FederationProductDispositionV2::Failed,
            failure: Some(FederationProductFailureV2::TransportUnavailable),
            cancellation_receipt_digest: None,
        })
        .collect::<Vec<_>>();
    let mut forward = FederatedDiagnosticLedgerV2::default();
    let mut reverse = FederatedDiagnosticLedgerV2::default();
    for entry in &entries {
        forward.push(entry.clone());
    }
    for entry in entries.iter().rev() {
        reverse.push(entry.clone());
    }
    assert_eq!(forward, reverse);
    assert_eq!(forward.entries.len(), MAX_FEDERATION_DIAGNOSTICS_V2);
    assert_eq!(forward.omitted_entries, 19);
    assert_eq!(
        forward.binding_sha256().expect("forward digest"),
        reverse.binding_sha256().expect("reverse digest")
    );
    let mut changed = reverse.clone();
    changed.entries[0].failure = Some(FederationProductFailureV2::IntegrityRejected);
    assert_ne!(
        forward.binding_sha256().unwrap(),
        changed.binding_sha256().unwrap()
    );
    changed = reverse.clone();
    changed.entries[0].cancellation_receipt_digest =
        Some(peer_digest("canonical cancellation receipt"));
    assert_ne!(
        forward.binding_sha256().unwrap(),
        changed.binding_sha256().unwrap()
    );
    changed = reverse;
    changed.omitted_entries += 1;
    assert_ne!(
        forward.binding_sha256().unwrap(),
        changed.binding_sha256().unwrap()
    );
}

#[test]
fn diagnostic_binding_rejects_raw_identity_and_unbounded_public_ledgers() {
    let mut ledger = FederatedDiagnosticLedgerV2::default();
    ledger.failure(
        "owner-secret-identity",
        FederationProductFailureV2::DiscoveryUnavailable,
    );
    assert!(ledger.binding_sha256().is_ok());
    assert!(
        !serde_json::to_string(&ledger)
            .unwrap()
            .contains("owner-secret-identity")
    );
    let mut malformed = ledger.clone();
    malformed.entries[0].peer_digest = "owner-secret-identity".to_string();
    assert!(malformed.binding_sha256().is_err());
    malformed = ledger.clone();
    malformed.entries[0].cancellation_receipt_digest = Some("raw-receipt".to_string());
    assert!(malformed.binding_sha256().is_err());
    malformed = ledger;
    malformed.entries = vec![malformed.entries[0].clone(); MAX_FEDERATION_DIAGNOSTICS_V2 + 1];
    assert!(malformed.binding_sha256().is_err());
}

#[tokio::test]
async fn product_diagnostics_distinguish_failed_owner_from_valid_empty_peer() {
    let temp = TempDir::new().expect("temp dir");
    let owner_id = agent_id(180);
    let consumer_id = agent_id(181);
    let missing_owner_id = agent_id(182);
    let owner_layout = layout(&temp, &owner_id);
    let consumer_layout = layout(&temp, &consumer_id);
    let missing_owner_layout = layout(&temp, &missing_owner_id);
    let owner = CognitiveStore::open(&owner_layout)
        .await
        .expect("owner store");
    let consumer = CognitiveStore::open(&consumer_layout)
        .await
        .expect("consumer store");
    let consumer_workspace = workspace("diagnostic-read-workspace");
    owner
        .grant_federated_recall(
            &CognitiveAccess::agent_private(owner_id.clone()),
            &FederationGrantRequest {
                consumer_agent_id: consumer_id.clone(),
                scope: FederationGrantScope::new(
                    CognitiveScope::AgentPrivate,
                    consumer_workspace.clone(),
                ),
                effective_at_unix_seconds: 100,
                expires_at_unix_seconds: 1_000,
            },
        )
        .await
        .expect("grant");
    let runtime = CognitiveRuntime::from_open_result(Ok(consumer)).with_federation_sources(
        consumer_id.clone(),
        vec![owner_layout, missing_owner_layout],
    );
    let control = FederationProductControl::new();
    let read = runtime
        .retrieve_product_federated_with_control(
            &FederationConsumerAccess::new(consumer_id, consumer_workspace),
            &RetrievalRequest::new("no matching memory", /*now_unix_seconds*/ 150),
            &control,
        )
        .await
        .expect("bounded product read");
    assert!(read.batch.candidates.is_empty());
    assert_eq!(
        read.coverage,
        FederatedCoverageV2 {
            requested_peers: 2,
            completed_peers: 1,
            failed_peers: 1,
            partial_peers: 0,
            truncated_peers: 0,
            omitted_peer_candidates: 0,
            truncated_items: 0,
            failures: FederatedFailureCoverageV2 {
                discovery_unavailable: 1,
                ..Default::default()
            },
        }
    );
    assert_eq!(
        read.diagnostics,
        FederatedDiagnosticLedgerV2 {
            entries: vec![FederatedPeerDiagnosticV2 {
                peer_digest: peer_digest(missing_owner_id.as_str()),
                phase: FederationProductPhaseV2::Discovery,
                disposition: FederationProductDispositionV2::Failed,
                failure: Some(FederationProductFailureV2::DiscoveryUnavailable),
                cancellation_receipt_digest: None,
            }],
            omitted_entries: 0,
        }
    );
    assert!(read.diagnostics.binding_sha256().is_ok());
    assert!(control.cancellation_evidence().unwrap().receipts.is_empty());
    let encoded = serde_json::to_string(&read.diagnostics).expect("diagnostics encoding");
    assert!(!encoded.contains(owner_id.as_str()));
    assert!(!encoded.contains(missing_owner_id.as_str()));
}
