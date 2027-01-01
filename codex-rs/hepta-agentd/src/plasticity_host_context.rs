use codex_hepta_intelligence::AnchoredPlasticityWriterV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;

use crate::AgentdPlasticityAnchorStoreV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceResolverV1;

/// Borrowed owner stores and exclusive writers for one governed proposal.
/// The host revalidates these owners immediately before the authenticated write.
pub struct AgentdPlasticityProposalContextV1<'a> {
    pub artifacts: &'a ArtifactRegistry,
    pub ledger: &'a DurableLedger,
    pub owner_evidence_resolver: &'a dyn PlasticityOwnerEvidenceResolverV1,
    pub owner_evidence_policy: &'a PlasticityOwnerEvidencePolicyV1,
    pub verifier: &'a LearningEvidenceVerifierV1,
    pub writer: &'a mut AnchoredPlasticityWriterV1,
    pub anchor_store: &'a mut AgentdPlasticityAnchorStoreV1,
}
