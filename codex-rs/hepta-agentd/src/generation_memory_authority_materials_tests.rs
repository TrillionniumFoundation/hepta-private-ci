//! Qualification policy/tokenizer around real Memory and the original authority
//! writer. No production classification, calibrated value or model admission.

use super::*;
use crate::AgentdAuthorityGenerationMaterialsV1;
use crate::AgentdAuthorityMemoryPolicyV1;
use crate::AgentdGenerationMemoryMaterialOwnerV1;
use crate::AgentdUnissuedMemoryMaterialsV1;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

struct Policy {
    qualification: QualificationAdapters,
    live: AtomicBool,
    bad_secret: AtomicBool,
    calls: AtomicUsize,
    selections: AtomicUsize,
    fail_selection_at: AtomicUsize,
}

impl Policy {
    fn new() -> Arc<Self> {
        Arc::new(Self {
            qualification: QualificationAdapters::new(),
            live: AtomicBool::new(true),
            bad_secret: AtomicBool::new(false),
            calls: AtomicUsize::new(0),
            selections: AtomicUsize::new(0),
            fail_selection_at: AtomicUsize::new(0),
        })
    }
}

fn selection() -> GenerationTokenizerSelectionV1 {
    GenerationTokenizerSelectionV1 {
        provider_id: "qualification-provider".into(),
        model: "qualification-model".into(),
        revision: "1".repeat(40),
        manifest_sha256: digest("qualification.explicit-manifest"),
        counting_profile_sha256: digest("qualification.explicit-counting-profile"),
    }
}

impl AgentdAuthorityMemoryPolicyV1 for Policy {
    type Observation = ();

    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selected: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError> {
        let observation = self.selections.fetch_add(1, Ordering::SeqCst) + 1;
        if !self.live.load(Ordering::SeqCst)
            || observation == self.fail_selection_at.load(Ordering::SeqCst)
            || configuration.configuration().provider_id != selected.provider_id
            || configuration.configuration().model != selected.model
            || profile != &self.qualification.qualification_profile()
        {
            return Err(AgentdError::Protocol(
                "qualification policy or model changed".into(),
            ));
        }
        Ok(())
    }

    fn unissued_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
        identity: &ExactTokenizerIdentityV2,
        verifier: Digest32,
    ) -> Result<AgentdUnissuedMemoryMaterialsV1<Self::Observation>, AgentdError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let mut explicit =
            self.qualification
                .compilation_materials(memory, predictions, request)?;
        assert_eq!(&explicit.provider_tokenizer_identity, identity);
        explicit.request.admission_verifier_digest = verifier;
        if self.bad_secret.load(Ordering::SeqCst) {
            explicit.admissions[0].admission.contains_secret = true;
            explicit.admissions[0].admission.record_digest =
                explicit.admissions[0].admission.compute_digest();
        }
        // Discard the old qualification snapshot. Only the actual original
        // authority writer below may issue the plan's records.
        Ok(AgentdUnissuedMemoryMaterialsV1 {
            request: explicit.request,
            maximum_final_request_tokens: explicit.maximum_final_request_tokens,
            admissions: explicit.admissions,
            observation: (),
        })
    }

    fn require_current_materials(
        &self,
        _materials: &AgentdUnissuedMemoryMaterialsV1<Self::Observation>,
    ) -> Result<(), AgentdError> {
        if !self.live.load(Ordering::SeqCst) {
            return Err(AgentdError::Protocol(
                "qualification material owner retired".into(),
            ));
        }
        Ok(())
    }
}

type Materials = AgentdAuthorityGenerationMaterialsV1<Policy>;

fn prepare_materials(
    template: &Arc<Materials>,
    policy: &Policy,
    host: &Host,
    attempt: &str,
) -> Arc<Materials> {
    let request = host.input(attempt);
    let configuration = request
        .turn_store
        .get::<HostedModelConfigurationObservationV1>()
        .expect("actual model-client observation");
    Arc::clone(template)
        .for_physical_attempt(
            &id(attempt),
            &configuration,
            &selection(),
            &policy.qualification.qualification_profile(),
        )
        .expect("fresh material owner for this actual attempt")
}

