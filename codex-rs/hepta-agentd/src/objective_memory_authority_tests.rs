//! Real Memory and authority owners through the existing physical consumer.
//! Classification, expected values and tokenizer remain explicit qualification
//! materials. No production model selection or provider delivery is claimed.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_extension_api::EphemeralModelInputContext;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::ProviderRequestProofErrorV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::verify_admission_snapshot_v2;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::authority_lease::AuthorityLeaseScopeV1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::AgentdAuthorityAdmissionReaderV1;
use crate::AgentdError;
use crate::AgentdMemoryPhysicalAdaptersV1;
use crate::AgentdMemoryPhysicalMaterialsV1;
use crate::AgentdMemoryRankPredictionsV1;
use crate::AgentdOwnedMemoryCandidatesV1;
use crate::issue_context_admission_record_v1;

use super::cut_digest;
use super::digest;
use super::id;
use super::physical_fixture::Adapters as QualificationAdapters;
use super::physical_fixture::Host;
use super::physical_fixture::prepared;
use super::physical_probe;

// Only the independent frontier service is a qualification fixture. Every
// lease/revocation transition below uses the original durable authority owner.
struct Frontier(Mutex<AuthorityLeaseFrontier>);
impl AuthorityFrontierStore<AuthorityLeaseFrontier> for Frontier {
    fn load(&self, _: &str) -> Result<AuthorityLeaseFrontier, AuthorityTrustError> {
        self.0
            .lock()
            .map(|value| *value)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }

    fn compare_and_set(
        &self,
        _: &str,
        expected: &AuthorityLeaseFrontier,
        next: &AuthorityLeaseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        let mut current = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if *current != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *current = *next;
        Ok(())
    }
}

// This fixture intentionally has no production generation-worker lifecycle.
// Its only admission implementation is the real, once-bound read capability.
struct BoundAuthorityAdapters {
    qualification: QualificationAdapters,
    reader: AgentdAuthorityAdmissionReaderV1,
    successor_calls: AtomicUsize,
    observed_successors: Mutex<Vec<ContextAdmissionSnapshotV2>>,
}

impl ContextAdmissionVerifierV2 for BoundAuthorityAdapters {
    fn verifier_digest(&self) -> Digest32 {
        self.reader.verifier_digest()
    }

    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        self.reader.verify_record(record)
    }

    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        self.reader.verify_snapshot(snapshot)
    }
}

impl ExactTokenizerV2 for BoundAuthorityAdapters {
    fn tokenizer_digest(&self) -> Digest32 {
        self.qualification.tokenizer_digest()
    }

    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        self.qualification.count_tokens(bytes)
    }
}

impl ExactProviderRequestTokenizerV2 for BoundAuthorityAdapters {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        self.qualification.identity()
    }

    fn count_final_request_tokens(&self, bytes: &[u8]) -> Result<u64, ProviderRequestProofErrorV2> {
        self.qualification.count_final_request_tokens(bytes)
    }
}

impl AgentdMemoryPhysicalAdaptersV1 for BoundAuthorityAdapters {
    fn compilation_materials(
        &self,
        _: &AgentdOwnedMemoryCandidatesV1,
        _: &AgentdMemoryRankPredictionsV1,
        _: &EphemeralModelInputContext<'_>,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        Err(AgentdError::Protocol(
            "explicit issuer phase is required".into(),
        ))
    }

    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        self.successor_calls.fetch_add(1, Ordering::SeqCst);
        let raw = self.reader.current_successor(predecessor)?;
        self.observed_successors
            .lock()
            .map_err(|_| AgentdError::Protocol("successor observations poisoned".into()))?
            .push(raw.clone());
        Ok(raw)
    }
}

#[derive(Clone, Copy)]
enum ReaderCheck {
    Ordinary,
    WithdrawPublication,
    WrongNamespace,
}

async fn consume_with_actual_authority(foreign_principal: bool, revoke_during_body: bool) {
    consume_reader_case(foreign_principal, revoke_during_body, ReaderCheck::Ordinary).await;
}

