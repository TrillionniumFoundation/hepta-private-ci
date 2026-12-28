//! Actual signed learning rows and live NDU/neuron evidence at shared admission.

use super::*;
use crate::AgentdPlasticityHostErrorV1;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::PlasticityRuntimeCallErrorV1;
use crate::VerifiedPlasticityOwnerEvidenceV1;
use crate::plasticity_host::owner_frontier::resolve_parameter_at_owner_head;
use codex_hepta_intelligence::ParameterPlasticityProductErrorV1;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use std::time::Duration;

use crate::intuition_policy::shared_terminal_runtime_tests::support as terminal;

struct PausedResolver {
    inner: ConcretePlasticityOwnerEvidenceResolverV1,
    entered: Mutex<Option<tokio::sync::oneshot::Sender<()>>>,
    release: Mutex<std::sync::mpsc::Receiver<()>>,
}

impl PlasticityOwnerEvidenceResolverV1 for PausedResolver {
    fn resolve(
        &self,
        query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        let actual = self.inner.resolve(query)?;
        if let Some(entered) = self.entered.lock().expect("pause lock").take() {
            entered.send(()).expect("resolver entry observer");
            self.release
                .lock()
                .expect("release lock")
                .recv_timeout(Duration::from_secs(/*secs*/ 5))
                .expect("bounded resolver release");
        }
        Ok(actual)
    }
}

struct Fixture {
    terminal: terminal::Fixture,
    files: RuntimeFiles,
    request: ParameterPlasticityProductRequestV1,
    owner: Option<crate::plasticity_runtime::PlasticityRuntimeOwnerV1>,
    entered: Option<tokio::sync::oneshot::Receiver<()>>,
    release: std::sync::mpsc::Sender<()>,
    expires_at: u64,
}

impl Fixture {
    async fn new(pause: bool, owner_valid_for: u64, signature_valid_for: u64) -> Self {
        let terminal = terminal::Fixture::new(terminal::WitnessMode::Writable).await;
        let dataset = freeze_actual_rows(&terminal);
        let sources = build_owner_sources_from_dataset(
            terminal.root.path(),
            dataset,
            terminal.signing.verifier.objective_digest(),
            digest("native-parameter-baseline"),
        );
        let observed_at = terminal.signing.now - 1_000;
        let owner_expires_at = terminal.signing.now + owner_valid_for;
        let evidence_expires_at = terminal.signing.now + signature_valid_for;
        let current = crate::authbus_ingress::now_ms().expect("native clock");
        assert!(current < owner_expires_at.min(evidence_expires_at));
        let resolver = resolver_at(&sources, observed_at, owner_expires_at);
        let request =
            signed_native_request(&terminal, &sources, &resolver, evidence_expires_at, current);
        let files = runtime_files(terminal.root.path());
        let (parameter_writer, parameter_anchor) = bootstrap_agentd_plasticity_writer_v1(
            new_file(&files.parameter_registry),
            new_file(&files.parameter_anchor),
            digest("native-parameter-scope"),
            /*maximum_records*/ 16,
        )
        .expect("actual parameter writer");
        let (topology_writer, topology_anchor) = bootstrap_agentd_topology_writer_v1(
            new_file(&files.topology_registry),
            new_file(&files.topology_anchor),
            digest("native-topology-scope"),
            /*maximum_records*/ 16,
        )
        .expect("actual topology writer");
        let (entered, entered_rx) = tokio::sync::oneshot::channel();
        let (release, release_rx) = std::sync::mpsc::channel();
        let bootstrap = PlasticityRuntimeBootstrapV1::new_shared(
            /*capacity*/ 2,
            sources.artifacts,
            Arc::clone(&terminal.learning),
            Box::new(PausedResolver {
                inner: resolver,
                entered: Mutex::new(pause.then_some(entered)),
                release: Mutex::new(release_rx),
            }),
            sources.owner_policy,
            parameter_writer,
            parameter_anchor,
            topology_writer,
            topology_anchor,
        )
        .expect("shared existing product sink");
        let owner = crate::plasticity_runtime::compose_plasticity_runtime_v1(
            &terminal.state,
            Some(bootstrap),
        )
        .expect("actual state producer");
        terminal.state.mark_app_server_ready().expect("ready");
        Self {
            terminal,
            files,
            request,
            owner,
            entered: Some(entered_rx),
            release,
            expires_at: owner_expires_at.min(evidence_expires_at),
        }
    }

