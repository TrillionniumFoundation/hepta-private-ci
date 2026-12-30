use super::*;
use pretty_assertions::assert_eq;

// Reuse the signed owner setup. Build the direct manifest before admission
// and before the fixture signs its registry head.
const REPLAY: &[u8] = b"independently checked fixture rows and anchor predictions";

fn dense(values: &[f64]) -> Vec<u8> {
    values.iter().flat_map(|v| v.to_le_bytes()).collect()
}

struct Direct {
    owner: Fixture,
    binding: HcsnDirectEditBindingV1,
    replay: HcsnDirectEditReplayV1,
    base: Vec<u8>,
}

impl Direct {
    fn new() -> Self {
        Self::with_matrices(
            dense(&[1.0, 0.0, 0.0, 1.0]),
            dense(&[1.0, 0.0, 0.5, 1.0]),
            2,
            2,
            1,
        )
    }

    fn with_matrices(
        base: Vec<u8>,
        payload: Vec<u8>,
        rows: u32,
        columns_with_bias: u32,
        changed_rows: u32,
    ) -> Self {
        let mut bindings = None;
        let owner = Fixture::with_artifact(payload, |job, m| {
            let binding = HcsnDirectEditBindingV1 {
                operation_id: job.operation_id.clone(),
                artifact_id: m.artifact_id.clone(),
                request_digest: job.request_digest,
                encoder_digest: job.graph_digest,
                editor_digest: job.training_code_digest,
                runtime_tuple_digest: job.runtime_tuple_digest,
                base_parameters_digest: Digest32::of_bytes(&base),
                dataset_digest: job.dataset_digest,
                protected_set_digest: digest("protected inputs"),
                target_generation: job.target_generation,
                rows,
                columns_with_bias,
                maximum_changed_rows: changed_rows,
                protected_examples: u64::from(rows),
            };
            let replay = HcsnDirectEditReplayV1 {
                binding_digest: binding.digest(),
                candidate_digest: m.bytes_digest,
                receipt_digest: Digest32::of_bytes(REPLAY),
                changed_rows,
                protected_examples: u64::from(rows),
                regressions: 0,
            };
            m.kind = ArtifactKind::Parameters;
            m.schema_profile_digest = binding.layout_digest();
            m.lineage_digests = vec![
                binding.digest(),
                binding.request_digest,
                binding.encoder_digest,
                binding.base_parameters_digest,
                binding.protected_set_digest,
                replay.receipt_digest,
            ];
            bindings = Some((binding, replay));
        });
        let (binding, replay) = bindings.fixture("fixture bound before admission");
        Self {
            owner,
            binding,
            replay,
            base,
        }
    }

    fn prepare(&self) -> Result<PreparedHcsnDirectEditV1, HcsnDirectEditErrorV1> {
        prepare_hcsn_direct_edit_v1(
            &self.binding,
            &self.base,
            REPLAY,
            &self.replay,
            self.owner.request.clone(),
        )
    }
}

#[test]
fn direct_candidate_retries_and_reopens_without_activation() {
    let f = Direct::new();
    assert!(f.owner.prepare().is_err());
    let candidate = f.prepare().fixture("direct edit");
    let mut owner = LearningArtifactOwnerService::open(f.owner.config.clone()).fixture("open");
    let first = candidate.clone().publish(&mut owner).fixture("publish");
    assert_eq!(first, candidate.publish(&mut owner).fixture("retry"));
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        owner.registry().state(&f.binding.artifact_id),
        Some(ArtifactState::Candidate)
    );
    drop(owner);
    let mut config = f.owner.config.clone();
    config.required_current_head = Some(f.owner.request.signed_current_head.clone());
    let reopened = LearningArtifactOwnerService::open(config).fixture("reopen");
    assert_eq!(
        reopened.registry().snapshot().head_digest,
        first.registry_head_digest
    );
}

#[test]
fn direct_rejects_partial_replays_and_guard_regressions() {
    use HcsnDirectEditErrorV1 as Error;
    let mut f = Direct::new();
    f.replay.regressions = 1;
    assert_eq!(f.prepare().err(), Some(Error::ProtectionFailed));
    f.replay.regressions = 0;
    f.replay.protected_examples -= 1;
    assert_eq!(f.prepare().err(), Some(Error::ProtectionFailed));
    f.replay.protected_examples += 1;
    f.replay.changed_rows = 2;
    assert_eq!(f.prepare().err(), Some(Error::ReplayMismatch));
    f.replay.changed_rows = 1;
    f.replay.receipt_digest = Digest32::ZERO;
    assert_eq!(f.prepare().err(), Some(Error::ReplayMismatch));
    f.replay.receipt_digest = Digest32::of_bytes(REPLAY);
    f.binding.dataset_digest = digest("other input");
    assert_eq!(f.prepare().err(), Some(Error::ReplayMismatch));
    f.binding.encoder_digest = Digest32::ZERO;
    assert_eq!(f.prepare().err(), Some(Error::InvalidBinding));
}

#[test]
fn direct_rejects_layout_overflow_mismatched_base_and_nonfinite_entries() {
    use HcsnDirectEditErrorV1 as Error;
    let mut f = Direct::new();
    f.owner.request.payload = f.base.clone();
    assert_eq!(f.prepare().err(), Some(Error::ChangeBudget));
    f.owner.request.payload = dense(&[0.0, 0.0, 0.0, 0.0]);
    assert_eq!(f.prepare().err(), Some(Error::ChangeBudget));
    f.owner.request.payload = dense(&[1.0, 0.0, f64::NAN, 1.0]);
    assert_eq!(f.prepare().err(), Some(Error::NonFinite));
    f.base[0] ^= 1;
    assert_eq!(f.prepare().err(), Some(Error::WrongBase));
    f.binding.rows = u32::MAX;
    f.binding.columns_with_bias = u32::MAX;
    assert_eq!(f.prepare().err(), Some(Error::WrongLayout));
}

#[test]
fn direct_rejects_manifest_or_lineage_substitution() {
    use HcsnDirectEditErrorV1 as Error;
    let mut f = Direct::new();
    f.owner
        .request
        .admission
        .validated_manifest
        .manifest
        .lineage_digests
        .clear();
    assert_eq!(f.prepare().err(), Some(Error::MissingLineage));
    f.owner.request.admission.validated_manifest.manifest.kind = ArtifactKind::Model;
    assert_eq!(f.prepare().err(), Some(Error::ManifestMismatch));
}

#[test]
fn withdrawal_after_direct_preparation_still_blocks_publication() {
    let f = Direct::new();
    let candidate = f.prepare().fixture("direct edit");
    let mut owner = LearningArtifactOwnerService::open(f.owner.config.clone()).fixture("open");
    let mut withdrawals = f.owner.config.withdrawal_registry.clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-after-direct"),
            dataset_digest: f.binding.dataset_digest,
            source_tombstone_digest: digest("tombstone"),
            authority_id: id("test-authority"),
            credential_chain_digest: digest("test-chain"),
            signing_key_digest: digest("notice-key"),
            authority_epoch: 1,
            issued_at: 10,
        })
        .fixture("withdraw direct-edit dataset");
    owner
        .install_withdrawal_frontier(withdrawals)
        .fixture("new frontier");
    assert!(candidate.publish(&mut owner).is_err());
    assert_eq!(owner.registry().state(&f.binding.artifact_id), None);
}
