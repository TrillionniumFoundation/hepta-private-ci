use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use crate::CapabilityBindingV2;
use crate::CapabilityNecessityV2;
use crate::CapabilityRequirementV2;
use crate::CapabilitySnapshotRequestV2;
use crate::CoherentLaneFSnapshotV1;
use crate::LaneFStageV1;
use crate::PipelineDispositionV1;
use crate::PortDecisionV1;
use crate::PortFailureV1;
use crate::PortInputV1;
use crate::PortReceiptV1;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identity")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn snapshot_request() -> CapabilitySnapshotRequestV2 {
    let pairs = [
        ("objective.validation", "objective.compiler"),
        ("legal.actions", "intelligence.control"),
        ("intuition.decision", "intuition.policy"),
        ("context.compilation", "context.compiler"),
        ("dispatch.proposal", "runtime.agentd"),
        ("learning.record", "learning.ledger"),
    ];
    CapabilitySnapshotRequestV2 {
        objective_digest: digest("objective"),
        authority_epoch: 2,
        body_generation: Generation::new(/*value*/ 3).expect("generation"),
        configuration_digest: digest("configuration"),
        revocation_frontier_digest: digest("revocations"),
        requirements: pairs
            .iter()
            .map(|(capability, owner)| CapabilityRequirementV2 {
                capability_id: id(capability),
                owner_id: id(owner),
                contract_digest: digest("contract"),
                necessity: CapabilityNecessityV2::Required,
            })
            .collect(),
        bindings: pairs
            .iter()
            .map(|(capability, owner)| CapabilityBindingV2 {
                capability_id: id(capability),
                owner_id: id(owner),
                contract_digest: digest("contract"),
                implementation_digest: digest(owner),
                generation: Generation::new(/*value*/ 1).expect("generation"),
            })
            .collect(),
    }
}

fn request(snapshot: CapabilitySnapshotRequestV2) -> LaneFRunRequestV3 {
    let lane = CoherentLaneFSnapshotV1 {
        objective_revision: 1,
        authority_epoch: 2,
        body_generation: 3,
        model_artifact_digest: digest("model"),
        ndu_artifact_digest: digest("ndu"),
        neuron_checkpoint_digest: digest("neuron"),
        prompt_registry_generation: 4,
        learning_artifact_generation: 5,
        context_schema_revision: 6,
    };
    LaneFRunRequestV3 {
        run_id: id("run"),
        request_digest: digest("request"),
        snapshot: CapabilitySnapshotV2::admit(snapshot).expect("capability snapshot"),
        ndu_snapshot: NduSnapshotRefV1::from_lane_snapshot(
            &lane,
            id("subject"),
            /*subject_revision*/ 7,
            digest("objective"),
            digest("fence"),
            digest("ndu-snapshot"),
            /*ndu_generation*/ 8,
            digest("preference"),
            digest("utility"),
            digest("risk"),
            digest("baseline"),
            /*valid_until_unix_ms*/ 100,
            /*now_unix_ms*/ 1,
        )
        .expect("NDU snapshot reference"),
        budget: LaneFBudgetV1 {
            total_micros: 800,
            objective_micros: 100,
            legal_set_micros: 100,
            neural_micros: 100,
            prompt_micros: 100,
            intuition_micros: 100,
            context_micros: 100,
            dispatch_micros: 100,
            ledger_micros: 100,
        },
        now_unix_ms: 1,
    }
}

#[derive(Default)]
struct Ports {
    calls: Vec<LaneFStageV1>,
}