    fn start(&mut self) -> tokio_util::task::AbortOnDropHandle<Result<(), crate::AgentdError>> {
        tokio_util::task::AbortOnDropHandle::new(tokio::spawn(
            self.owner.take().expect("single owner").run(
                Arc::clone(&self.terminal.state),
                self.terminal.cancellation.clone(),
            ),
        ))
    }

    fn bytes(&self) -> Vec<Vec<u8>> {
        [
            self.files.parameter_registry.clone(),
            self.files.parameter_anchor.clone(),
            self.files.topology_registry.clone(),
            self.files.topology_anchor.clone(),
            self.terminal.root.path().join("learning/ledger"),
            self.terminal.root.path().join("learning/witness"),
        ]
        .into_iter()
        .map(|path| std::fs::read(path).expect("actual owner bytes"))
        .collect()
    }
}

fn freeze_actual_rows(fixture: &terminal::Fixture) -> DatasetSnapshotReceiptV3 {
    let decision = terminal::decision("native-parameter");
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("native-parameter.outcome-record"),
        outcome_id: id("native-parameter.outcome"),
        episode_id: decision.episode_id.clone(),
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(fixture.signing.now),
        value: Some(FixedQ32::ONE),
        unit_profile_digest: digest("native-parameter-units"),
        support_digest: decision.support_digest,
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: fixture.signing.now,
            expected_delay_profile_digest: digest("native-parameter-delay"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(fixture.signing.now),
        },
    };
    fixture
        .learning
        .with_writer(|writer| {
            let decision_evidence = fixture.signing.sign(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&decision).expect("Decision payload"),
            );
            let appended = writer
                .append_decision(
                    Digest32::ZERO,
                    decision,
                    &decision_evidence,
                    fixture.signing.now,
                )
                .expect("actual signed Decision");
            let outcome_evidence = fixture.signing.sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
            );
            writer
                .append_outcome(
                    appended.chain_digest,
                    outcome,
                    &outcome_evidence,
                    fixture.signing.now,
                )
                .expect("actual independently signed Outcome");
            let plan = DatasetFreezePlanV2 {
                snapshot_id: id("native-parameter.dataset"),
                objective_digest: writer.verifier().objective_digest(),
                inclusion_policy_digest: digest("native-parameter-active-rows"),
            };
            let payload = dataset_freeze_signing_payload_v2(
                &writer.snapshot().expect("actual snapshot"),
                &plan,
            )
            .expect("freeze payload");
            let evidence = fixture
                .signing
                .sign(LearningEvidenceRoleV1::Evaluator, &payload);
            let dataset = writer
                .freeze_dataset(plan, &evidence, fixture.signing.now)
                .expect("Evaluator freeze from current signed rows");
            assert_eq!(dataset.snapshot.source_record_digests.len(), 2);
            assert_eq!(dataset.snapshot.pending_outcomes, 0);
            assert_eq!(dataset.snapshot.censored_outcomes, 0);
            dataset
        })
        .expect("sole product writer")
}

