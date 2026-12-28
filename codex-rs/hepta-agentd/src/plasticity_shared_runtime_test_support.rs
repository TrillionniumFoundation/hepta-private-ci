//! Synthetic signatures over actual shared writer, lifecycle and proposal stores.

use std::sync::Arc;

use codex_hepta_intelligence::TopologyAdmissionEvidenceV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;
use codex_hepta_intelligence::topology_admission_signing_payload_v1;
use codex_hepta_intelligence::topology_evaluation_signing_payload_v1;
use codex_hepta_intelligence::topology_generation_signing_payload_v1;
use codex_hepta_learning_artifacts::ArtifactEvent;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::TopologyChangeV2;
use codex_hepta_plasticity::TopologyOperationV2;
use codex_hepta_plasticity::build_writer_handoff_plan_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use tokio_util::sync::CancellationToken;

use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityOwnerEvidenceKindV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::PlasticityRuntimeBootstrapV1;
use crate::PlasticityRuntimeHandleV1;
use crate::VerifiedPlasticityOwnerEvidenceV1;

use super::super::PlasticityRuntimeOwnerV1;
use super::terminal;
use super::terminal::WitnessMode;
use super::terminal::digest;
use super::terminal::id;

struct MissingParameterEvidence;
impl PlasticityOwnerEvidenceResolverV1 for MissingParameterEvidence {
    fn resolve(
        &self,
        _query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        Err(PlasticityOwnerEvidenceErrorV1::Missing)
    }
}

pub(super) struct Fixture {
    pub root: tempfile::TempDir,
    pub state: Arc<AgentdState>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub signing: terminal::Signing,
    pub artifacts: ArtifactRegistry,
    pub handle: PlasticityRuntimeHandleV1,
    pub owner: Option<PlasticityRuntimeOwnerV1>,
    pub cancellation: CancellationToken,
}

impl Fixture {
    pub async fn new(mode: WitnessMode) -> Self {
        let terminal = terminal::Fixture::new(mode).await;
        let terminal::Fixture {
            root,
            state,
            learning,
            signing,
            config,
            cancellation,
            ..
        } = terminal;
        let mut artifacts = ArtifactRegistry::new();
        artifacts
            .append(ArtifactEvent::Register {
                event_id: id("shared-plasticity-register"),
                manifest: ArtifactManifest {
                    artifact_id: id("artifact:baseline"),
                    kind: ArtifactKind::Model,
                    generation: generation(/*value*/ 1),
                    predecessor_id: None,
                    content_digest: digest("shared-plasticity-baseline"),
                    objective_digest: signing.verifier.objective_digest(),
                    support_digest: digest("shared-plasticity-support"),
                    producer_id: id("shared-plasticity-generator"),
                    compatibility_digest: digest("shared-plasticity-compatibility"),
                    encoded_size_bytes: 64,
                },
            })
            .expect("actual baseline registry");
        let policy = PlasticityOwnerEvidencePolicyV1::from_rules(
            [
                PlasticityOwnerEvidenceKindV1::Dataset,
                PlasticityOwnerEvidenceKindV1::UpdateRule,
                PlasticityOwnerEvidenceKindV1::Modulator,
                PlasticityOwnerEvidenceKindV1::ModulatorBroadcast,
                PlasticityOwnerEvidenceKindV1::Eligibility,
                PlasticityOwnerEvidenceKindV1::ParameterSignal,
                PlasticityOwnerEvidenceKindV1::MutationPolicy,
            ]
            .into_iter()
            .map(|kind| (kind, id("shared-plasticity-parameter-owner")))
            .collect(),
        )
        .expect("parameter owner policy");
        let file = |name: &str| {
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(root.path().join(name))
                .expect("new proposal file")
        };
        let (parameter_writer, parameter_anchor) = crate::bootstrap_agentd_plasticity_writer_v1(
            file("parameter"),
            file("parameter-anchor"),
            digest("shared-parameter-scope"),
            /*maximum_records*/ 16,
        )
        .expect("parameter writer");
        let (topology_writer, topology_anchor) = crate::bootstrap_agentd_topology_writer_v1(
            file("topology"),
            file("topology-anchor"),
            digest("shared-topology-scope"),
            /*maximum_records*/ 16,
        )
        .expect("topology writer");
        let bootstrap = PlasticityRuntimeBootstrapV1::new_shared(
            /*capacity*/ 2,
            artifacts.clone(),
            Arc::clone(&learning),
            Box::new(MissingParameterEvidence),
            policy,
            parameter_writer,
            parameter_anchor,
            topology_writer,
            topology_anchor,
        )
        .expect("shared bootstrap");
        assert!(bootstrap.require_policy_host(/*host*/ None).is_err());
        let mut config = config
            .with_plasticity_runtime_bootstrap(bootstrap)
            .expect("configure the exact existing owner");
        let (handle, owner) = config
            .take_plasticity_runtime_bootstrap()
            .expect("single bootstrap transfer")
            .into_channel()
            .expect("bounded channel");
        assert!(config.take_plasticity_runtime_bootstrap().is_none());
        state
            .attach_plasticity_runtime(handle.clone())
            .expect("actual state producer");
        state.mark_app_server_ready().expect("current lifecycle");
        Self {
            root,
            state,
            learning,
            signing,
            artifacts,
            handle,
            owner: Some(owner),
            cancellation,
        }
    }