async fn material_issuer_case(fault: &str) {
    let (test, _model, source) = physical_probe(Some("another actual lemon candidate")).await;
    let host = Host::new();
    let directory = tempfile::tempdir().expect("authority directory");
    let registry = Arc::new(
        AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
            &directory.path().join("authority"),
            "material-owner".into(),
            Arc::new(Frontier(Mutex::new(
                AuthorityLeaseFrontier::for_empty_epoch(1).unwrap(),
            ))),
        )
        .expect("original persistent authority"),
    );
    let policy = Policy::new();
    let template = Materials::new(
        &source,
        &registry,
        Arc::clone(&policy),
        1,
        digest("qualification.physical-scope"),
        digest("qualification.physical-domain"),
        2,
    )
    .expect("actual signed source and original writer");
    let first = prepare_materials(&template, &policy, &host, "material-attempt-a");
    let configuration = host
        .input("material-attempt-a")
        .turn_store
        .get::<HostedModelConfigurationObservationV1>()
        .unwrap();
    assert!(
        Arc::clone(&template)
            .for_physical_attempt(
                &id("material-attempt-a"),
                &configuration,
                &selection(),
                &policy.qualification.qualification_profile(),
            )
            .is_err(),
        "the original template cannot reopen a claimed actual attempt"
    );
    let second = prepare_materials(&template, &policy, &host, "material-attempt-b");
    assert!(!Arc::ptr_eq(&first, &second));
    assert!(!Arc::ptr_eq(&first, &template));
    assert!(
        Arc::clone(&template)
            .for_physical_attempt(
                &id("material-attempt-c"),
                &configuration,
                &selection(),
                &policy.qualification.qualification_profile(),
            )
            .is_err(),
        "the explicit original capacity cannot grow"
    );
    assert!(
        Arc::clone(&first)
            .for_physical_attempt(
                &id("material-attempt-c"),
                &configuration,
                &selection(),
                &policy.qualification.qualification_profile(),
            )
            .is_err()
    );
    let memory_cut = cut_digest(&test).await;
    let memory = source
        .read_candidates("lemon", 4)
        .await
        .expect("one actual Memory read");
    let predictions = memory
        .observe_rank_predictions()
        .await
        .expect("actual rank owner");
    let identity = policy.qualification.identity().unwrap();
    let request = host.input("material-attempt-a");
    assert!(
        first
            .compilation_materials(&memory, &predictions, &request, &identity)
            .is_err()
    );
    let partial = fault == "second-cas";
    if partial {
        let mut old = policy
            .qualification
            .compilation_materials(&memory, &predictions, &request)
            .unwrap();
        assert!(old.admissions.len() >= 2);
        // Exact repeats are idempotent before the original writer checks CAS.
        // Preseed a live record from a distinct explicit fixture generation so
        // this negative case conflicts even when both plans share a clock tick.
        let current_record = old.admissions[1].admission.clone();
        let preexisting = &mut old.admissions[1].admission;
        preexisting.generation_vector_digest =
            digest("qualification.preexisting-second-cas-generation");
        preexisting.record_digest = preexisting.compute_digest();
        preexisting
            .validate_shape()
            .expect("valid preexisting admission from another fixture generation");
        assert_ne!(*preexisting, current_record);
        issue_context_admission_record_v1(
            &registry,
            memory.observation().input.owner_agent_id.clone(),
            1,
            &old.admissions[1].admission,
        )
        .expect("an existing second record makes CAS0 fail after the first new issue");
    }
    policy.bad_secret.store(fault == "secret", Ordering::SeqCst);
    let before = registry.frontier().unwrap();
    let issued = first.issue_for_physical_attempt(&memory, &predictions, &request, &identity);
    if fault == "secret" || partial {
        assert!(issued.is_err());
        let failed = registry.frontier().unwrap();
        assert_eq!(
            failed.store_revision,
            before.store_revision + u64::from(partial)
        );
        policy.bad_secret.store(false, Ordering::SeqCst);
        assert!(
            first
                .issue_for_physical_attempt(&memory, &predictions, &request, &identity)
                .is_err()
        );
        assert!(
            first
                .compilation_materials(&memory, &predictions, &request, &identity)
                .is_err()
        );
        assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
        assert_eq!(registry.frontier().unwrap(), failed);
        assert!(
            Arc::clone(&template)
                .for_physical_attempt(
                    &id("material-attempt-a"),
                    &configuration,
                    &selection(),
                    &policy.qualification.qualification_profile(),
                )
                .is_err(),
            "failed issuance never releases the original template claim"
        );
        if partial {
            let cut = registry
                .verifier()
                .read_scope_snapshot(&AuthorityLeaseScopeV1 {
                    operation_class: "context-admission-v2".into(),
                    destination_id: digest("qualification.physical-domain").to_string(),
                    scope_sha256: *digest("qualification.physical-scope").as_array(),
                })
                .unwrap();
            assert!(
                cut.leases
                    .iter()
                    .any(|row| row.lease.lease_id == "admission-material-attempt-a-0")
            );
            assert!(
                cut.revocations.is_empty(),
                "no automatic rollback or revoke"
            );
        }
    } else {
        issued.expect("explicit single-owner issuance");
        let after = registry.frontier().unwrap();
        assert_eq!(
            after.store_revision,
            before.store_revision + memory.observation().candidates.len() as u64
        );
        assert!(
            first
                .issue_for_physical_attempt(&memory, &predictions, &request, &identity)
                .is_err()
        );
        let material = first
            .compilation_materials(&memory, &predictions, &request, &identity)
            .expect("read-only retained materials");
        assert!(
            first
                .compilation_materials(
                    &memory,
                    &predictions,
                    &host.input("material-attempt-b"),
                    &identity,
                )
                .is_err()
        );
        assert!(
            second
                .compilation_materials(
                    &memory,
                    &predictions,
                    &host.input("material-attempt-b"),
                    &identity,
                )
                .is_err()
        );
        let record = &material.admissions[0].admission;
        assert!(first.verify_record(record));
        let first_cut = first
            .current_admission_successor(&material.snapshot)
            .unwrap();
        assert_eq!(
            first
                .current_admission_successor(&material.snapshot)
                .unwrap(),
            first_cut
        );
        assert_eq!(registry.frontier().unwrap(), after);
        assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
        let after = if fault == "concurrent" {
            second
                .issue_for_physical_attempt(
                    &memory,
                    &predictions,
                    &host.input("material-attempt-b"),
                    &identity,
                )
                .expect("another actual attempt issues through the same original writer");
            assert!(
                !first.verify_record(record),
                "the previous whole-namespace cut is stale"
            );
            assert!(
                first
                    .current_admission_successor(&material.snapshot)
                    .is_err()
            );
            assert!(
                first
                    .compilation_materials(&memory, &predictions, &request, &identity)
                    .is_err()
            );
            assert!(
                second
                    .compilation_materials(
                        &memory,
                        &predictions,
                        &host.input("material-attempt-b"),
                        &identity,
                    )
                    .is_ok()
            );
            assert_eq!(policy.calls.load(Ordering::SeqCst), 2);
            registry.frontier().unwrap()
        } else {
            after
        };
        policy.live.store(false, Ordering::SeqCst);
        assert!(!first.verify_record(record));
        assert!(
            first
                .current_admission_successor(&material.snapshot)
                .is_err()
        );
        assert!(
            first
                .compilation_materials(&memory, &predictions, &request, &identity)
                .is_err()
        );
        assert_eq!(registry.frontier().unwrap(), after);
    }
    assert_eq!(cut_digest(&test).await, memory_cut);
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn authority_materials_are_per_attempt_and_read_callbacks_never_reissue() {
    material_issuer_case("none").await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn authority_material_issuer_rejection_consumes_the_attempt_without_writes() {
    material_issuer_case("secret").await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn authority_material_partial_issue_preserves_leases_and_never_replays() {
    material_issuer_case("second-cas").await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn authority_materials_reject_an_older_namespace_cut_after_another_attempt_issues() {
    material_issuer_case("concurrent").await;
}

// These tokenizer methods remain the explicit existing qualification fixture.
// The material reader/issuer and complete physical consumer are the real code.
struct Physical {
    policy: Arc<Policy>,
    materials: Arc<Materials>,
}

impl ContextAdmissionVerifierV2 for Physical {
    fn verifier_digest(&self) -> Digest32 {
        self.materials.verifier_digest()
    }
    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        self.materials.verify_record(record)
    }
    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        self.materials.verify_snapshot(snapshot)
    }
}

impl ExactTokenizerV2 for Physical {
    fn tokenizer_digest(&self) -> Digest32 {
        self.policy.qualification.tokenizer_digest()
    }
    fn count_tokens(&self, bytes: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        self.policy.qualification.count_tokens(bytes)
    }
}

impl ExactProviderRequestTokenizerV2 for Physical {
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        self.policy.qualification.identity()
    }
    fn count_final_request_tokens(&self, bytes: &[u8]) -> Result<u64, ProviderRequestProofErrorV2> {
        self.policy.qualification.count_final_request_tokens(bytes)
    }
}