fn signed_native_request(
    fixture: &terminal::Fixture,
    sources: &OwnerSources,
    resolver: &ConcretePlasticityOwnerEvidenceResolverV1,
    expires_at: u64,
    now: u64,
) -> ParameterPlasticityProductRequestV1 {
    let input = crate::AgentdPlasticityAdmissionInputV1 {
        baseline_id: id("artifact:baseline"),
        objective_digest: sources.objective_digest,
        generator_profile: sources.profile.clone(),
        generated: sources.generated.clone(),
        baseline_generation: generation(/*value*/ 1),
        candidate_generation: generation(/*value*/ 2),
        dataset_digest: sources.dataset_digest,
        update_rule_digest: sources.update_rule_digest,
        modulator_digest: sources.modulator_digest,
        modulator_broadcast_digest: sources.broadcast_digest,
        eligibility_digest: sources.eligibility_digest,
    };
    let head = fixture
        .learning
        .with_writer(|writer| writer.acknowledged_head_digest())
        .expect("same owner")
        .expect("witnessed frontier");
    let owner_frontier = resolve_agentd_plasticity_owner_evidence_set_v1(
        &input,
        resolver,
        &sources.owner_policy,
        sources.artifacts.snapshot().head_digest,
        head,
        now,
    )
    .expect("actual owner evidence");
    let coverage = build_generator_coverage_receipt_v1(
        &sources.profile,
        &sources.generated,
        sources
            .profile
            .mutation_policy
            .rules
            .iter()
            .map(|rule| rule.parameter_id.clone())
            .collect(),
        Vec::new(),
        owner_frontier,
    )
    .expect("coverage");
    let admission = resolve_parameter_at_owner_head(
        &input,
        &coverage,
        &sources.artifacts,
        head,
        resolver,
        &sources.owner_policy,
        now,
    )
    .expect("actual current admission");
    let sign = |role, payload: &[u8]| fixture.signing.sign_until(role, payload, expires_at);
    let no_change_payload = no_change_disposition_signing_payload_v1(
        &sources.generated,
        &admission,
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
    )
    .expect("no-update terminal payload");
    ParameterPlasticityProductRequestV1 {
        proposal_id: id("native-parameter.proposal"),
        generator_profile: sources.profile.clone(),
        generated: sources.generated.clone(),
        generator_attestation: sign(
            LearningEvidenceRoleV1::Generator,
            &parameter_generator_signing_payload_v3(&sources.generated),
        ),
        admission_attestation: sign(
            LearningEvidenceRoleV1::Observer,
            &plasticity_admission_signing_payload_v1(&admission),
        ),
        coverage_attestation: sign(
            LearningEvidenceRoleV1::Observer,
            &generator_coverage_signing_payload_v1(&coverage),
        ),
        no_change_attestation: Some(sign(LearningEvidenceRoleV1::Evaluator, &no_change_payload)),
        admission,
        coverage,
        evaluations: Vec::new(),
        expected_registry_predecessor: Digest32::ZERO,
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn native_shared_parameter_records_actual_no_update_once() {
    let mut fixture = Fixture::new(
        /*pause*/ false, /*owner_valid_for*/ 30_000, /*signature_valid_for*/ 30_000,
    )
    .await;
    let before = fixture.bytes();
    let owner = fixture.start();
    let (first, second) = tokio::join!(
        fixture
            .terminal
            .state
            .submit_parameter_plasticity_v1(fixture.request.clone(), /*now*/ 0),
        fixture
            .terminal
            .state
            .submit_parameter_plasticity_v1(fixture.request.clone(), /*now*/ 0),
    );
    let mut first = first.expect("first actual shared parameter admission");
    let mut second = second.expect("exact retry");
    assert_eq!(
        first.disposition,
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate
    );
    assert_eq!(first.registry.sequence, 1);
    assert!(matches!(
        (first.registry.disposition, second.registry.disposition),
        (AppendDisposition::Inserted, AppendDisposition::Unchanged)
            | (AppendDisposition::Unchanged, AppendDisposition::Inserted)
    ));
    first.registry.disposition = AppendDisposition::Unchanged;
    second.registry.disposition = AppendDisposition::Unchanged;
    assert_eq!(first, second);
    let after = fixture.bytes();
    assert_ne!(
        before[..2],
        after[..2],
        "proposal and independent anchor persist"
    );
    assert_eq!(before[2..], after[2..], "no other owner history changes");
    fixture.terminal.cancellation.cancel();
    owner.await.expect("owner task").expect("bounded shutdown");
}

#[derive(Clone, Copy)]
enum Transition {
    Fence,
    Cancel,
    OwnerExpiry,
    SignatureExpiry,
}

async fn reject_after_actual_resolver_entered(transition: Transition) {
    let owner_valid_for = if matches!(transition, Transition::OwnerExpiry) {
        3_000
    } else {
        30_000
    };
    let signature_valid_for = if matches!(transition, Transition::SignatureExpiry) {
        3_000
    } else {
        30_000
    };
    let mut fixture = Fixture::new(/*pause*/ true, owner_valid_for, signature_valid_for).await;
    let before = fixture.bytes();
    let owner = fixture.start();
    let state = Arc::clone(&fixture.terminal.state);
    let request = fixture.request.clone();
    let pending = tokio::spawn(async move {
        state
            .submit_parameter_plasticity_v1(request, /*now*/ 0)
            .await
    });
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        fixture.entered.take().expect("entry receiver"),
    )
    .await
    .expect("owner entered actual resolver")
    .expect("initial readiness and learning lock already passed");
    assert_eq!(
        fixture.bytes(),
        before,
        "no proposal append at resolver pause"
    );
    match transition {
        Transition::Fence => {
            fixture.terminal.state.mark_fenced();
            assert!(fixture.terminal.state.is_fenced().expect("current fence"));
        }
        Transition::Cancel => fixture.terminal.cancellation.cancel(),
        Transition::OwnerExpiry | Transition::SignatureExpiry => {
            tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
                while crate::authbus_ingress::now_ms().expect("native clock") <= fixture.expires_at
                {
                    tokio::time::sleep(Duration::from_millis(/*millis*/ 2)).await;
                }
            })
            .await
            .expect("original validity elapsed while resolving");
        }
    }
    fixture
        .release
        .send(())
        .expect("release original actual receipt");
    let result = pending.await.expect("proposal task");
    match transition {
        Transition::Fence | Transition::Cancel => assert!(
            matches!(result, Err(PlasticityRuntimeCallErrorV1::Unavailable)),
            "closed final admission: {result:?}"
        ),
        Transition::OwnerExpiry => assert!(
            matches!(
                result,
                Err(PlasticityRuntimeCallErrorV1::Parameter(
                    AgentdPlasticityHostErrorV1::OwnerEvidence(
                        PlasticityOwnerEvidenceErrorV1::Stale
                    )
                ))
            ),
            "original owner receipt expired: {result:?}"
        ),
        Transition::SignatureExpiry => assert!(
            matches!(
                result,
                Err(PlasticityRuntimeCallErrorV1::Parameter(
                    AgentdPlasticityHostErrorV1::Product(
                        ParameterPlasticityProductErrorV1::GeneratorEvidence(_)
                    )
                ))
            ),
            "original signature expired: {result:?}"
        ),
    }
    assert_eq!(
        fixture.bytes(),
        before,
        "rejection precedes every authoritative write"
    );
    fixture.terminal.cancellation.cancel();
    owner.await.expect("owner task").expect("bounded shutdown");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn fence_during_actual_resolution_rejects_before_parameter_append() {
    reject_after_actual_resolver_entered(Transition::Fence).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn cancellation_during_actual_resolution_rejects_before_parameter_append() {
    reject_after_actual_resolver_entered(Transition::Cancel).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn owner_receipt_expiry_during_actual_resolution_rejects_before_parameter_append() {
    reject_after_actual_resolver_entered(Transition::OwnerExpiry).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn signature_expiry_during_actual_resolution_rejects_before_parameter_append() {
    reject_after_actual_resolver_entered(Transition::SignatureExpiry).await;
}
