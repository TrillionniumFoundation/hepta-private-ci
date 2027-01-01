use super::*;
use codex_hepta_plasticity::DurableProposalRegistry;
use codex_hepta_plasticity::LayerNormDenominatorV2;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterCandidateRequestV2;
use codex_hepta_plasticity::ParameterProposalRequestV2;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::propose_v2;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use tempfile::tempfile;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn proposal(value: &str) -> ParameterProposalV2 {
    let digest = Digest32::of_bytes(value.as_bytes());
    propose_v2(ParameterProposalRequestV2 {
        proposal_id: id(value),
        proposer_id: id("generator"),
        evaluator_id: id("evaluator"),
        selected_artifact_digest: digest,
        window: ProposalWindowV2 {
            window_id: id(value),
            window_digest: digest,
        },
        baseline_generation: Generation::new(/*value*/ 1).expect("generation"),
        candidate_generation: Generation::new(/*value*/ 2).expect("generation"),
        dataset_digest: digest,
        update_rule_digest: digest,
        modulator_digest: digest,
        modulator_broadcast_digest: digest,
        eligibility_digest: digest,
        evaluation_digest: digest,
        rollback_predecessor_digest: digest,
        norm_layers: vec![LayerNormDenominatorV2 {
            layer_id: id("layer"),
            baseline_squared_l2_raw_q64: 1_u128 << 64,
        }],
        candidates: vec![ParameterCandidateRequestV2 {
            candidate_id: id("no-change"),
            kind: ParameterCandidateKindV2::NoChange,
            parameter_deltas: Vec::new(),
        }],
    })
    .expect("proposal")
}

struct RetainedAnchor {
    scope: Digest32,
    fence: u64,
    anchor: DurableRegistryAnchorV1,
}

impl PlasticityAcknowledgedAnchorReaderV1 for RetainedAnchor {
    fn acknowledged_anchor(
        &self,
        expected_scope: Digest32,
        expected_writer_fence: u64,
    ) -> Result<Option<DurableRegistryAnchorV1>, PlasticityProposalReadErrorV1> {
        assert_eq!(
            (expected_scope, expected_writer_fence),
            (self.scope, self.fence)
        );
        Ok(Some(self.anchor))
    }
}

#[test]
fn healthy_label_does_not_expose_a_complete_recovered_unacknowledged_suffix() {
    let file = tempfile().expect("registry");
    let scope = Digest32::of_bytes(b"scope");
    let fence = 1;
    let first = proposal("first");
    let second = proposal("second");
    let mut registry = DurableProposalRegistry::open_bootstrap_empty(
        file.try_clone().expect("registry clone"),
        scope,
        fence,
        /*maximum_records*/ 4,
    )
    .expect("bootstrap");
    registry
        .append_v2(Digest32::ZERO, first.clone())
        .expect("first append");
    let anchor = registry
        .current_anchor()
        .expect("anchor")
        .expect("first frame");
    registry
        .append_v2(anchor.frame_digest, second.clone())
        .expect("unacknowledged append");
    drop(registry);
    let recovered = DurableProposalRegistry::open_anchored(
        file, scope, fence, /*maximum_records*/ 4, anchor,
    )
    .expect("raw recovery retains complete suffix");
    assert_eq!(recovered.record_count(), Ok(2));
    // Reproduce the previous product reopen state to exercise the getter's own
    // guard independently of the new, stricter product reopen check.
    let writer = AnchoredPlasticityWriterV1 {
        registry: recovered,
        registry_scope_digest: scope,
        writer_fence: fence,
        state: PlasticityWriterStateV1::Healthy,
    };
    let retained = RetainedAnchor {
        scope,
        fence,
        anchor,
    };
    for value in [&first, &second] {
        assert_eq!(
            writer.get_v2(&value.proposal_id, value.proposal_digest, &retained),
            Err(PlasticityProposalReadErrorV1::FrontierMismatch)
        );
    }
}

struct UnexpectedRead;
impl PlasticityAcknowledgedAnchorReaderV1 for UnexpectedRead {
    fn acknowledged_anchor(
        &self,
        _expected_scope: Digest32,
        _expected_writer_fence: u64,
    ) -> Result<Option<DurableRegistryAnchorV1>, PlasticityProposalReadErrorV1> {
        panic!("invalid reads must fail before consulting the anchor source")
    }
}

#[test]
fn unavailable_writer_and_empty_identity_fail_before_anchor_read() {
    let digest = Digest32::of_bytes(b"scope");
    let mut writer = AnchoredPlasticityWriterV1::bootstrap_new(
        tempfile().expect("registry"),
        digest,
        /*writer_fence*/ 1,
        /*maximum_records*/ 4,
    )
    .expect("bootstrap");
    for state in [
        PlasticityWriterStateV1::AppendPendingAnchor,
        PlasticityWriterStateV1::Poisoned,
    ] {
        writer.state = state;
        assert_eq!(
            writer.get_v2(&id("missing"), digest, &UnexpectedRead),
            Err(PlasticityProposalReadErrorV1::WriterUnavailable(state))
        );
    }
    writer.state = PlasticityWriterStateV1::Healthy;
    assert_eq!(
        writer.get_v2(&id("missing"), Digest32::ZERO, &UnexpectedRead),
        Err(PlasticityProposalReadErrorV1::EmptyProposalDigest)
    );
}
