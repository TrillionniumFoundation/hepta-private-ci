use super::*;
use codex_hepta_plasticity::DurableProposalRegistry;
use codex_hepta_plasticity::DurableProposalRegistryError;
use codex_hepta_plasticity::LayerNormDenominatorV2;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterCandidateRequestV2;
use codex_hepta_plasticity::ParameterProposalRequestV2;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_plasticity::propose_v2;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Seek;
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

fn bytes(file: &File) -> Vec<u8> {
    let mut reader = file.try_clone().expect("reader");
    reader.rewind().expect("rewind");
    let mut result = Vec::new();
    reader.read_to_end(&mut result).expect("read bytes");
    result
}

struct Persisted {
    registry: File,
    anchor: File,
    scope: Digest32,
    proposal: ParameterProposalV2,
}

impl Persisted {
    fn new(label: &str) -> Self {
        let registry = tempfile().expect("registry");
        let anchor = tempfile().expect("anchor");
        let scope = Digest32::of_bytes(b"read-scope");
        let proposal = proposal(label);
        let mut store =
            AgentdPlasticityAnchorStoreV1::open(anchor.try_clone().expect("clone"), scope)
                .expect("store");
        let fence = store.issue_next_fence().expect("fence");
        // Actual durable files, with authority-free fixture records. This is a
        // recovery/read test, not a replacement for signed product admission.
        let mut raw = DurableProposalRegistry::open_bootstrap_empty(
            registry.try_clone().expect("clone"),
            scope,
            fence,
            /*maximum_records*/ 4,
        )
        .expect("registry");
        raw.append_v2(Digest32::ZERO, proposal.clone())
            .expect("append");
        let committed = raw.current_anchor().expect("anchor").expect("frame");
        assert!(store.persist_anchor(scope, fence, committed));
        drop(raw);
        drop(store);
        Self {
            registry,
            anchor,
            scope,
            proposal,
        }
    }

    fn reopen(&self) -> (AnchoredPlasticityWriterV1, AgentdPlasticityAnchorStoreV1) {
        reopen_agentd_plasticity_writer_v1(
            self.registry.try_clone().expect("clone"),
            self.anchor.try_clone().expect("clone"),
            self.scope,
            /*maximum_records*/ 4,
        )
        .expect("exact acknowledged reopen")
    }
}

struct UnusedResolver;
impl PlasticityOwnerEvidenceResolverV1 for UnusedResolver {
    fn resolve(
        &self,
        _query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        panic!("historical proposal reads must not resolve new evidence")
    }
}

#[test]
fn fixed_owner_reads_original_missing_and_identity_error_without_writes() {
    let stored = Persisted::new("first");
    let (writer, anchor) = stored.reopen();
    let policy = PlasticityOwnerEvidencePolicyV1::from_rules(
        PLASTICITY_OWNER_EVIDENCE_KINDS_V1
            .into_iter()
            .map(|kind| (kind, id("unused-owner")))
            .collect(),
    )
    .expect("policy");
    let owner = crate::SharedTerminalParameterPlasticityV1::new(
        Box::new(UnusedResolver),
        policy,
        writer,
        anchor,
    );
    let before = (bytes(&stored.registry), bytes(&stored.anchor));
    let value = &stored.proposal;
    assert_eq!(
        owner.get_v2(&value.proposal_id, value.proposal_digest),
        Ok(Some(value))
    );
    assert_eq!(
        owner.get_v2(&id("missing"), value.proposal_digest),
        Ok(None)
    );
    assert_eq!(
        owner.get_v2(&value.proposal_id, Digest32::of_bytes(b"wrong")),
        Err(PlasticityProposalReadErrorV1::ProposalIdentityMismatch)
    );
    assert_eq!(
        owner.get_v2(&value.proposal_id, Digest32::ZERO),
        Err(PlasticityProposalReadErrorV1::EmptyProposalDigest)
    );
    assert_eq!((bytes(&stored.registry), bytes(&stored.anchor)), before);
}

