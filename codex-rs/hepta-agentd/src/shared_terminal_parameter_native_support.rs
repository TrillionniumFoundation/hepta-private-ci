//! Compose existing native signing/ledger/artifact and dynamic owner factories.
//! These are synthetic qualification inputs, not production feedback or adoption.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_intelligence::CandidateEvaluationAdmissionV1;
use codex_hepta_intelligence::ParameterPlasticityDispositionV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::PlasticityAdmissionEvidenceV1;
use codex_hepta_intelligence::no_change_disposition_signing_payload_v1;
use codex_hepta_intelligence::plasticity_admission_signing_payload_v1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_plasticity::build_generator_coverage_receipt_v1;
use codex_hepta_plasticity::generator_coverage_signing_payload_v1;
use codex_hepta_plasticity::parameter_generator_signing_payload_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use tempfile::TempDir;

use super::native;
use super::publication;
use super::sources;
use crate::AgentdPlasticityAdmissionInputV1;
use crate::ConcretePlasticityOwnerEvidenceResolverV1;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityOwnerEvidenceKindV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::SharedTerminalParameterPlasticityV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::VerifiedPlasticityOwnerEvidenceV1;
use crate::bootstrap_agentd_plasticity_writer_v1;
use crate::plasticity_host::resolve_agentd_plasticity_admission_from_snapshot_v1;
use crate::reopen_agentd_plasticity_writer_v1;
use crate::resolve_agentd_plasticity_owner_evidence_set_v1;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

#[derive(Clone)]
pub(super) struct DeferredResolver(Arc<Mutex<Option<ConcretePlasticityOwnerEvidenceResolverV1>>>);

impl PlasticityOwnerEvidenceResolverV1 for DeferredResolver {
    fn resolve(
        &self,
        query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        self.0
            .lock()
            .map_err(|_| PlasticityOwnerEvidenceErrorV1::Unavailable)?
            .as_ref()
            .ok_or(PlasticityOwnerEvidenceErrorV1::Unavailable)?
            .resolve(query)
    }
}

pub(super) struct NativeCase {
    pub root: TempDir,
    pub fixture: native::Fixture,
    pub sources: sources::OwnerSources,
    pub request: ParameterPlasticityProductRequestV1,
    pub baseline: publication::PublishedContextArtifact,
}

impl NativeCase {
    pub async fn new() -> Self {
        let (root, mut fixture, resolver) = bootstrap().await;
        let dataset = native_dataset(&fixture);
        let mut sources = sources::build_owner_sources_with_dataset(
            root.path(),
            dataset,
            native::digest("native-objective"),
            native::digest("selected-artifact:lifetime"),
        );
        let baseline = publication::publish(
            &mut fixture,
            "artifact:baseline",
            ArtifactKind::Model,
            b"selected-artifact:lifetime".to_vec(),
            /*registry_generation*/ 1,
        );
        publication::publish(
            &mut fixture,
            "policy:update-rule",
            ArtifactKind::Policy,
            b"update-rule:lifetime".to_vec(),
            /*registry_generation*/ 2,
        );
        publication::publish(
            &mut fixture,
            "policy:mutation",
            ArtifactKind::Policy,
            publication::mutation_payload(&sources.profile.mutation_policy),
            /*registry_generation*/ 3,
        );
        publication::publish(
            &mut fixture,
            "policy:broadcast",
            ArtifactKind::Policy,
            publication::broadcast_payload(&sources.binding, sources.broadcast_digest),
            /*registry_generation*/ 4,
        );
        sources.artifacts = fixture
            .owner
            .as_ref()
            .expect("original owner")
            .artifacts
            .registry()
            .clone();
        sources.owner_policy = native_policy();
        let now = fixture.signing.now;
        let concrete = sources::resolver_at(&sources, now, now + 60_000);
        // No receipt fabrication or fallback: before installation this resolver
        // rejects every query; afterwards it delegates to the original owners.
        install(&resolver, concrete);
        let request = signed_request(&fixture, &sources, &resolver);
        Self {
            root,
            fixture,
            sources,
            request,
            baseline,
        }
    }

    pub async fn propose(&mut self) -> ParameterPlasticityProductReceiptV1 {
        let owner = self.fixture.owner.as_mut().expect("original owner");
        let reply = owner
            .execute(
                Request::ProposeParameter {
                    request: Box::new(self.request.clone()),
                },
                &self.fixture.state,
                &self.fixture.cancellation,
            )
            .await
            .expect("native dispatch verifies original owners and appends/anchors");
        let Reply::ParameterProposal(receipt) = owner
            .finish_reply(reply, &self.fixture.state, &self.fixture.cancellation)
            .expect("original post-transaction lifecycle check")
        else {
            panic!("expected original parameter proposal receipt");
        };
        *receipt
    }

