//! The existing final-use authority stays in owner.rs. This layer only charges
//! the shared episode before the existing binding/adoption/read path executes.

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;

use super::CallbackGuard;
use super::EpisodePortfolioErrorV1;
use super::EpisodePortfolioLedgerV1;
use super::EpisodeRejectedReceiptV1;
use crate::NduAuthenticatedOwnerV1;
use crate::NduPreferenceAdoptionErrorV1;
use crate::NduPreferenceAdoptionReceiptV1;
use crate::NduPreferenceAssuranceV1;
use crate::NduPreferenceIntentV1;
use crate::NduPreferenceMappingV1;
use crate::NduPreferenceReadPortV1;
use crate::NduPreferenceUseV1;
use crate::NduPreferenceWorkV1;
use crate::episode_work::EpisodeWorkFailureV1;
use crate::preference_artifact::COPY_WORK;

/// Borrowed original inputs with no caller-supplied replacement WorkControl.
/// This is not a token or a new authority wrapper.
pub struct EpisodePreferenceUseV1<'a> {
    pub intent: &'a NduPreferenceIntentV1,
    pub signed: &'a SignedFinalUseGrant,
    pub reader: &'a dyn NduPreferenceReadPortV1,
    pub work: &'a mut NduPreferenceWorkV1,
}

impl EpisodePortfolioLedgerV1 {
    pub fn preference_assurance(&self) -> NduPreferenceAssuranceV1 {
        self.inner.preference_assurance()
    }

    /// The proposal builder is charged too; it still creates no authority.
    pub fn external_preference_origin_binding(
        &mut self,
        owner: &NduAuthenticatedOwnerV1,
        mapping: &NduPreferenceMappingV1,
        intent: &NduPreferenceIntentV1,
    ) -> Result<FinalUseBinding, EpisodePortfolioErrorV1> {
        self.begin(COPY_WORK)?;
        let result = self
            .inner
            .external_preference_origin_binding(owner, mapping, intent);
        self.preference_proposal_result(result, "preference origin proposal")
    }

    pub fn selected_preference_update_binding(
        &mut self,
        owner: &NduAuthenticatedOwnerV1,
        intent: &NduPreferenceIntentV1,
    ) -> Result<FinalUseBinding, EpisodePortfolioErrorV1> {
        self.begin(COPY_WORK)?;
        let result = self.inner.selected_preference_update_binding(owner, intent);
        self.preference_proposal_result(result, "preference successor proposal")
    }

    pub fn bind_external_preference_origin_v1(
        &mut self,
        owner: &mut NduAuthenticatedOwnerV1,
        mapping: NduPreferenceMappingV1,
        admission: EpisodePreferenceUseV1<'_>,
    ) -> Result<NduPreferenceAdoptionReceiptV1, EpisodePortfolioErrorV1> {
        self.begin(COPY_WORK)?;
        let mut guard = CallbackGuard::new(self.counter.account(), "unwound preference origin");
        let result = self.inner.bind_external_preference_origin_v1(
            owner,
            mapping,
            NduPreferenceUseV1 {
                intent: admission.intent,
                signed: admission.signed,
                reader: admission.reader,
                control: self.counter.account().control(),
                work: admission.work,
            },
        );
        let result = self.preference_adoption_result(result, "preference origin adoption");
        guard.returned = true;
        result
    }

    pub fn adopt_selected_preference_v1(
        &mut self,
        owner: &mut NduAuthenticatedOwnerV1,
        admission: EpisodePreferenceUseV1<'_>,
    ) -> Result<NduPreferenceAdoptionReceiptV1, EpisodePortfolioErrorV1> {
        self.begin(COPY_WORK)?;
        let mut guard = CallbackGuard::new(self.counter.account(), "unwound preference successor");
        let result = self.inner.adopt_selected_preference_v1(
            owner,
            NduPreferenceUseV1 {
                intent: admission.intent,
                signed: admission.signed,
                reader: admission.reader,
                control: self.counter.account().control(),
                work: admission.work,
            },
        );
        let result = self.preference_adoption_result(result, "preference successor adoption");
        guard.returned = true;
        result
    }

    fn preference_proposal_result(
        &mut self,
        result: Result<FinalUseBinding, NduPreferenceAdoptionErrorV1>,
        stage: &'static str,
    ) -> Result<FinalUseBinding, EpisodePortfolioErrorV1> {
        let value = result.map_err(|error| {
            self.counter.reject(EpisodeWorkFailureV1::Consumer(stage));
            EpisodePortfolioErrorV1::Preference(error)
        })?;
        self.counter
            .checkpoint()
            .map_err(EpisodePortfolioErrorV1::Work)?;
        Ok(value)
    }

    fn preference_adoption_result(
        &mut self,
        result: Result<NduPreferenceAdoptionReceiptV1, NduPreferenceAdoptionErrorV1>,
        stage: &'static str,
    ) -> Result<NduPreferenceAdoptionReceiptV1, EpisodePortfolioErrorV1> {
        let receipt = result.map_err(|error| {
            self.counter.reject(EpisodeWorkFailureV1::Consumer(stage));
            EpisodePortfolioErrorV1::Preference(error)
        })?;
        if let Err(error) = self.counter.checkpoint() {
            // FinalUse and the P update actually completed after their admission.
            // Keep the whole return; never roll back authority, P, or paid fees.
            self.rejected_receipt
                .get_or_insert(EpisodeRejectedReceiptV1::PreferenceAdoption(receipt));
            return Err(EpisodePortfolioErrorV1::Work(error));
        }
        Ok(receipt)
    }
}