async fn consume_reader_case(
    foreign_principal: bool,
    revoke_during_body: bool,
    check: ReaderCheck,
) {
    let (test, model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let directory = tempfile::tempdir().expect("separate authority directory");
    let frontier = Arc::new(Frontier(Mutex::new(
        AuthorityLeaseFrontier::for_empty_epoch(1).expect("original empty epoch"),
    )));
    let registry = AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
        &directory.path().join("authority"),
        "memory-context-owner".into(),
        frontier,
    )
    .expect("original persistent authority and actual system clock");
    let reader = AgentdAuthorityAdmissionReaderV1::for_source(
        registry.verifier(),
        1,
        &source,
        digest(if matches!(check, ReaderCheck::WrongNamespace) {
            "qualification.wrong-physical-scope"
        } else {
            "qualification.physical-scope"
        }),
        digest("qualification.physical-domain"),
    )
    .expect("original signed source fixes the pre-read principal and namespace");
    let adapters = Arc::new(BoundAuthorityAdapters {
        qualification: QualificationAdapters::new(),
        reader,
        successor_calls: AtomicUsize::new(0),
        observed_successors: Mutex::new(Vec::new()),
    });
    let stable_identity = adapters.verifier_digest();
    assert!(!stable_identity.is_zero());
    assert!(
        adapters.reader.initial_snapshot().is_err(),
        "no unbound snapshot grant"
    );
    let mut admin = Some(registry);
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::clone(&adapters),
        )
        .expect("actual original physical source");
    let memory_before = cut_digest(&test).await;
    let read = contributor
        .read_for_materials(host.input("actual-record-owner"))
        .await
        .expect("one original Memory/rank read");
    assert_eq!(adapters.verifier_digest(), stable_identity);
    let original = read.memory().observation().clone();
    assert_eq!(read.rank_predictions().model_pin(), &model.pin);
    let mut materials = adapters
        .qualification
        .compilation_materials(read.memory(), read.rank_predictions(), read.request())
        .expect("explicit classification/value/model/tokenizer fixtures");
    let records: Vec<_> = materials
        .admissions
        .iter()
        .map(|row| row.admission.clone())
        .collect();
    assert!(!records.is_empty());
    let principal = if foreign_principal {
        format!("foreign-{}", original.input.owner_agent_id)
    } else {
        original.input.owner_agent_id.clone()
    };
    let owner = admin.as_ref().expect("one original admin capability");
    for record in &records {
        let issued = issue_context_admission_record_v1(owner, principal.clone(), 1, record)
            .expect("explicit issuance outside any read-only callback");
        assert_eq!(issued.lease.binding.principal_id, principal);
        assert_eq!(
            issued.lease.binding.payload_sha256,
            *record.record_digest.as_array()
        );
    }
    // A revoked record from another principal in the same original namespace
    // must remain in the complete set although it is not a selected Memory item.
    let mut other = records[0].clone();
    other.admission_id = id("unselected-other-principal");
    other.record_digest = other.compute_digest();
    issue_context_admission_record_v1(owner, "other-principal".into(), 1, &other)
        .expect("actual other-principal issue");
    owner
        .revoke(other.admission_id.as_str(), 1, [7; 32])
        .expect("actual durable revoke");
    let frontier_before = owner.frontier().expect("committed original owner frontier");
    let verifier = owner.verifier();
    let bound = adapters.reader.bind_memory(
        read.memory(),
        records.clone(),
        id("actual-record-initial"),
        id("actual-record-successor"),
    );
    if foreign_principal || matches!(check, ReaderCheck::WrongNamespace) {
        assert!(
            bound.is_err(),
            "foreign principal or namespace cannot bind the exact records"
        );
        assert_eq!(adapters.verifier_digest(), stable_identity);
        assert!(!adapters.verify_record(&records[0]));
        assert!(adapters.reader.initial_snapshot().is_err());
        assert_eq!(owner.frontier().expect("unchanged issuer"), frontier_before);
        assert_eq!(adapters.successor_calls.load(Ordering::SeqCst), 0);
        assert_eq!(cut_digest(&test).await, memory_before);
        drop(read);
        test.stop().await;
        return;
    }
    bound.expect("public once binding preserves the pre-read source principal and identity");
    assert_eq!(adapters.verifier_digest(), stable_identity);
    assert!(
        adapters
            .reader
            .bind_memory(
                read.memory(),
                records.clone(),
                id("duplicate-initial"),
                id("duplicate-successor"),
            )
            .is_err(),
        "a second material binding cannot replace the first"
    );
    assert_eq!(owner.frontier().expect("no binding write"), frontier_before);
    let raw = adapters
        .reader
        .initial_snapshot()
        .expect("live complete original authority cut");
    assert_eq!(raw.revoked_admission_ids, vec![other.admission_id]);
    // Only this explicit qualification request is authored here. It names the
    // real identity captured before the selected read; no generation grant is claimed.
    materials.request.admission_verifier_digest = stable_identity;
    materials.snapshot = verify_admission_snapshot_v2(raw.clone(), adapters.as_ref())
        .expect("actual persistent owner authentication replaces fixture snapshot");
    assert_eq!(materials.snapshot.verifier_digest(), stable_identity);
    if matches!(check, ReaderCheck::WithdrawPublication) {
        test.owner
            .take(&id(&test.request.body.run_id))
            .expect("original publication owner")
            .expect("withdraw the actual publication");
        assert!(!adapters.verify_record(&records[0]));
        assert!(!adapters.verify_snapshot(&raw));
        assert!(adapters.reader.initial_snapshot().is_err());
        assert!(
            adapters
                .reader
                .current_successor(&materials.snapshot)
                .is_err()
        );
        assert!(
            AgentdAuthorityAdmissionReaderV1::for_source(
                verifier.clone(),
                1,
                &source,
                digest("qualification.physical-scope"),
                digest("qualification.physical-domain"),
            )
            .is_err()
        );
        assert_eq!(adapters.verifier_digest(), stable_identity);
        assert_eq!(
            owner.frontier().expect("no authority write"),
            frontier_before
        );
        assert_eq!(adapters.successor_calls.load(Ordering::SeqCst), 0);
        assert_eq!(cut_digest(&test).await, memory_before);
        drop(read);
        test.stop().await;
        return;
    }
    let (proposal, evidence) = read
        .compile(materials)
        .await
        .expect("consume exactly the admitted Memory receipt");
    assert_eq!(adapters.verifier_digest(), stable_identity);
    let attempt = prepared(proposal, "independent qualification instruction");
    attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding.clone())
        .await
        .expect("original final-use guard");
    assert_eq!(adapters.verifier_digest(), stable_identity);
    let revoked = Arc::new(AtomicBool::new(false));
    if revoke_during_body {
        let owner = admin
            .take()
            .expect("move, never clone, the original writer");
        let selected = records[0].admission_id.to_string();
        let completed = Arc::clone(&revoked);
        *adapters
            .qualification
            .after_provider_tokenization
            .lock()
            .expect("original callback") = Some(Box::new(move || {
            owner
                .revoke(&selected, 1, [8; 32])
                .expect("actual post-first-cut revoke");
            completed.store(true, Ordering::SeqCst);
        }));
    }
    let result = attempt.observer.observe_encoded_body(&attempt.body).await;
    assert_eq!(adapters.verifier_digest(), stable_identity);
    assert_eq!(adapters.successor_calls.load(Ordering::SeqCst), 2);
    if revoke_during_body {
        assert!(
            revoked.load(Ordering::SeqCst),
            "original tokenizer callback actually ran"
        );
        assert!(
            result.is_err(),
            "the final authority observation rejects the real revoke"
        );
        assert!(
            evidence
                .final_request_proof()
                .expect("proof readback")
                .is_none()
        );
        let cut = verifier
            .read_scope_snapshot(&AuthorityLeaseScopeV1 {
                operation_class: "context-admission-v2".into(),
                destination_id: records[0].authority_domain_digest.to_string(),
                scope_sha256: *records[0].scope_digest.as_array(),
            })
            .expect("actual post-revoke owner cut");
        assert!(
            cut.revocations
                .iter()
                .any(|row| row.revocation.lease_id == records[0].admission_id.as_str())
        );
        assert_eq!(
            cut.frontier.store_revision,
            frontier_before.store_revision + 1
        );
    } else {
        result.expect("actual original guard and complete encoded-body consumer");
        let observed = adapters.observed_successors.lock().expect("two owner cuts");
        assert_eq!(observed.len(), 2);
        assert_eq!(observed[0], observed[1]);
        assert_eq!(
            observed[0].revoked_admission_ids,
            vec![id("unselected-other-principal")]
        );
        drop(observed);
        let proof = evidence
            .final_request_proof()
            .expect("proof readback")
            .expect("exact bytes");
        assert_eq!(
            proof.final_request_digest(),
            Digest32::of_bytes(&attempt.body)
        );
        let reads = evidence
            .memory_observations()
            .expect("original complete owner reads");
        assert_eq!(reads.len(), 5);
        assert_eq!(reads[0], original);
        for actual in &reads {
            assert_eq!(actual.candidates, original.candidates);
            assert_eq!(actual.input, original.input);
            assert_eq!(
                actual.candidate_receipt_digest,
                actual
                    .recompute_candidate_receipt()
                    .expect("original read receipt")
            );
        }
        assert_eq!(
            admin
                .as_ref()
                .expect("original writer")
                .frontier()
                .expect("frontier"),
            frontier_before
        );
    }
    assert!(
        evidence
            .terminal_observation()
            .expect("no provider result")
            .is_none()
    );
    assert_eq!(cut_digest(&test).await, memory_before);
    test.stop().await;
}

#[path = "objective_memory_classification_memory_tests.rs"]
mod content_classification;

#[path = "objective_memory_authority_reader_tests.rs"]
mod stable_reader;

#[path = "generation_memory_authority_materials_tests.rs"]
mod material_issuer;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_public_authority_reader_reaches_original_guard_and_body() {
    consume_with_actual_authority(false, false).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_public_authority_reader_rejects_other_principal_same_record() {
    consume_with_actual_authority(true, false).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_final_body_rejects_actual_record_revoke_after_first_cut() {
    consume_with_actual_authority(false, true).await;
}
