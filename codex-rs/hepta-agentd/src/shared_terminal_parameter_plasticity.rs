//! Optional parameter proposal resources inside the existing terminal owner.
//!
//! The live ledger, its activated verifier and the current artifact owner are
//! borrowed only during the original synchronous proposal/anchor transaction.
//! This adds no signer, independent outcome, selection or installation authority.

use std::sync::Mutex;

use codex_hepta_intelligence::AnchoredPlasticityWriterV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::PlasticityProposalReadErrorV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdPlasticityAnchorStoreV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::SharedTerminalRuntimeErrorV1;
use crate::plasticity_host::propose_agentd_plasticity_from_snapshot_v1;

#[path = "shared_terminal_parameter_context.rs"]
mod context;
use context::ParameterContextCacheV1;

/// Explicitly supplied proposal writer, independent rollback anchor and original
/// evidence resolver. Constructing this value neither starts nor activates work.
pub struct SharedTerminalParameterPlasticityV1 {
    // Unrelated async owner reads require Sync, while the original resolver
    // needs only Send. Proposals use exclusive get_mut; no guard crosses await.
    resolver: Mutex<Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>>,
    policy: PlasticityOwnerEvidencePolicyV1,
    writer: AnchoredPlasticityWriterV1,
    anchor: AgentdPlasticityAnchorStoreV1,
    contexts: ParameterContextCacheV1,
}

impl SharedTerminalParameterPlasticityV1 {
    pub fn new(
        resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
        policy: PlasticityOwnerEvidencePolicyV1,
        writer: AnchoredPlasticityWriterV1,
        anchor: AgentdPlasticityAnchorStoreV1,
    ) -> Self {
        Self {
            resolver: Mutex::new(resolver),
            policy,
            writer,
            anchor,
            contexts: ParameterContextCacheV1::new(),
        }
    }

    /// Inspect an exact proposal using this owner's retained independent anchor
    /// store. Callers supply only the proposal identity, never an anchor source.
    /// The returned record grants no acceptance, publication or execution right.
    pub fn get_v2(
        &self,
        proposal_id: &StableId,
        expected_proposal_digest: Digest32,
    ) -> Result<Option<&ParameterProposalV2>, PlasticityProposalReadErrorV1> {
        self.writer
            .get_v2(proposal_id, expected_proposal_digest, &self.anchor)
    }

    pub(super) fn propose(
        &mut self,
        request: ParameterPlasticityProductRequestV1,
        artifacts: &LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, SharedTerminalRuntimeErrorV1> {
        if !artifacts.status(now).ready {
            return Err(SharedTerminalRuntimeErrorV1::NotReady);
        }
        let snapshot = ledger.snapshot()?;
        let witness = ledger.witness_frontier()?;
        if witness.anchor.chain_digest != snapshot.head_digest
            || usize::try_from(witness.anchor.sequence).ok() != Some(snapshot.records().len())
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "parameter proposal requires the acknowledged ledger frontier",
            ));
        }
        let view = artifacts.current_registry_view(now)?;
        artifacts.revalidate_current_registry_view(&view, now)?;
        let baseline = artifacts
            .registry()
            .manifest(&request.admission.baseline_id)
            .ok_or(AgentdPlasticityHostErrorV1::ArtifactMissing)?;
        let prepared = self.contexts.prepare(&request, baseline, &view, now)?;
        let receipt = propose_agentd_plasticity_from_snapshot_v1(
            request,
            artifacts.registry(),
            &snapshot,
            self.resolver
                .get_mut()
                .map_err(|_| SharedTerminalRuntimeErrorV1::Binding("parameter resolver poisoned"))?
                .as_ref(),
            &self.policy,
            ledger.verifier(),
            &mut self.writer,
            &mut self.anchor,
            now,
        )?;
        self.contexts
            .retain_after_commit(prepared, receipt.proposal.proposal_digest);
        Ok(receipt)
    }
}

/// This native queue admits at most 16,384 variable elements per proposal.
/// Existing library APIs retain their own broader limits. No vector is cloned
/// or canonically sorted until this inexpensive envelope check has passed.
pub(super) fn validate_request_bounds(
    request: &ParameterPlasticityProductRequestV1,
) -> Result<(), SharedTerminalRuntimeErrorV1> {
    let profile = &request.generator_profile;
    if profile.norm_layers.len() > 256
        || profile.signals.len() > 4096
        || profile.mutation_policy.rules.len() > 4096
        || profile.update_scales.len() > 31
        || request.generated.norm_layers.len() > 256
        || request.generated.candidates.len() > 32
        || request.coverage.gaps.len() > 4096
        || request.evaluations.len() > 31
    {
        return Err(SharedTerminalRuntimeErrorV1::Binding(
            "parameter proposal bounds",
        ));
    }
    let mut count = profile.norm_layers.len()
        + profile.signals.len()
        + profile.mutation_policy.rules.len()
        + profile.update_scales.len()
        + request.generated.norm_layers.len()
        + request.coverage.gaps.len();
    for candidate in &request.generated.candidates {
        if candidate.parameter_deltas.len() > 4096 {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "parameter delta bounds",
            ));
        }
        count = count.saturating_add(candidate.parameter_deltas.len());
    }
    for evaluation in &request.evaluations {
        if evaluation.bundle.metrics.len() > 128 || evaluation.metric_roles.len() > 128 {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "parameter evaluation bounds",
            ));
        }
        for length in [
            evaluation.bundle.metrics.len(),
            evaluation.metric_roles.len(),
            evaluation.bundle.retention_receipt_digests.len(),
            evaluation.bundle.snapshot_ids.len(),
            evaluation.bundle.future_window_ids.len(),
        ] {
            count = count.saturating_add(length);
        }
    }
    if count > 16_384 {
        return Err(SharedTerminalRuntimeErrorV1::Binding(
            "parameter proposal envelope",
        ));
    }
    Ok(())
}
