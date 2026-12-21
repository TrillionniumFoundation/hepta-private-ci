use crate::training_profile::TemporalProfile;
use crate::training_wire;
use crate::*;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::CellTrainingDataJournalV1;
use codex_hepta_types::Digest32;
use std::fs::File;

pub struct TemporalCreditJournalV1<W: AnchorWitnessStore> {
    pub(crate) store: CellTrainingDataJournalV1<TemporalProfile, W>,
    pub(crate) owners: TemporalCreditOwnerBindingV1,
    admission_available: bool,
}
/// Private, single-use and neither Clone nor serializable. No cold API returns it.
pub struct TemporalCreditPermitV1<'a, W: AnchorWitnessStore, A: TemporalCreditAuthorizationOwnerV1>
{
    pub(crate) journal: &'a mut TemporalCreditJournalV1<W>,
    pub(crate) authorization: &'a mut A,
}
impl<W: AnchorWitnessStore> TemporalCreditJournalV1<W> {
    pub fn binding_digest(owners: &TemporalCreditOwnerBindingV1) -> Result<Digest32, E> {
        CellTrainingDataJournalV1::<TemporalProfile, W>::binding_digest(owners)
    }
    /// Host must supply its unique original newly created empty file and an
    /// independently scoped empty witness, after directory durability. These
    /// metadata checks do not prove a global lease or permit file cloning.
    pub fn create(file: File, witness: W, owners: TemporalCreditOwnerBindingV1) -> Result<Self, E> {
        let metadata = file.metadata().map_err(|_| E::OwnerUnavailable)?;
        if !metadata.is_file() || metadata.len() != 0 {
            return Err(E::AttemptAlreadyAdmitted);
        }
        if witness
            .current()
            .map_err(|_| E::OwnerUnavailable)?
            .is_some()
        {
            return Err(E::AttemptAlreadyAdmitted);
        }
        let mut journal = Self::open(file, witness, owners)?;
        if journal.store.readback()? != &TemporalCreditStatusV1::Empty {
            return Err(E::AttemptAlreadyAdmitted);
        }
        journal.admission_available = true;
        Ok(journal)
    }
    /// Cold data-only open, including an Empty file. Never enables admission.
    pub fn open(file: File, witness: W, owners: TemporalCreditOwnerBindingV1) -> Result<Self, E> {
        Ok(Self {
            store: CellTrainingDataJournalV1::open(file, witness, owners.clone())?,
            owners,
            admission_available: false,
        })
    }
    pub fn readback(&mut self) -> Result<TemporalCreditStatusV1, E> {
        Ok(self.store.readback()?.clone())
    }
    pub fn recover(&mut self) -> Result<(), E> {
        self.admission_available = false;
        self.store.recover()
    }
    /// Pure complete-use description for the original authority administrator.
    /// Source/processing permission must already cover the earlier reads.
    pub fn preview(
        &mut self,
        material: FrozenScalarCreditMaterialV1,
    ) -> Result<TemporalCreditPreviewV1, E> {
        if !self.admission_available || self.store.readback()? != &TemporalCreditStatusV1::Empty {
            return Err(E::AttemptAlreadyAdmitted);
        }
        let digest = training_wire::use_digest(&self.owners, &material)?;
        Ok(TemporalCreditPreviewV1 {
            owners: self.owners.clone(),
            material,
            digest,
        })
    }
    pub fn admit<'a, A: TemporalCreditAuthorizationOwnerV1>(
        &'a mut self,
        material: FrozenScalarCreditMaterialV1,
        authorization: &'a mut A,
    ) -> Result<TemporalCreditPermitV1<'a, W, A>, E> {
        let preview = self.preview(material)?;
        let usage = TemporalCreditUseV1 {
            owners: &self.owners,
            material: &preview.material,
            digest: preview.digest,
        };
        let source_use = authorization.read_source_use(&usage)?;
        training_wire::validate_auth(
            &self.owners,
            &preview.material,
            preview.digest,
            &source_use,
            true,
        )?;
        let model_update = authorization.read_model_update(&usage)?;
        training_wire::validate_auth(
            &self.owners,
            &preview.material,
            preview.digest,
            &model_update,
            false,
        )?;
        let admission = TemporalCreditAdmissionV1 {
            material: preview.material,
            use_digest: preview.digest,
            source_use,
            model_update,
        };
        let bytes = training_wire::encode_admission(&self.owners, &admission)?;
        // Consume the opportunity before persistence: no uncertain ACK can
        // return a permit or enable a later re-admission on this handle.
        self.admission_available = false;
        self.store.append(&bytes)?;
        Ok(TemporalCreditPermitV1 {
            journal: self,
            authorization,
        })
    }
}
