//! Operator-pinned V2 startup input. It contains claims, never authority tokens.
use super::codec::Claim;
use super::json::MAX_DESCRIPTOR;
use super::json::exact;
use super::json::invalid;
use crate::AgentdError;
use crate::AgentdIdentity;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::SignedDatasetWithdrawalFrontierV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;

pub(super) struct OwnerFile {
    pub path: PathBuf,
    pub digest: Digest32,
}
impl OwnerFile {
    fn read(value: &Value) -> Result<Self, AgentdError> {
        let fields = exact(value, &["path", "digest"])?;
        let digest = Digest32::read(&fields["digest"])?;
        if digest.is_zero() {
            return Err(invalid("zero owner-file pin"));
        }
        Ok(Self {
            path: PathBuf::from(String::read(&fields["path"])?),
            digest,
        })
    }
}

pub(super) struct TrustClaims {
    pub root: LearningTrustRootV1,
    pub distribution: OwnerFile,
    pub minimum_generation: u64,
}
pub(super) struct HoldoutClaims {
    pub path: PathBuf,
    pub binding: Digest32,
    pub anchor: FinalHoldoutCasAnchorV1,
    pub confirmed_sequence: u64,
}
pub(super) struct CandidateClaims {
    pub snapshot: PathBuf,
    pub payload: PathBuf,
    pub spec: PinnedCandidateSpec,
    pub pin: TabularPayloadPinV1,
    pub rich_manifest: LearningArtifactManifestV2,
}
pub(super) struct EvaluationClaims {
    pub bundle: Value,
    pub roles: Vec<MetricRoleContractV2>,
    pub evidence: SignedEvaluationEvidenceV1,
    pub timing: LongitudinalTimeEvidenceV1,
    pub policy: SelfEvolutionSelectionPolicyV1,
    pub request: SelfEvolutionSelectionRequestV1,
    pub selector: SignedLearningEvidenceV1,
    pub dataset: DatasetSnapshotReceiptV3,
}
pub(super) struct Descriptor {
    pub owners: OwnerFile,
    pub withdrawal_frontier: SignedDatasetWithdrawalFrontierV1,
    pub trust: TrustClaims,
    pub holdout: HoldoutClaims,
    pub candidate: CandidateClaims,
    pub evaluation: EvaluationClaims,
}

pub(super) fn pinned_bytes(path: &Path, expected: Digest32) -> Result<Vec<u8>, AgentdError> {
    if expected.is_zero() {
        return Err(invalid("zero descriptor pin"));
    }
    let mut bytes = Vec::new();
    crate::shared_terminal_process_ledger::open_existing(path, /*writable*/ false)?
        .take((MAX_DESCRIPTOR + 1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() > MAX_DESCRIPTOR || Digest32::of_bytes(&bytes) != expected {
        return Err(invalid("descriptor bound or exact bytes changed"));
    }
    Ok(bytes)
}

impl Descriptor {
    pub fn decode(bytes: &[u8], identity: &AgentdIdentity) -> Result<Self, AgentdError> {
        let value = super::json::parse(bytes)?;
        let f = exact(
            &value,
            &[
                "schema",
                "agent_id",
                "spawn_generation",
                "workspace",
                "owners",
                "withdrawal_frontier",
                "selection_trust",
                "holdout",
                "candidate",
                "evaluation",
            ],
        )?;
        if f["schema"] != "hepta.agentd.selected-shared-terminal-process.v2"
            || String::read(&f["agent_id"])? != identity.agent_id.as_str()
            || u64::read(&f["spawn_generation"])? != identity.spawn_generation
            || String::read(&f["workspace"])? != identity.workspace
        {
            return Err(invalid("startup profile or original identity mismatch"));
        }
        let t = exact(
            &f["selection_trust"],
            &["root", "distribution", "minimum_generation"],
        )?;
        let h = exact(
            &f["holdout"],
            &["path", "binding", "anchor", "confirmed_sequence"],
        )?;
        let c = exact(
            &f["candidate"],
            &[
                "snapshot",
                "payload",
                "registry_receipt",
                "manifest",
                "pin",
                "rich_manifest",
            ],
        )?;
        let e = exact(
            &f["evaluation"],
            &[
                "bundle", "roles", "evidence", "timing", "policy", "request", "selector", "dataset",
            ],
        )?;
        let minimum_generation = u64::read(&t["minimum_generation"])?;
        let anchor = FinalHoldoutCasAnchorV1::read(&h["anchor"])?;
        let confirmed_sequence = u64::read(&h["confirmed_sequence"])?;
        if minimum_generation == 0
            || confirmed_sequence == 0
            || confirmed_sequence > anchor.record_count
        {
            return Err(invalid(
                "unconfirmed holdout or missing trust generation floor",
            ));
        }
        Ok(Self {
            owners: OwnerFile::read(&f["owners"])?,
            withdrawal_frontier: SignedDatasetWithdrawalFrontierV1::read(
                &f["withdrawal_frontier"],
            )?,
            trust: TrustClaims {
                root: LearningTrustRootV1::read(&t["root"])?,
                distribution: OwnerFile::read(&t["distribution"])?,
                minimum_generation,
            },
            holdout: HoldoutClaims {
                path: PathBuf::from(String::read(&h["path"])?),
                binding: Digest32::read(&h["binding"])?,
                anchor,
                confirmed_sequence,
            },
            candidate: CandidateClaims {
                snapshot: PathBuf::from(String::read(&c["snapshot"])?),
                payload: PathBuf::from(String::read(&c["payload"])?),
                spec: PinnedCandidateSpec {
                    registry_receipt: RegistrySnapshotReceipt::read(&c["registry_receipt"])?,
                    manifest: ArtifactManifest::read(&c["manifest"])?,
                },
                pin: TabularPayloadPinV1::read(&c["pin"])?,
                rich_manifest: LearningArtifactManifestV2::read(&c["rich_manifest"])?,
            },
            evaluation: EvaluationClaims {
                bundle: e["bundle"].clone(),
                roles: Vec::<MetricRoleContractV2>::read(&e["roles"])?,
                evidence: SignedEvaluationEvidenceV1::read(&e["evidence"])?,
                timing: LongitudinalTimeEvidenceV1::read(&e["timing"])?,
                policy: SelfEvolutionSelectionPolicyV1::read(&e["policy"])?,
                request: SelfEvolutionSelectionRequestV1::read(&e["request"])?,
                selector: SignedLearningEvidenceV1::read(&e["selector"])?,
                dataset: DatasetSnapshotReceiptV3::read(&e["dataset"])?,
            },
        })
    }
}
