//! Carry the original resolver validity intersection to final admission.

use std::cell::Cell;

use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::VerifiedPlasticityOwnerEvidenceV1;

pub(super) struct AdmissionOwnerEvidence<'a> {
    source: &'a dyn PlasticityOwnerEvidenceResolverV1,
    valid_from: Cell<u64>,
    valid_until: Cell<Option<u64>>,
}

impl<'a> AdmissionOwnerEvidence<'a> {
    pub(super) fn new(source: &'a dyn PlasticityOwnerEvidenceResolverV1) -> Self {
        Self {
            source,
            valid_from: Cell::new(/*value*/ 0),
            valid_until: Cell::new(None),
        }
    }

    pub(super) fn require_current(&self, now: u64) -> Result<(), PlasticityOwnerEvidenceErrorV1> {
        let end = self
            .valid_until
            .get()
            .ok_or(PlasticityOwnerEvidenceErrorV1::Missing)?;
        if now < self.valid_from.get() || now > end {
            return Err(PlasticityOwnerEvidenceErrorV1::Stale);
        }
        Ok(())
    }
}

impl PlasticityOwnerEvidenceResolverV1 for AdmissionOwnerEvidence<'_> {
    fn resolve(
        &self,
        query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        let original = self.source.resolve(query)?;
        self.valid_from
            .set(self.valid_from.get().max(original.observed_at));
        self.valid_until.set(Some(
            self.valid_until
                .get()
                .map_or(original.expires_at, |end| end.min(original.expires_at)),
        ));
        Ok(original)
    }
}
