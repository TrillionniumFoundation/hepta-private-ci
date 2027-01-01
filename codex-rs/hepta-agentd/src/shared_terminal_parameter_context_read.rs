//! Revalidate retained inputs with the same live owner before bounded read-only use.

use std::cell::Cell;

use codex_hepta_intelligence::PlasticityAdmissionEvidenceV1;
use codex_hepta_intelligence::verify_authenticated_parameter_plasticity_request_v1;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdPlasticityHostErrorV1;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::SharedTerminalParameterPlasticityV1;
use crate::SharedTerminalRuntimeErrorV1;
use crate::VerifiedPlasticityOwnerEvidenceV1;
use crate::plasticity_host::revalidate_agentd_plasticity_request_admission_from_snapshot_v1;

impl SharedTerminalParameterPlasticityV1 {
    /// Read an anchored proposal with its retained original admission, after
    /// rechecking CURRENT, owner receipts and every original signed evidence.
    ///
    /// The trusted host holds the original synchronous learning-writer and
    /// lifecycle admission guard throughout this call and supplies its actual
    /// clock. The consumer performs bounded, read-only numerical preparation,
    /// not publication or selection. References/results grant no authority.
    /// Restart, eviction or any frontier drift fails closed; a digest alone
    /// cannot recreate the missing baseline/objective or signed context.
    pub fn with_current_parameter_context<T>(
        &self,
        proposal_id: &StableId,
        expected_proposal_digest: Digest32,
        artifacts: &LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        mut clock: impl FnMut() -> Result<u64, SharedTerminalRuntimeErrorV1>,
        consume: impl FnOnce(
            &ParameterProposalV2,
            &PlasticityAdmissionEvidenceV1,
            &ArtifactManifest,
            u64,
        ) -> T,
    ) -> Result<T, SharedTerminalRuntimeErrorV1> {
        let before = clock()?;
        if !artifacts.status(before).ready {
            return Err(SharedTerminalRuntimeErrorV1::NotReady);
        }
        let proposal = self
            .get_v2(proposal_id, expected_proposal_digest)
            .map_err(AgentdPlasticityHostErrorV1::ProposalRead)?
            .ok_or(SharedTerminalRuntimeErrorV1::Binding(
                "anchored parameter proposal missing",
            ))?;
        let context = self
            .contexts
            .get(proposal_id, expected_proposal_digest)
            .ok_or(SharedTerminalRuntimeErrorV1::Binding(
                "original signed parameter context missing",
            ))?;
        let snapshot = ledger.snapshot()?;
        let witness = ledger.witness_frontier()?;
        if witness.anchor.chain_digest != snapshot.head_digest
            || usize::try_from(witness.anchor.sequence).ok() != Some(snapshot.records().len())
        {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "parameter context requires the acknowledged ledger frontier",
            ));
        }
        let current = artifacts.current_registry_view(before)?;
        let resolver = self
            .resolver
            .lock()
            .map_err(|_| SharedTerminalRuntimeErrorV1::Binding("parameter resolver poisoned"))?;
        let now = clock()?;
        if now < before || now < context.admitted_at || !artifacts.status(now).ready {
            return Err(SharedTerminalRuntimeErrorV1::NotReady);
        }
        artifacts.revalidate_current_registry_view(&current, now)?;
        let baseline = artifacts
            .registry()
            .manifest(&context.request.admission.baseline_id)
            .ok_or(AgentdPlasticityHostErrorV1::ArtifactMissing)?;
        if current.receipt() != context.current
            || current.witness_digest() != context.current_witness
            || current.trust_digest() != context.artifact_trust
            || baseline != &context.baseline
            || current.registry().manifest(&baseline.artifact_id) != Some(baseline)
        {
            return Err(AgentdPlasticityHostErrorV1::AdmissionDrift.into());
        }
        let live_receipts = ReceiptValidityWindow {
            resolver: resolver.as_ref(),
            observed_at: Cell::new(/*value*/ 0),
            expires_at: Cell::new(u64::MAX),
        };
        revalidate_agentd_plasticity_request_admission_from_snapshot_v1(
            &context.request,
            artifacts.registry(),
            &snapshot,
            &live_receipts,
            &self.policy,
            now,
        )?;
        // Owner resolvers may perform I/O. Re-sample after their final read;
        // every receipt already passed the original context/policy checks.
        let after = clock()?;
        if after < now
            || after < live_receipts.observed_at.get()
            || after > live_receipts.expires_at.get()
            || !artifacts.status(after).ready
        {
            return Err(SharedTerminalRuntimeErrorV1::NotReady);
        }
        artifacts.revalidate_current_registry_view(&current, after)?;
        drop(resolver);
        let verified = verify_authenticated_parameter_plasticity_request_v1(
            context.request.clone(),
            ledger.verifier(),
            after,
        )
        .map_err(AgentdPlasticityHostErrorV1::Product)?;
        if verified.proposal() != proposal {
            return Err(AgentdPlasticityHostErrorV1::AdmissionDrift.into());
        }
        Ok(consume(
            proposal,
            &context.request.admission,
            baseline,
            after,
        ))
    }
}

/// Observe only the validity intersection of receipts returned by the original
/// live resolver. No cached receipt or permissive fallback is introduced.
struct ReceiptValidityWindow<'a> {
    resolver: &'a dyn PlasticityOwnerEvidenceResolverV1,
    observed_at: Cell<u64>,
    expires_at: Cell<u64>,
}

impl PlasticityOwnerEvidenceResolverV1 for ReceiptValidityWindow<'_> {
    fn resolve(
        &self,
        query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        let receipt = self.resolver.resolve(query)?;
        self.observed_at
            .set(self.observed_at.get().max(receipt.observed_at));
        self.expires_at
            .set(self.expires_at.get().min(receipt.expires_at));
        Ok(receipt)
    }
}