impl AgentdMemoryPhysicalAdaptersV1 for Physical {
    fn issue_for_physical_attempt(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
    ) -> Result<(), AgentdError> {
        self.materials.issue_for_physical_attempt(
            memory,
            predictions,
            request,
            &self
                .identity()
                .map_err(|e| AgentdError::Invalid(e.to_string()))?,
        )
    }
    fn compilation_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        self.materials.compilation_materials(
            memory,
            predictions,
            request,
            &self
                .identity()
                .map_err(|e| AgentdError::Invalid(e.to_string()))?,
        )
    }
    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        self.materials.current_admission_successor(predecessor)
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_runs_the_explicit_issuer_once_before_read_only_materials() {
    let (test, model, source) = physical_probe(None).await;
    let host = Host::new();
    let directory = tempfile::tempdir().expect("authority directory");
    let registry = Arc::new(
        AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
            &directory.path().join("authority"),
            "physical-material-owner".into(),
            Arc::new(Frontier(Mutex::new(
                AuthorityLeaseFrontier::for_empty_epoch(1).unwrap(),
            ))),
        )
        .expect("original persistent authority"),
    );
    let policy = Policy::new();
    let template = Materials::new(
        &source,
        &registry,
        Arc::clone(&policy),
        1,
        digest("qualification.physical-scope"),
        digest("qualification.physical-domain"),
        2,
    )
    .expect("actual source and original issuer");
    let materials = prepare_materials(&template, &policy, &host, "physical-issuer-attempt");
    let adapters = Arc::new(Physical {
        policy: Arc::clone(&policy),
        materials,
    });
    let contributor = source
        .physical_input(host.scope(), "lemon".to_owned(), 4, adapters)
        .expect("original physical consumer");
    let memory_cut = cut_digest(&test).await;
    let before = registry.frontier().unwrap();
    let (proposal, evidence) = contributor
        .prepare_attempt(host.input("physical-issuer-attempt"))
        .await
        .expect("explicit issuer precedes the unchanged read-only compiler");
    assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
    assert_eq!(evidence.rank_predictions().model_pin(), &model.pin);
    let original = evidence.memory_observations().unwrap()[0].clone();
    let after = registry.frontier().unwrap();
    assert_eq!(
        after.store_revision,
        before.store_revision + original.candidates.len() as u64
    );
    let attempt = prepared(proposal, "independent qualification instruction");
    attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding.clone())
        .await
        .expect("original final-use guard");
    attempt
        .observer
        .observe_encoded_body(&attempt.body)
        .await
        .expect("original complete encoded-body consumer");
    let reads = evidence.memory_observations().unwrap();
    assert_eq!(reads.len(), 5);
    assert_eq!(reads[0], original);
    assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
    assert_eq!(registry.frontier().unwrap(), after);
    assert_eq!(cut_digest(&test).await, memory_cut);
    assert!(evidence.terminal_observation().unwrap().is_none());
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn authority_material_factory_failure_keeps_the_claim_before_any_issue() {
    let (test, _model, source) = physical_probe(None).await;
    let host = Host::new();
    let directory = tempfile::tempdir().expect("authority directory");
    let registry = Arc::new(
        AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
            &directory.path().join("authority"),
            "failed-factory-owner".into(),
            Arc::new(Frontier(Mutex::new(
                AuthorityLeaseFrontier::for_empty_epoch(1).unwrap(),
            ))),
        )
        .expect("original persistent authority"),
    );
    let policy = Policy::new();
    let template = Materials::new(
        &source,
        &registry,
        Arc::clone(&policy),
        1,
        digest("qualification.physical-scope"),
        digest("qualification.physical-domain"),
        2,
    )
    .unwrap();
    let configuration = host
        .input("factory-attempt")
        .turn_store
        .get::<HostedModelConfigurationObservationV1>()
        .unwrap();
    let profile = policy.qualification.qualification_profile();
    let before = registry.frontier().unwrap();
    let memory_cut = cut_digest(&test).await;
    policy.fail_selection_at.store(2, Ordering::SeqCst);
    assert!(
        Arc::clone(&template)
            .for_physical_attempt(
                &id("factory-attempt"),
                &configuration,
                &selection(),
                &profile,
            )
            .is_err(),
        "post-claim policy failure"
    );
    policy.fail_selection_at.store(0, Ordering::SeqCst);
    assert!(
        Arc::clone(&template)
            .for_physical_attempt(
                &id("factory-attempt"),
                &configuration,
                &selection(),
                &profile,
            )
            .is_err(),
        "failed factory cannot be retried as a fresh owner"
    );
    assert!(
        Arc::clone(&template)
            .for_physical_attempt(
                &id("different-core-attempt"),
                &configuration,
                &selection(),
                &profile,
            )
            .is_ok()
    );
    assert_eq!(policy.calls.load(Ordering::SeqCst), 0);
    assert_eq!(registry.frontier().unwrap(), before);
    assert_eq!(cut_digest(&test).await, memory_cut);
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_memory_authority_preserves_the_original_smaller_host_window_clamp() {
    let (test, model, source) = physical_probe(None).await;
    let host = Host::new();
    let directory = tempfile::tempdir().expect("authority directory");
    let registry = Arc::new(
        AuthorityLeaseRegistry::open_state_dir_with_frontier_store(
            &directory.path().join("authority"),
            "physical-material-owner".into(),
            Arc::new(Frontier(Mutex::new(
                AuthorityLeaseFrontier::for_empty_epoch(1).unwrap(),
            ))),
        )
        .expect("original persistent authority"),
    );
    let policy = Policy::new();
    let template = Materials::new(
        &source,
        &registry,
        Arc::clone(&policy),
        1,
        digest("qualification.physical-scope"),
        digest("qualification.physical-domain"),
        2,
    )
    .expect("actual source and original issuer");
    let materials = prepare_materials(&template, &policy, &host, "physical-authority-window");
    let adapters = Arc::new(Physical {
        policy: Arc::clone(&policy),
        materials,
    });
    let contributor = source
        .physical_input(host.scope(), "lemon".to_owned(), 4, adapters)
        .expect("original physical consumer");
    let memory_cut = cut_digest(&test).await;
    let before = registry.frontier().unwrap();
    // The generic authority's original 16,384 cap remains admitted. The
    // physical compiler narrows it to this actual host's smaller window.
    let mut request = host.input("physical-authority-window");
    request.model_context_window = Some(8192);
    let (proposal, evidence) = contributor
        .prepare_attempt(request)
        .await
        .expect("explicit issuer precedes the unchanged read-only compiler");
    assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
    assert_eq!(evidence.rank_predictions().model_pin(), &model.pin);
    let original = evidence.memory_observations().unwrap()[0].clone();
    let after = registry.frontier().unwrap();
    assert_eq!(
        after.store_revision,
        before.store_revision + original.candidates.len() as u64
    );
    let attempt = prepared(proposal, "independent qualification instruction");
    assert!(attempt.body.len() < 8192);
    attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding.clone())
        .await
        .expect("original final-use guard");
    attempt
        .observer
        .observe_encoded_body(&attempt.body)
        .await
        .expect("original complete encoded-body consumer");
    let reads = evidence.memory_observations().unwrap();
    assert_eq!(reads.len(), 5);
    assert_eq!(reads[0], original);
    assert_eq!(policy.calls.load(Ordering::SeqCst), 1);
    assert_eq!(registry.frontier().unwrap(), after);
    assert_eq!(cut_digest(&test).await, memory_cut);
    assert!(evidence.terminal_observation().unwrap().is_none());
    test.stop().await;
}
