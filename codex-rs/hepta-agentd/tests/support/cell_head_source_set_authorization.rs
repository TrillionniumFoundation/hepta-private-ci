//! Authored source consent for the explicit source-set owner tests.

use codex_hepta_agentd::CellHeadSourceSetModelUpdateLeaseV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_neuron::CellHeadSourceGrantBindingV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingAuthorizationOwnerV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingUseV1;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1;
use codex_hepta_types::Digest32;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use super::support::E;
use super::support::LEASE;
use super::support::TestResult;
use super::support::d;
use super::support::id;

pub struct FixtureAuthorization {
    pub model: CellHeadSourceSetModelUpdateLeaseV1,
    source_use: Digest32,
    sources: Vec<CellHeadSourceGrantBindingV1>,
    pub source_reads: Vec<u32>,
    pub entries: usize,
    pub forged_model_observation: bool,
    pub active: Arc<AtomicBool>,
}
impl CellHeadSourceSetTrainingAuthorizationOwnerV1 for FixtureAuthorization {
    fn read_source_use(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        grant: &CellHeadSourceGrantBindingV1,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        if usage.digest() != self.source_use || usage.owners().sources != self.sources {
            return Err(E::SourceUseDenied);
        }
        let index = self
            .sources
            .iter()
            .position(|source| source == grant)
            .ok_or(E::SourceUseDenied)?;
        self.source_reads[index] += 1;
        Ok(CellHeadTrainingAuthorizationReadbackV1 {
            owner_id: grant.owner_id.clone(),
            authorization_id: grant.authorization_id.clone(),
            revision: 1,
            current_frontier: grant.frozen_frontier,
            authorization_digest: d(
                "explicit-fixture-consent-over-complete-use-and-required-grants",
            ),
            use_digest: usage.digest(),
        })
    }
    fn read_model_update(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        if self.forged_model_observation {
            return Ok(CellHeadTrainingAuthorizationReadbackV1 {
                owner_id: usage.owners().update_owner_id.clone(),
                authorization_id: usage.owners().update_authorization_id.clone(),
                revision: 1,
                current_frontier: d("forged-frontier"),
                authorization_digest: d("forged-model-readback"),
                use_digest: usage.digest(),
            });
        }
        self.model.read_model_update(usage)
    }
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        self.model.with_model_update(usage, |observation| {
            self.entries += 1;
            self.active.store(true, Ordering::SeqCst);
            let result = consume(observation);
            self.active.store(false, Ordering::SeqCst);
            result
        })
    }
}
pub fn authorization(
    owner: &AuthorityLeaseRegistry,
    preview: &CellHeadSourceSetTrainingPreviewV1,
) -> TestResult<FixtureAuthorization> {
    Ok(FixtureAuthorization {
        model: CellHeadSourceSetModelUpdateLeaseV1::new(
            owner.verifier(),
            id(LEASE),
            /*revision*/ 1,
        )?,
        source_use: preview.digest(),
        sources: preview.owners().sources.clone(),
        source_reads: vec![0; preview.owners().sources.len()],
        entries: 0,
        forged_model_observation: false,
        active: Arc::new(AtomicBool::new(false)),
    })
}