    pub fn with_context<T>(
        &self,
        proposal: &ParameterProposalV2,
        clock: impl FnMut() -> Result<u64, Error>,
        consume: impl FnOnce(
            &ParameterProposalV2,
            &PlasticityAdmissionEvidenceV1,
            &ArtifactManifest,
            u64,
        ) -> T,
    ) -> Result<T, Error> {
        let owner = self.fixture.owner.as_ref().expect("original owner");
        self.fixture.learning.with_writer(|writer| {
            SharedTerminalRuntimeOwnerV1::require_admission(
                &self.fixture.state,
                &self.fixture.cancellation,
            )?;
            owner
                .parameter_plasticity
                .as_ref()
                .expect("configured parameter owner")
                .with_current_parameter_context(
                    &proposal.proposal_id,
                    proposal.proposal_digest,
                    &owner.artifacts,
                    writer,
                    clock,
                    consume,
                )
        })?
    }

    pub fn reopen_without_retained_context(&mut self) {
        let owner = self.fixture.owner.as_mut().expect("original owner");
        drop(
            owner
                .parameter_plasticity
                .take()
                .expect("original parameter owner"),
        );
        let (writer, anchor) = reopen_agentd_plasticity_writer_v1(
            existing_file(&self.root.path().join("proposal.registry")),
            existing_file(&self.root.path().join("proposal.anchor")),
            native::digest("native-parameter-context-scope"),
            /*maximum_records*/ 16,
        )
        .expect("original independent anchor reopens the exact proposal");
        owner.parameter_plasticity = Some(SharedTerminalParameterPlasticityV1::new(
            Box::new(sources::resolver_at(
                &self.sources,
                self.fixture.signing.now,
                self.fixture.signing.now + 60_000,
            )),
            native_policy(),
            writer,
            anchor,
        ));
    }
}

/// Reuse the original writer, independent anchor and native bootstrap for both
/// terminal and update qualification. The resolver rejects until real owners exist.
pub(super) async fn bootstrap() -> (TempDir, native::Fixture, DeferredResolver) {
    let root = tempfile::tempdir().expect("parameter store");
    let resolver = DeferredResolver(Arc::new(Mutex::new(/*t*/ None)));
    let (writer, anchor) = bootstrap_agentd_plasticity_writer_v1(
        new_file(&root.path().join("proposal.registry")),
        new_file(&root.path().join("proposal.anchor")),
        native::digest("native-parameter-context-scope"),
        /*maximum_records*/ 16,
    )
    .expect("original anchored writer bootstrap");
    let resources = SharedTerminalParameterPlasticityV1::new(
        Box::new(resolver.clone()),
        native_policy(),
        writer,
        anchor,
    );
    let fixture = native::Fixture::with_bootstrap(native::WitnessMode::Writable, |b| {
        b.with_parameter_plasticity(resources)
            .expect("explicit original native opt in")
    })
    .await;
    fixture.state.mark_app_server_ready().expect("app ready");
    (root, fixture, resolver)
}

pub(super) fn install(
    resolver: &DeferredResolver,
    concrete: ConcretePlasticityOwnerEvidenceResolverV1,
) {
    let mut slot = resolver.0.lock().expect("test resolver slot");
    assert!(slot.is_none());
    *slot = Some(concrete);
}

pub(super) fn clock() -> Result<u64, Error> {
    crate::shared_terminal_clock::SharedTerminalClockV1::NativeMilliseconds
        .now()
        .map_err(Into::into)
}

fn native_policy() -> PlasticityOwnerEvidencePolicyV1 {
    use PlasticityOwnerEvidenceKindV1 as Kind;
    PlasticityOwnerEvidencePolicyV1::from_rules(vec![
        (Kind::Dataset, native::id("evaluator")),
        (Kind::UpdateRule, native::id("native-cell-producer")),
        (Kind::MutationPolicy, native::id("native-cell-producer")),
        (Kind::Modulator, native::id("owner:utility.ndu")),
        (Kind::ModulatorBroadcast, native::id("native-cell-producer")),
        (Kind::Eligibility, native::id("owner:neuron.runtime")),
        (Kind::ParameterSignal, native::id("owner:neuron.runtime")),
    ])
    .expect("all seven original owner roles")
}

fn native_dataset(fixture: &native::Fixture) -> DatasetSnapshotReceiptV3 {
    native_dataset_from_decision(
        fixture,
        native::decision("native-parameter-context"),
        native::digest("native-observation-support"),
    )
}