#[test]
fn real_anchor_context_and_complete_frontier_must_match() {
    let stored = Persisted::new("first");
    let (writer, mut retained) = stored.reopen();
    let value = &stored.proposal;
    let wrong_scope = AgentdPlasticityAnchorStoreV1::open(
        tempfile().expect("anchor"),
        Digest32::of_bytes(b"other-scope"),
    )
    .expect("other scope");
    assert_eq!(
        writer.get_v2(&value.proposal_id, value.proposal_digest, &wrong_scope),
        Err(PlasticityProposalReadErrorV1::ScopeMismatch)
    );
    let mut missing =
        AgentdPlasticityAnchorStoreV1::open(tempfile().expect("anchor"), stored.scope)
            .expect("missing anchor");
    missing.issue_next_fence().expect("matching fence");
    assert_eq!(
        writer.get_v2(&value.proposal_id, value.proposal_digest, &missing),
        Err(PlasticityProposalReadErrorV1::FrontierMismatch)
    );
    let other = Persisted::new("other");
    let other_anchor =
        AgentdPlasticityAnchorStoreV1::open(other.anchor.try_clone().expect("clone"), other.scope)
            .expect("different frame");
    assert_eq!(
        writer.get_v2(&value.proposal_id, value.proposal_digest, &other_anchor),
        Err(PlasticityProposalReadErrorV1::FrontierMismatch)
    );
    retained.issue_next_fence().expect("actual rollover");
    assert_eq!(
        writer.get_v2(&value.proposal_id, value.proposal_digest, &retained),
        Err(PlasticityProposalReadErrorV1::WriterFenceMismatch)
    );
}

#[test]
fn complete_unacknowledged_suffix_blocks_product_reopen_and_is_preserved() {
    let stored = Persisted::new("first");
    let anchor = AgentdPlasticityAnchorStoreV1::open(
        stored.anchor.try_clone().expect("clone"),
        stored.scope,
    )
    .expect("anchor");
    let committed = anchor.anchor().expect("committed anchor");
    let fence = anchor.fence();
    let second = proposal("second");
    let mut raw = DurableProposalRegistry::open_anchored(
        stored.registry.try_clone().expect("clone"),
        stored.scope,
        fence,
        /*maximum_records*/ 4,
        committed,
    )
    .expect("raw registry");
    raw.append_v2(committed.frame_digest, second.clone())
        .expect("complete unacknowledged append");
    drop(raw);
    drop(anchor);
    let before = (bytes(&stored.registry), bytes(&stored.anchor));
    let result = reopen_agentd_plasticity_writer_v1(
        stored.registry.try_clone().expect("clone"),
        stored.anchor.try_clone().expect("clone"),
        stored.scope,
        /*maximum_records*/ 4,
    );
    assert!(matches!(
        result,
        Err(AgentdPlasticityHostErrorV1::Writer(
            AnchoredPlasticityWriterErrorV1::Registry(
                DurableProposalRegistryError::UnacknowledgedHistoryPresent
            )
        ))
    ));
    assert_eq!((bytes(&stored.registry), bytes(&stored.anchor)), before);
    let anchor = AgentdPlasticityAnchorStoreV1::open(
        stored.anchor.try_clone().expect("clone"),
        stored.scope,
    )
    .expect("retained anchor");
    assert_eq!(anchor.anchor(), Some(committed));
    let recovered = DurableProposalRegistry::open_anchored(
        stored.registry,
        stored.scope,
        fence,
        /*maximum_records*/ 4,
        committed,
    )
    .expect("raw explicit recovery still available");
    assert_eq!(
        recovered.get_v2_by_proposal_id(&second.proposal_id),
        Ok(Some(&second))
    );
}

#[test]
fn empty_bootstrap_missing_read_preserves_both_files() {
    let registry = tempfile().expect("registry");
    let anchor = tempfile().expect("anchor");
    let scope = Digest32::of_bytes(b"empty-scope");
    let (writer, store) = bootstrap_agentd_plasticity_writer_v1(
        registry.try_clone().expect("clone"),
        anchor.try_clone().expect("clone"),
        scope,
        /*maximum_records*/ 4,
    )
    .expect("bootstrap");
    let before = (bytes(&registry), bytes(&anchor));
    assert_eq!(
        writer.get_v2(&id("missing"), Digest32::of_bytes(b"expected"), &store),
        Ok(None)
    );
    assert_eq!((bytes(&registry), bytes(&anchor)), before);
}