impl Ports {
    fn call(
        &mut self,
        input: &PortInputV1,
        producer: &str,
    ) -> Result<PortReceiptV1, PortFailureV1> {
        self.calls.push(input.stage);
        Ok(PortReceiptV1 {
            stage: input.stage,
            producer: id(producer),
            snapshot_digest: input.snapshot_digest,
            predecessor_digest: input.predecessor_digest,
            output_digest: digest(producer),
            decision: PortDecisionV1::Continue,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

macro_rules! port {
    ($method:ident, $owner:literal) => {
        fn $method(&mut self, input: &PortInputV1) -> Result<PortReceiptV1, PortFailureV1> {
            self.call(input, $owner)
        }
    };
}

impl LaneFShadowPortsV1 for Ports {
    port!(validate_objective, "objective.compiler");
    port!(build_legal_set, "intelligence.control");
    port!(collect_neural_signal, "neuron.runtime");
    port!(build_prompt_portfolio, "prompt.optimizer");
    port!(decide_intuition, "intuition.policy");
    port!(compile_context, "context.compiler");
    port!(propose_dispatch, "runtime.agentd");
    port!(record_learning, "learning.ledger");
}

#[test]
fn original_lane_constructor_runs_v3_without_conflating_v1_and_v2_digests() {
    let value = request(snapshot_request());
    let capability_digest = value.snapshot.digest();
    let reference_digest = value.ndu_snapshot.snapshot_digest;
    assert_ne!(value.ndu_snapshot.lane_snapshot_digest, capability_digest);
    let mut ports = Ports::default();
    let receipt = run_shadow_pipeline_v3(value, &mut ports).expect("valid V3 shadow run");
    assert_eq!(
        ports.calls,
        vec![
            LaneFStageV1::ObjectiveValidated,
            LaneFStageV1::LegalSetBuilt,
            LaneFStageV1::IntuitionDecided,
            LaneFStageV1::ContextCompiled,
            LaneFStageV1::DispatchProposed,
            LaneFStageV1::LearningRecorded,
        ]
    );
    assert_eq!(
        receipt.trace().absent_adapters(),
        &["neural.signal", "prompt.portfolio"]
    );
    assert_eq!(receipt.trace().trace().snapshot_digest, capability_digest);
    assert_eq!(
        receipt.trace().trace().disposition,
        PipelineDispositionV1::DispatchProposed
    );
    assert_eq!(
        receipt.trace().trace().authority,
        AuthorityPosture::DENY_ALL
    );
    receipt
        .trace()
        .trace()
        .validate()
        .expect("original shared trace");
    let mut bytes = b"hepta.intelligence.lane-f-pipeline.v3\0".to_vec();
    bytes.extend_from_slice(receipt.trace().digest().as_array());
    bytes.extend_from_slice(reference_digest.as_array());
    assert_eq!(receipt.ndu_snapshot_digest(), reference_digest);
    assert_eq!(receipt.digest(), Digest32::of_bytes(&bytes));
}

#[test]
fn v3_matches_the_unchanged_v2_trace_and_receipt_domain() {
    let value = request(snapshot_request());
    let v2 = run_shadow_pipeline_v2(
        LaneFRunRequestV2 {
            run_id: value.run_id.clone(),
            request_digest: value.request_digest,
            snapshot: value.snapshot.clone(),
            budget: value.budget,
        },
        &mut Ports::default(),
    )
    .expect("V2 shadow run");
    let v3 = run_shadow_pipeline_v3(value, &mut Ports::default()).expect("V3 shadow run");
    assert_eq!(v3.trace(), &v2);
}

#[test]
fn admitted_objective_epoch_and_body_drift_fail_before_owner_calls() {
    let mut objective = snapshot_request();
    objective.objective_digest = digest("other objective");
    let mut epoch = snapshot_request();
    epoch.authority_epoch += 1;
    let mut body = snapshot_request();
    body.body_generation = Generation::new(/*value*/ 4).expect("generation");
    for snapshot in [objective, epoch, body] {
        let mut ports = Ports::default();
        assert_eq!(
            run_shadow_pipeline_v3(request(snapshot), &mut ports),
            Err(PipelineErrorV3::NduSnapshot(
                NduSnapshotRefError::LaneMismatch
            ))
        );
        assert!(ports.calls.is_empty());
    }
}

#[test]
fn rehashed_reference_with_incoherent_lane_digest_fails_before_owner_calls() {
    let mut value = request(snapshot_request());
    value.ndu_snapshot.lane_snapshot_digest = value.snapshot.digest();
    value.ndu_snapshot.snapshot_digest = value.ndu_snapshot.canonical_digest();
    let mut ports = Ports::default();
    assert_eq!(
        run_shadow_pipeline_v3(value, &mut ports),
        Err(PipelineErrorV3::NduSnapshot(
            NduSnapshotRefError::LaneMismatch
        ))
    );
    assert!(ports.calls.is_empty());
}

#[test]
fn expired_and_tampered_references_fail_before_owner_calls() {
    let mut expired = request(snapshot_request());
    expired.now_unix_ms = expired.ndu_snapshot.valid_until_unix_ms;
    let mut tampered = request(snapshot_request());
    tampered.ndu_snapshot.preference_state_digest = digest("tampered preference");
    for (value, error) in [
        (expired, NduSnapshotRefError::Expired),
        (tampered, NduSnapshotRefError::DigestMismatch),
    ] {
        let mut ports = Ports::default();
        assert_eq!(
            run_shadow_pipeline_v3(value, &mut ports),
            Err(PipelineErrorV3::NduSnapshot(error))
        );
        assert!(ports.calls.is_empty());
    }
}

#[test]
fn v3_retains_existing_v2_capability_owner_rejection() {
    let mut missing = snapshot_request();
    missing.requirements.remove(0);
    missing.bindings.remove(0);
    let mut wrong = snapshot_request();
    wrong.requirements[0].owner_id = id("owner:wrong");
    wrong.bindings[0].owner_id = id("owner:wrong");
    for (snapshot, error) in [
        (
            missing,
            PipelineErrorV2::MissingCapability("objective.validation"),
        ),
        (
            wrong,
            PipelineErrorV2::OwnerMismatch("objective.validation"),
        ),
    ] {
        let mut ports = Ports::default();
        assert_eq!(
            run_shadow_pipeline_v3(request(snapshot), &mut ports),
            Err(PipelineErrorV3::Pipeline(error))
        );
        assert!(ports.calls.is_empty());
    }
}