pub(super) fn native_dataset_from_decision(
    fixture: &native::Fixture,
    decision: ProductionDecisionV2,
    observation_support: Digest32,
) -> DatasetSnapshotReceiptV3 {
    let now = fixture.signing.now;
    let decision_evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).expect("native decision payload"),
    );
    let outcome = AuthenticatedOutcomeV1 {
        record_id: native::id("native-parameter-context.outcome-record"),
        outcome_id: native::id("native-parameter-context.outcome"),
        episode_id: decision.episode_id.clone(),
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(FixedQ32::ONE),
        unit_profile_digest: native::digest("native-reward-units"),
        support_digest: observation_support,
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: native::digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now - 5),
        },
    };
    let outcome_evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    fixture
        .learning
        .with_writer(|writer| {
            SharedTerminalRuntimeOwnerV1::require_admission(&fixture.state, &fixture.cancellation)
                .expect("native lifecycle admission for dataset source");
            let receipt = writer
                .append_decision(Digest32::ZERO, decision, &decision_evidence, now)
                .expect("real authenticated Decision V2 append");
            writer
                .append_outcome(receipt.chain_digest, outcome, &outcome_evidence, now)
                .expect("independent authenticated Outcome V2 append");
            let plan = DatasetFreezePlanV2 {
                snapshot_id: native::id("dataset:native-parameter-context"),
                objective_digest: native::digest("native-objective"),
                inclusion_policy_digest: native::digest("native-parameter-context-inclusion"),
            };
            let evidence = fixture.signing.sign(
                LearningEvidenceRoleV1::Evaluator,
                &dataset_freeze_signing_payload_v2(
                    &writer.snapshot().expect("original snapshot"),
                    &plan,
                )
                .expect("original dataset signing payload"),
            );
            writer
                .freeze_dataset(plan, &evidence, now)
                .expect("original LedgerWriter freezes derived acknowledged frontiers")
        })
        .expect("original synchronized learning writer")
}

fn signed_request(
    fixture: &native::Fixture,
    sources: &sources::OwnerSources,
    resolver: &dyn PlasticityOwnerEvidenceResolverV1,
) -> ParameterPlasticityProductRequestV1 {
    let input = AgentdPlasticityAdmissionInputV1 {
        baseline_id: native::id("artifact:baseline"),
        objective_digest: sources.objective_digest,
        generator_profile: sources.profile.clone(),
        generated: sources.generated.clone(),
        baseline_generation: Generation::new(/*value*/ 1).expect("baseline"),
        candidate_generation: Generation::new(/*value*/ 2).expect("candidate"),
        dataset_digest: sources.dataset_digest,
        update_rule_digest: sources.update_rule_digest,
        modulator_digest: sources.modulator_digest,
        modulator_broadcast_digest: sources.broadcast_digest,
        eligibility_digest: sources.eligibility_digest,
    };
    signed_request_from_input(
        fixture,
        input,
        resolver,
        "proposal:native-parameter-context",
        Vec::new(),
    )
}

pub(super) fn signed_request_from_input(
    fixture: &native::Fixture,
    input: AgentdPlasticityAdmissionInputV1,
    resolver: &dyn PlasticityOwnerEvidenceResolverV1,
    proposal_id: &str,
    evaluations: Vec<CandidateEvaluationAdmissionV1>,
) -> ParameterPlasticityProductRequestV1 {
    let artifacts = fixture
        .owner
        .as_ref()
        .expect("original owner")
        .artifacts
        .registry()
        .clone();
    let snapshot = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("original writer")
        .expect("original snapshot");
    let now = clock().expect("native request clock");
    let owner_frontier = resolve_agentd_plasticity_owner_evidence_set_v1(
        &input,
        resolver,
        &native_policy(),
        artifacts.snapshot().head_digest,
        snapshot.head_digest,
        now,
    )
    .expect("original concrete owner frontier");
    let coverage = build_generator_coverage_receipt_v1(
        &input.generator_profile,
        &input.generated,
        input
            .generator_profile
            .mutation_policy
            .rules
            .iter()
            .map(|r| r.parameter_id.clone())
            .collect(),
        Vec::new(),
        owner_frontier,
    )
    .expect("original coverage proof");
    let admission = resolve_agentd_plasticity_admission_from_snapshot_v1(
        &input,
        &coverage,
        &artifacts,
        &snapshot,
        resolver,
        &native_policy(),
        now,
    )
    .expect("original native owner admission");
    let generator_attestation = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &parameter_generator_signing_payload_v3(&input.generated),
    );
    let admission_attestation = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &plasticity_admission_signing_payload_v1(&admission),
    );
    let coverage_attestation = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &generator_coverage_signing_payload_v1(&coverage),
    );
    let no_change_attestation = if input
        .generated
        .candidates
        .iter()
        .any(|candidate| candidate.kind == ParameterCandidateKindV2::Update)
    {
        None
    } else {
        Some(
            fixture.signing.sign(
                LearningEvidenceRoleV1::Evaluator,
                &no_change_disposition_signing_payload_v1(
                    &input.generated,
                    &admission,
                    ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
                )
                .expect("original independent terminal disposition"),
            ),
        )
    };
    ParameterPlasticityProductRequestV1 {
        proposal_id: native::id(proposal_id),
        generator_profile: input.generator_profile,
        generated: input.generated,
        coverage,
        generator_attestation,
        admission,
        admission_attestation,
        coverage_attestation,
        no_change_attestation,
        evaluations,
        expected_registry_predecessor: Digest32::ZERO,
    }
}

fn new_file(path: &Path) -> File {
    OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(path)
        .expect("new independent proposal file")
}

fn existing_file(path: &Path) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .expect("existing independently anchored proposal file")
}