    pub fn start(&mut self) -> tokio_util::task::AbortOnDropHandle<Result<(), crate::AgentdError>> {
        tokio_util::task::AbortOnDropHandle::new(tokio::spawn(
            self.owner
                .take()
                .expect("single owner")
                .run(Arc::clone(&self.state), self.cancellation.clone()),
        ))
    }

    pub fn append_decision(&self, name: &str, predecessor: Digest32) -> Digest32 {
        let decision = terminal::decision(name);
        let evidence = self.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&decision).expect("Decision payload"),
        );
        self.learning
            .with_writer(|writer| {
                writer.append_decision(
                    predecessor,
                    decision,
                    &evidence,
                    crate::authbus_ingress::now_ms().expect("native clock"),
                )
            })
            .expect("unique writer lock")
            .expect("actual witnessed Decision")
            .chain_digest
    }

    pub fn proposal_bytes(&self) -> Vec<Vec<u8>> {
        [
            "parameter",
            "parameter-anchor",
            "topology",
            "topology-anchor",
        ]
        .into_iter()
        .map(|name| std::fs::read(self.root.path().join(name)).expect("proposal bytes"))
        .collect()
    }
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("fixture generation")
}

pub(super) fn topology_request(
    fixture: &Fixture,
    head: Digest32,
) -> TopologyPlasticityProductRequestV1 {
    let signing = &fixture.signing;
    let selected_artifact_digest = digest("shared-plasticity-baseline");
    let window = ProposalWindowV2 {
        window_id: id("window:topology:lifetime"),
        window_digest: digest("window:topology:lifetime"),
    };
    let handoff = build_writer_handoff_plan_v1(
        id("module:topology:lifetime"),
        id("owner:topology:current"),
        id("owner:topology:next"),
        /*predecessor_writer_fence*/ 1,
        /*successor_writer_fence*/ 2,
        digest("topology:source-store:lifetime"),
        digest("topology:migration:lifetime"),
        digest("topology:rollback:lifetime"),
        digest("topology:ack:lifetime"),
    )
    .expect("topology handoff");
    let change = TopologyChangeV2 {
        module_id: id("module:topology:lifetime"),
        operation: TopologyOperationV2::Replace,
        predecessor_digest: Some(digest("topology:predecessor:lifetime")),
        candidate_digest: Some(digest("topology:candidate:lifetime")),
        capability_typing_digest: digest("topology:capability:lifetime"),
        compatibility_plan_digest: digest("topology:compatibility:lifetime"),
        lesion_ablation_digest: digest("topology:lesion:lifetime"),
        resource_review_digest: digest("topology:resource:lifetime"),
        security_review_digest: digest("topology:security:lifetime"),
        migration_digest: handoff.migration_digest,
        rollback_digest: handoff.rollback_digest,
        writer_handoff_digest: handoff.plan_digest,
        evidence_digest: digest("topology:evidence:lifetime"),
    };
    let mut request = TopologyPlasticityProductRequestV1 {
        proposal_id: id("proposal:topology:agentd-lifetime"),
        proposer_generation_id: signing.principals[0].principal_id.clone(),
        selected_artifact_digest,
        window: window.clone(),
        baseline_generation: generation(/*value*/ 1),
        candidate_generation: generation(/*value*/ 2),
        rollback_predecessor_digest: selected_artifact_digest,
        changes: vec![change],
        handoffs: vec![handoff],
        admission: TopologyAdmissionEvidenceV1 {
            baseline_id: id("artifact:baseline"),
            objective_digest: signing.verifier.objective_digest(),
            selected_artifact_digest,
            artifact_registry_head_digest: Digest32::ZERO,
            qualification_evidence_head_digest: Digest32::ZERO,
            window: window.clone(),
            baseline_generation: generation(/*value*/ 1),
            candidate_generation: generation(/*value*/ 2),
            generation_digest: Digest32::ZERO,
            evaluation_receipt_digest: digest("topology:evaluation:lifetime"),
        },
        generator_attestation: signing
            .sign(LearningEvidenceRoleV1::Generator, b"topology-placeholder"),
        observer_attestation: signing
            .sign(LearningEvidenceRoleV1::Observer, b"topology-placeholder"),
        evaluator_attestation: signing
            .sign(LearningEvidenceRoleV1::Evaluator, b"topology-placeholder"),
        expected_registry_predecessor: Digest32::ZERO,
    };

    let generation_payload =
        topology_generation_signing_payload_v1(&request).expect("topology generation payload");
    let generation_digest = Digest32::of_bytes(&generation_payload);
    request.admission =
        crate::topology_plasticity_host::owner_frontier::resolve_topology_at_owner_head(
            &crate::AgentdTopologyAdmissionInputV1 {
                baseline_id: id("artifact:baseline"),
                objective_digest: signing.verifier.objective_digest(),
                selected_artifact_digest,
                window,
                baseline_generation: generation(/*value*/ 1),
                candidate_generation: generation(/*value*/ 2),
                generation_digest,
                evaluation_receipt_digest: request.admission.evaluation_receipt_digest,
            },
            &fixture.artifacts,
            head,
        )
        .expect("resolve topology admission");
    request.generator_attestation =
        signing.sign(LearningEvidenceRoleV1::Generator, &generation_payload);
    request.observer_attestation = signing.sign(
        LearningEvidenceRoleV1::Observer,
        &topology_admission_signing_payload_v1(&request.admission),
    );
    request.evaluator_attestation = signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &topology_evaluation_signing_payload_v1(&request.admission),
    );
    request
}
